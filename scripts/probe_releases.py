"""Find the months in which the form of WASDE's XML changed, and read what no probe has read.

``parse.wasde_xml`` knows four forms of a month's XML, each named after the month of a sample
that holds it, and refuses any other (https://github.com/xippios/sdk-usda-wasde/issues/19).
Which month has which form stands in no document of upstream, so one run of this script reads:

- page 8 of ESMIS's list of WASDE's releases, which holds 2010 and 2011, 1 request;
- the nine files of ``PROBES``, 2 requests each, the release and the file, and once more each
  of the three releases of November 2019, whose answer is recorded first (``RECORDED``);
- and by bisection at most four files for each of the two changes, 2 requests each: between
  July 2010 and July 2011, whose releases that page lists, and between October 2014 and October
  2015 (``SPAN_2014``). The four months at the ends were read before.

That is ``LIMIT``, 38 requests without a key, which the run checks before each file and never
passes. The answers that stay as fixtures, the list's page and the three releases of November
2019, are sent by core's ``send_once`` through this package's client, once each and never
retried, since core's recorder needs the exchange, which no task of xippios-usda-esmis returns
(conventions §10; sdk-core ADR-0066, decision 3). Every other request, each file among them,
is xippios-usda-esmis's ``download_release_file`` (conventions §2; sdk-core ADR-0021), which
reads the release again, and whose client sends each up to 4 times where it fails in transit
or meets a 429 or a 5xx: ``ATTEMPTS``, 140, counts them all. Its cache answers the lookups of
July 2013's release after the first within 300 seconds, so a run usually sends 3 requests
fewer.

``--keep DIR`` runs it once. Each file is written to DIR as it arrives, as
``<release>_<name>``, with its line of ``manifest.tsv`` (the month, the release, the name, the
URL, the bytes, the sha256 and the UTC time it was complete), and each recorded answer under
``DIR/fixtures/``. A line a file says what the reader gives or refuses and which form the file
has, and the last lines the two months of each change. The run stops at the first request that
fails and is not sent again: a folder that holds a manifest, which the run writes first, is
refused. ``--from DIR`` reads the kept files again without a request. The run of 2026-12-03
found a form between July 2010's and October 2014's, so three changes
(``docs/upstream/OBSERVED.md``, "Older and revised files"); it sent the three files of
November 2019 through this package's client, after their releases, 35 requests. Run from the
repository root::

    uv run python scripts/probe_releases.py --keep .local/probe
    uv run python scripts/probe_releases.py --from .local/probe
"""

import argparse
import dataclasses
import hashlib
import itertools
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx
from xippios.core import RetryPolicy, XippiosError, sync
from xippios.core.testing import fixture_from_response, fixture_path, send_once, write_fixture
from xippios.usda.esmis import tasks as esmis
from xippios.usda.esmis.models import Release, ReleaseResults

from xippios.usda.wasde._client import client
from xippios.usda.wasde.parse.wasde_xls import parse_wasde_xls, read_block_titles
from xippios.usda.wasde.parse.wasde_xml import parse_wasde_xml

SAMPLES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "files" / "wasde_xml"


@dataclasses.dataclass(frozen=True)
class Probe:
    """One file to read.

    Attributes:
        release: The ESMIS release id, e.g. ``95583``.
        month: The release's month as its printed date reads, e.g. ``"2016-10"``.
        name: The file's name as ESMIS lists it, e.g. ``"wasde-10-12-2016.xml"``.
    """

    release: int
    month: str
    name: str


RECORDED = (
    Probe(95545, "2019-11", "latest.xml"),
    Probe(95546, "2019-11", "latest.xml"),
    Probe(95544, "2019-11", "latest.xml"),
)
"""The three releases of one month, whose answers stay as fixtures."""

PROBES = (
    *RECORDED,
    Probe(95622, "2013-07", "wasde-07-11-2013.xml"),
    Probe(95622, "2013-07", "wasde-07-11-2013.xls"),
    Probe(95622, "2013-07", "ORIGwasde-07-11-2013.xls"),
    Probe(95622, "2013-07", "R1wasde-07-11-2013.xls"),
    Probe(95583, "2016-10", "wasde-10-12-2016.xml"),
    Probe(95497, "2023-10", "wasde1023.xml"),
)
"""The nine files read whatever they hold: November 2019's three, July 2013's XML with its three
workbooks, of which no name says which one the XML agrees with, and a month of each year that
no probe read, 2016 and 2023."""

