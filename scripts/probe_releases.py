"""Read older and revised WASDE files with the package's readers and print what each gives.

https://github.com/xippios/sdk-usda-wasde/issues/18 asks which releases the readers read:
this probe reads one file of each release in ``PROBES``, an XML with
``parse.wasde_xml.parse_wasde_xml``, an XLS with ``parse.wasde_xls.read_block_titles``
and ``parse_wasde_xls``, and prints one line a file: the month, the file and the count of
records or the refusal. Its findings stand in ``docs/upstream/OBSERVED.md``, dated; the
parser of each older layout is https://github.com/xippios/sdk-usda-wasde/issues/19.

Requests, counted from this code: for each of the eight files, xippios-usda-esmis's
``download_release_file`` reads the release (``GET /api/v1/release/findById/<id>``) and
the file, 2 each, 16 in all, without a key, at most 64 with the 4 attempts that esmis's
client gives each, at its pace of 30 a minute: the script reaches ESMIS through its
dependency's tasks alone (conventions §2; sdk-core ADR-0021), and no esmis task sends a
request once. The run stops at the first file whose download fails, and is not sent
again. ``--keep DIR`` keeps each file with a line of ``manifest.tsv`` (the release, the
file's name, the URL, the bytes, the sha256 and the UTC time it was complete); ``--from
DIR`` reads the kept files again without a request. Run from the repository root::

    uv run python scripts/probe_releases.py --keep .local/probe
    uv run python scripts/probe_releases.py --from .local/probe
"""

import argparse
import dataclasses
import hashlib
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import UTC
from pathlib import Path

from xippios.core import RetryPolicy, XippiosError, sync
from xippios.usda.esmis import tasks as esmis

from xippios.usda.wasde.parse.wasde_xls import parse_wasde_xls, read_block_titles
from xippios.usda.wasde.parse.wasde_xml import parse_wasde_xml


@dataclasses.dataclass(frozen=True)
class Probe:
    """One file to read: its release, its format or name, and why it is read.

    Attributes:
        release: The ESMIS release id, e.g. ``95659``.
        month: The release's month as its printed date reads, e.g. ``"2010-07"``.
        format: The file's format, ``"xml"`` or ``"xls"``.
        name: The file's name where the release lists several of the format, else ``None``.
        why: What the file tells, for the printed line.
    """

    release: int
    month: str
    format: str
    name: str | None
    why: str


PROBES = (
    Probe(95659, "2010-07", "xml", None, "the first XML"),
    Probe(95659, "2010-07", "xls", None, "the first XML's workbook"),
    Probe(95646, "2011-07", "xml", None, "one more year"),
    Probe(95621, "2013-08", "xml", "ORIGwasde-08-12-2013.xml", "the original of a revised month"),
    Probe(95607, "2014-10", "xml", None, "one more year"),
    Probe(95533, "2020-10", "xml", None, "a latest.* name"),
    Probe(95483, "2024-12", "xml", None, "the first reposted month, v2"),
    Probe(96165, "2025-05", "xml", None, "a reposted month, v2"),
)
"""The files read, eight, two requests each: 16, the maintainer's count of 2026-11-27."""

REQUESTS = 2 * len(PROBES)
"""The requests one run sends: the release and the file for each probe."""

ATTEMPTS = RetryPolicy().max_attempts
"""The attempts esmis's client gives each request, core's default ``RetryPolicy``: 4."""


def _file(probe: Probe) -> str:
    """The name a kept file goes under: the release, then the format."""
    return f"{probe.release}_{probe.format}.{probe.format}"


async def _fetch(probe: Probe, directory: Path) -> str:
    """The release's file, written to ``directory`` by esmis's download; its manifest line.

    The file of the probe's format, the one its ``name`` names where given, as esmis's
    ``download_release_file`` chooses it after reading the release.
    """
    dest = directory / _file(probe)
    answer = await esmis.download_release_file_async(
        probe.release, dest=dest, format=probe.format, name=probe.name
    )
    complete = answer.data.retrieved_at.astimezone(UTC).replace(microsecond=0)
    stamp = complete.isoformat().replace("+00:00", "Z")
    content = dest.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    url = answer.meta.request["url"]
    return f"{probe.release}\t{answer.meta.endpoint}\t{url}\t{len(content)}\t{digest}\t{stamp}"


def _read(probe: Probe, path: Path) -> str:
    """The probe's line: the month, the file and what the reader gives or refuses."""
    head = f"{probe.month} {probe.release} {probe.format} ({probe.why}):"
    try:
        if probe.format == "xml":
            records = parse_wasde_xml(path)
            sources = Counter(record.commodity_source for record in records)
            return f"{head} {len(records)} records, commodity sources {dict(sources)}"
        titles = read_block_titles(path)
        try:
            narrative = f"{len(parse_wasde_xls(path))} narrative rows"
        except XippiosError as error:
            narrative = f"no narrative: {error}"
        return f"{head} block titles {titles}; {narrative}"
    except XippiosError as error:
        return f"{head} refused: {type(error).__name__}: {error}"


async def _fetch_all(directory: Path) -> tuple[list[str], str | None]:
    """Every probe's file fetched once into ``directory``, the run's lines and its stop.

    The manifest's lines, and the refusal that stopped the run, if one did.
    """
    lines: list[str] = []
    for probe in PROBES:
        try:
            lines.append(await _fetch(probe, directory))
        except XippiosError as error:
            return lines, f"stopped at release {probe.release}: {type(error).__name__}: {error}"
    return lines, None


def main(argv: Sequence[str] | None = None) -> int:
    """Fetch the files once (``--keep``) or read kept ones (``--from``); print a line each."""
    parser = argparse.ArgumentParser(description="Read older and revised WASDE files.")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--keep", type=Path, help="fetch the files into this directory")
    where.add_argument("--from", dest="source", type=Path, help="read files kept before")
    args = parser.parse_args(argv)
    directory: Path = args.keep or args.source
    if args.keep:
        directory.mkdir(parents=True, exist_ok=True)
        sending = f"sending {REQUESTS} requests, at most {REQUESTS * ATTEMPTS} attempts"
        print(f"{sending} with esmis's retries")  # noqa: T201
        lines, stopped = sync(_fetch_all)(directory)
        (directory / "manifest.tsv").write_text("".join(f"{line}\n" for line in lines))
        if stopped:
            print(stopped)  # noqa: T201
            return 1
    for probe in PROBES:
        print(_read(probe, directory / _file(probe)))  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