SPAN_2014 = (
    Probe(95607, "2014-10", "wasde-10-10-2014.xml"),
    Probe(95606, "2014-11", "wasde-11-10-2014.xml"),
    Probe(95605, "2014-12", "wasde-12-10-2014.xml"),
    Probe(95604, "2015-01", "wasde-01-12-2015.xml"),
    Probe(95603, "2015-02", "wasde-02-10-2015.xml"),
    Probe(95602, "2015-03", "wasde-03-10-2015.xml"),
    Probe(95601, "2015-04", "wasde-04-09-2015.xml"),
    Probe(95600, "2015-05", "wasde-05-12-2015.xml"),
    Probe(95599, "2015-06", "wasde-06-10-2015.xml"),
    Probe(95598, "2015-07", "wasde-07-10-2015.xml"),
    Probe(95597, "2015-08", "wasde-08-12-2015.xml"),
    Probe(95596, "2015-09", "wasde-09-11-2015.xml"),
    Probe(95595, "2015-10", "wasde-10-09-2015.xml"),
)
"""The months from October 2014, the last read of its form, to October 2015, the first read of
today's, before the run of 2026-12-03, as page 6 of ESMIS's list of 2026-11-27 names them."""

LIST_PATH = "/api/v1/release/findByIdentifier/wasde"
LIST_PAGE = 8
"""The page of WASDE's releases that holds 2010 and 2011, counted from 0, 25 a page."""

FILES_A_CHANGE = 4
"""The most files read for one change, which tell it among eleven months."""

LIMIT = 1 + 2 * len(PROBES) + len(RECORDED) + 2 * 2 * FILES_A_CHANGE
"""The most requests a run sends, 38, each counted once: the 35 of the maintainer's count of
2026-12-03 and a second read of each release recorded, by esmis's download of its file."""

SENT_ONCE = 1 + len(RECORDED)
"""The requests sent through core's recorder, which retries none: 4."""

ATTEMPTS = SENT_ONCE + (LIMIT - SENT_ONCE) * RetryPolicy().max_attempts
"""The most attempts a run makes, 140: esmis's client has core's default ``RetryPolicy``, 4."""

PAGES = ("sr35", "sr36", "sr37")
"""The reliability pages, where the forms differ."""

LAYOUT = re.compile(r"[Tt]extbox\d+|commodity_attribute\d+")
"""The layout texts of those pages' rows, which no form is told by."""

type Form = frozenset[str]
"""What tells a file's form: where its root and its pages 35 to 37 hold which attributes."""


class Stop(Exception):
    """The run ends here: its limit, or an answer that is none."""


def form_of(path: Path) -> Form:
    """The attributes of the file's root and of pages 35 to 37, each with its place.

    On a page they stand on the page itself, on its tables or on their rows. A file that is not
    well-formed has none.
    """
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return frozenset()
    found = {f"root {root.tag} {name}" for name in root.attrib}
    for holder in root:
        page = holder.tag.rpartition("}")[2]
        if page not in PAGES:
            continue
        for report in holder:
            found |= {f"{page} page {name}" for name in report.attrib}
            for item in report:
                found |= {f"{page} item {name}" for name in item.attrib}
                names = {name for node in item.iter() if node is not item for name in node.attrib}
                found |= {f"{page} row {name}" for name in names if not LAYOUT.fullmatch(name)}
    return frozenset(found)


def known_forms() -> dict[str, Form]:
    """The four forms the reader knows, each by the month of the samples that hold it."""
    return {
        "July 2010": form_of(SAMPLES / "2010_07_sr18_sr35_sr36_sr37.xml"),
        "April 2011": form_of(SAMPLES / "2011_04_sr35_sr36_sr37.xml"),
        "October 2014": form_of(SAMPLES / "2014_10_sr18_sr35_sr36_sr37.xml"),
        "October 2026": form_of(SAMPLES / "sr08_sr35_sr36.xml")
        | form_of(SAMPLES / "sr12_sr37.xml"),
    }


def named(form: Form, known: Mapping[str, Form]) -> str:
    """Which of the known forms ``form`` is, or what it has and lacks beside the nearest."""
    for month, other in known.items():
        if form == other:
            return f"the form of {month}"
    month = min(known, key=lambda month: len(known[month] ^ form))
    return (
        f"a form not known, nearest to {month}'s: it has {sorted(form - known[month])} and lacks "
        f"{sorted(known[month] - form)}"
    )


def changes(found: Mapping[int, Form]) -> list[tuple[int, int]]:
    """Each two neighbours among the positions read whose forms differ."""
    read = sorted(found)
    return [(a, b) for a, b in itertools.pairwise(read) if found[a] != found[b]]


async def bisect(
    months: int, ends: tuple[Form, Form], read: Callable[[int], Awaitable[Form]]
) -> dict[int, Form]:
    """The forms read of ``months`` months, by position, the first and the last known.

    Each time the month in the middle of the widest gap between two neighbours of different
    forms is read, until no such gap holds a month or ``FILES_A_CHANGE`` files were read. One
    change among eleven months takes four at most; a form between those of the two ends leaves
    two changes, of which four files may leave months open.
    """
    found = {0: ends[0], months - 1: ends[1]}
    for _ in range(FILES_A_CHANGE):
        gaps = [(a, b) for a, b in changes(found) if b - a > 1]
        if not gaps:
            break
        a, b = max(gaps, key=lambda gap: gap[1] - gap[0])
        found[(a + b) // 2] = await read((a + b) // 2)
    return found


def months_listed(releases: Sequence[Release], first: str, last: str) -> list[Probe]:
    """The XML of each month from ``first`` to ``last``, its latest release that carries one."""
    found: dict[str, Probe] = {}
    for release in sorted(releases, key=lambda release: release.release_datetime):
        month = f"{release.release_datetime:%Y-%m}"
        names = [file.name for file in release.release_files() if file.format == "xml"]
        if names and first <= month <= last:
            found[month] = Probe(int(release.id), month, names[0])
    return list(found.values())


def read(path: Path, name: str, known: Mapping[str, Form]) -> str:
    """What the package's reader gives of the file or refuses, and an XML's form."""
    xml = name.endswith(".xml")
    try:
        if xml:
            records = parse_wasde_xml(path)
            pages = len({record.page_title for record in records})
            result = f"{len(records)} records of {pages} pages"
        else:
            titles = read_block_titles(path)
            result = f"block titles {titles}; {len(parse_wasde_xls(path))} narrative rows"
    except XippiosError as error:
        result = f"refused: {type(error).__name__}: {error}"
    except Exception as error:  # a fault of the reader, which must not end the one run
        result = f"failed: {error!r}"
    return f"{result}; {named(form_of(path), known)}" if xml else result


def say(line: str) -> None:
    """Print the line at once, so that a run that stops leaves what it read."""
    print(line, flush=True)  # noqa: T201


class Run:
    """One networked run: its folder, and the requests it has sent.

    Attributes:
        directory: Where each answer is written as it arrives.
        sent: The requests counted so far, a lookup that esmis's cache may answer among them.
    """

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.sent = 0
        self.known = known_forms()

    def take(self, requests: int) -> None:
        """Count ``requests`` before they are sent, and stop where they would pass the limit."""
        if self.sent + requests > LIMIT:
            raise Stop(f"the limit of {LIMIT} requests, {self.sent} counted")
        self.sent += requests

    async def get(self, path: str, page: int | None = None) -> httpx.Response:
        """One GET sent once by core's recorder through this package's client."""
        params = None if page is None else {"page": page}
        response = await send_once.async_fn(client, path, params=params, max_read_bytes=None)
        if response.status_code != 200:
            raise Stop(f"GET {response.request.url.path} answered HTTP {response.status_code}")
        return response

    async def recorded(
        self, path: str, wrapper: str, case: str, page: int | None = None
    ) -> list[Release]:
        """The releases that ``path`` answers, its exchange written as a fixture first."""
        response = await self.get(path, page)
        fixtures = self.directory / "fixtures"
        write_fixture(fixture_from_response(response), fixture_path(fixtures, wrapper, case))
        return list(ReleaseResults.model_validate(response.json()).results)

    def keep(self, probe: Probe, url: str, content: bytes, complete: datetime) -> Form:
        """Write the file and its line of the manifest, print what it gives; an XML's form."""
        path = self.directory / f"{probe.release}_{probe.name}"
        path.write_bytes(content)
        stamp = complete.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        digest = hashlib.sha256(content).hexdigest()
        row = (probe.month, probe.release, probe.name, url, len(content), digest, stamp)
        with (self.directory / "manifest.tsv").open("a", encoding="utf-8") as manifest:
            manifest.write("\t".join(str(value) for value in row) + "\n")
        say(f"{probe.month} {probe.release} {probe.name}: {read(path, probe.name, self.known)}")
        return form_of(path) if probe.name.endswith(".xml") else frozenset()

    async def record(self, probe: Probe) -> None:
        """A release recorded, sent once, then its file by esmis's download: 3 requests."""
        self.take(3)
        (release,) = await self.recorded(
            f"/api/v1/release/findById/{probe.release}", "release_find_by_id", str(probe.release)
        )
        named = [file for file in release.release_files() if file.name == probe.name]
        if len(named) != 1:
            raise Stop(f"release {probe.release} lists {len(named)} files named {probe.name}")
        await self.fetch(probe)

    async def download(self, probe: Probe) -> Form:
        """A file by esmis's ``download_release_file``: 2 requests."""
        self.take(2)
        return await self.fetch(probe)

    async def fetch(self, probe: Probe) -> Form:
        """The file by esmis's ``download_release_file``, its requests counted already."""
        dest = self.directory / f"{probe.release}_{probe.name}"
        answer = await esmis.download_release_file_async(probe.release, dest=dest, name=probe.name)
        url = str(answer.meta.request["url"])
        return self.keep(probe, url, dest.read_bytes(), answer.data.retrieved_at)

    async def change(self, span: Sequence[Probe], older: str, newer: str) -> list[str]:
        """The months of each change in ``span``, whose ends have the two forms named."""
        ends = (self.known[older], self.known[newer])
        found = await bisect(len(span), ends, lambda position: self.download(span[position]))
        lines = []
        for a, b in changes(found):
            unread = ", ".join(probe.month for probe in span[a + 1 : b])
            line = f"the form changes between {span[a].month} and {span[b].month}"
            lines.append(f"{line}, unread between them: {unread}" if unread else line)
        return lines

    async def whole(self) -> None:
        """The list's page, the nine files and the two bisections, the changes printed last."""
        self.take(1)
        listed = await self.recorded(
            LIST_PATH, "release_find_by_identifier", f"wasde_page{LIST_PAGE}", LIST_PAGE
        )
        for probe in RECORDED:
            await self.record(probe)
        for probe in PROBES[len(RECORDED) :]:
            await self.download(probe)
        span = months_listed(listed, "2010-07", "2011-07")
        months = [probe.month for probe in span]
        say(f"page {LIST_PAGE} of the list holds an XML of {', '.join(months) or 'no month'}")
        if months[:1] == ["2010-07"] and months[-1:] == ["2011-07"]:
            lines = await self.change(span, "July 2010", "October 2014")
        else:
            lines = [
                f"page {LIST_PAGE} of the list does not hold 2010-07 and 2011-07: the change "
                "between them was not looked for"
            ]
        lines += await self.change(SPAN_2014, "October 2014", "October 2026")
        for line in lines:
            say(line)


def main(argv: Sequence[str] | None = None) -> int:
    """Run once (``--keep``) or read the files of a run again (``--from``); a line each."""
    parser = argparse.ArgumentParser(description="Find where the form of WASDE's XML changed.")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--keep", type=Path, help="run once, keeping every answer in this folder")
    where.add_argument("--from", dest="source", type=Path, help="read the files of a run again")
    args = parser.parse_args(argv)
    if args.source:
        known = known_forms()
        for line in (args.source / "manifest.tsv").read_text(encoding="utf-8").splitlines():
            month, release, name = line.split("\t")[:3]
            result = read(args.source / f"{release}_{name}", name, known)
            say(f"{month} {release} {name}: {result}")
        return 0
    args.keep.mkdir(parents=True, exist_ok=True)
    try:
        (args.keep / "manifest.tsv").touch(exist_ok=False)
    except FileExistsError:
        raise SystemExit(f"{args.keep} holds a run already; nothing was sent") from None
    say(
        f"sending at most {LIMIT} requests without a key to esmis.nal.usda.gov: {SENT_ONCE} once "
        f"each, the others with esmis's retries, {ATTEMPTS} attempts at most"
    )
    run = Run(args.keep)
    try:
        sync(run.whole)()
    except (Stop, XippiosError, ValueError) as error:
        say(f"stopped: {error}" if isinstance(error, Stop) else f"stopped: {error!r}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
