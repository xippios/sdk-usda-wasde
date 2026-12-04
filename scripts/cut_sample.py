r"""Cut samples from one WASDE release's file and record its download fixture.

The parser tests read samples of a release's files under
``tests/fixtures/files/<file_kind>/<case>.<ext>``, each under 256 KiB (sdk-core ADR-0040 decision
5, sdk-core ADR-0020 decision 6). One run reads one file of one release, ``--format``, and
``--name`` where the release lists several files of the format:

- ``xml`` (the default): ``wasde_xml/<case>.xml``, a verbatim cut of the file, byte for
  byte, that keeps whole pages. A cut is the file's leading bytes up to and including the
  root's opening tag, then each page kept (``<srNN>`` to ``</srNN>``) with the bytes that
  precede it in the file, a line break and an indent, then the bytes after the file's last
  page, the root's closing tag: a well-formed document of the pages kept. Each ``--keep``
  writes one sample, named after the pages it keeps in file order (``--keep sr12,sr37``
  writes ``sr12_sr37.xml``), behind its month where ``--prefix`` names one (``--prefix
  2014_10`` writes ``2014_10_sr12_sr37.xml``). ``--groups N`` cuts each table of the pages
  kept to its first N groups (``first_groups``), byte for byte, and names the sample after it
  (``--keep sr18 --groups 2`` writes ``sr18_first2.xml``); its records must be those of each
  table's first N groups as ElementTree finds them (``tables_first_groups``), each of them one
  of the pages' own in their order, or nothing is written.
- ``xls``: ``wasde_xls/<case>.xls``, the sheets ``--sheet`` names, in that order, copied
  cell by cell into a new workbook written with xlwt: every cell that holds a value, at
  its row and column, with its type (text, number, boolean) and its value as xlrd reads
  them; no formatting, no merged cells, no other sheet. A cut-off binary file cannot be
  read (conventions §10), so the sample is rewritten; before anything is written the copy
  is read back with xlrd and compared with the original, cell for cell. It is named after
  the sheets kept, snake_cased (``--sheet "WASDE Text" --sheet "Page 8"`` would write
  ``wasde_text_page_8.xls``).
- ``pdf``: ``wasde_pdf/<name>``, the file kept whole, named as ESMIS names it
  (``wasde-07-09-2010.pdf``).

Each sample's provenance row for ``tests/fixtures/files/README.md`` is printed: the release
id, the URL, the bytes and sha256 of the whole file, what was kept and the UTC time it was
fetched.

``--file`` cuts a file that was downloaded before and sends nothing: ``--url``, ``--fetched``
and ``--sha256`` give what was recorded at its download, its URL, the UTC time it was complete
and its sha256, which the row then states, and a file of another sha256 is refused. ``--save``
writes a downloaded file whole to a path before anything is cut, so that no later refusal
costs a second download.

Any other run downloads the file once, the one ``--name`` names or the first of the release's
files in the format, 2 requests without a key. A run without ``--fixture`` reaches ESMIS through
xippios-usda-esmis's tasks alone (conventions §2; sdk-core ADR-0021): its
``download_release_file`` reads the release and the file, at most 8 attempts with the 4
that esmis's client gives each. A run with ``--fixture`` reads the release by esmis's
``get_release`` (at most 4 attempts), whose files ``Release.release_files()`` reads, and
sends the file's GET by core's ``send_once`` through this package's client, once and never
retried, as core's recorder sends it, so at most 5 attempts: the fixture records that
exchange, which esmis's ``download_release_file`` writes to a file and returns none of. The
docstring of ``_client.py`` names every request that goes through this package's client. The
script imports xippios-usda-esmis's tasks alone, nothing private of it
(https://github.com/xippios/sdk-usda-wasde/issues/29).

``--fixture <case>`` also writes the download's replay fixture,
``tests/fixtures/download_release_file/<file>_<ext>.json`` (``wasde1026_xml.json``), or the
case ``--case`` names, the exchange esmis's ``download_release_file`` task sends, recorded
by core's ``fixture_from_response`` (a binary body stored base64, ``allow_binary``). Where
the sample ``<case>`` is not the whole file, the script rewrites the fixture in its own
step before the write (sdk-core ADR-0042, decision 4): the response body becomes the
sample and the response is marked ``sample`` with the whole file's ``original_bytes`` and
``sha256`` (sdk-core ADR-0020, amendment 2026-11-18, point a), never ``truncated``, which
is the recorder's cut. Everything else is the recorded exchange as core keeps it, and
core's ``write_fixture`` writes it as ``record`` writes a fixture. The fixture file escapes its
body, so an XML sample of about 240 KB or less, or a binary one of about 190 KB or less
in base64, keeps it under 256 KiB; a larger one is refused.

``--sha256`` refuses to write anything when the downloaded file is not the one expected,
e.g. when WAOB reposted the release. Run from the repository root::

    uv run python scripts/cut_sample.py --release 796099 --keep sr12,sr37 \
        --keep sr08,sr35,sr36 --fixture sr08_sr35_sr36 --sha256 85e67ec8...
    uv run python scripts/cut_sample.py --release 796099 --keep sr11,sr24 \
        --fixture sr11_sr24 --case wasde1026_xml_sr11_sr24 --sha256 85e67ec8...
    uv run python scripts/cut_sample.py --release 796099 --keep sr14 --keep sr15 \
        --keep sr17 --fixture sr14 --case wasde1026_xml_sr14 --sha256 85e67ec8...
    uv run python scripts/cut_sample.py --release 796099 --format xls \
        --sheet "WASDE Text" --sheet "Page 8" --sheet "Page 12" --sheet "Page 13" \
        --sheet "Page 14" --sheet "Page 15" \
        --fixture wasde_text_page_8_page_12_page_13_page_14_page_15 --sha256 5beb5732...
    uv run python scripts/cut_sample.py --release 95659 --format pdf \
        --fixture wasde-07-09-2010
    uv run python scripts/cut_sample.py --release 95607 --prefix 2014_10 \
        --keep sr18,sr35,sr36,sr37 --file <the file> --url https://esmis.nal.usda.gov/... \
        --fetched 2026-11-27T07:53:28Z --sha256 db9cea77...
    uv run python scripts/cut_sample.py --release 95621 --name wasde-08-12-2013.xml \
        --prefix 2013_08 --keep sr37 --fixture 2013_08_sr37 --save <a path>
    uv run python scripts/cut_sample.py --release 95483 --prefix 2024_12 \
        --keep sr10,sr18,sr19,sr20,sr21,sr22,sr23,sr25,sr26,sr27,sr28,sr29,sr30,sr33 \
        --groups 2 --file <the file> --url https://esmis.nal.usda.gov/... \
        --fetched 2026-11-27T07:53:36Z --sha256 71bc4633...
"""

import argparse
import base64
import dataclasses
import hashlib
import io
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
import xml.parsers.expat
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx
import xlrd
import xlwt
from xippios.core import InvalidRequestError, sync
from xippios.core.testing import (
    Scrub,
    fixture_from_response,
    fixture_path,
    fixture_text,
    send_once,
    write_fixture,
)
from xippios.usda.esmis import tasks as esmis

from xippios.usda.wasde._client import client
from xippios.usda.wasde.parse import parse_wasde_xml

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "tests" / "fixtures" / "files"
FIXTURES = ROOT / "tests" / "fixtures"
FIXTURE_DIRECTORY = "download_release_file"
"""The download fixture's directory: the task whose exchange it is (conventions §10)."""
KINDS = {"xml": "wasde_xml", "xls": "wasde_xls", "pdf": "wasde_pdf"}
"""Each format's file kind, the directory of its samples under ``tests/fixtures/files/``."""
CAP = 256 * 1024
"""The size every sample and fixture file stays under (sdk-core ADR-0040)."""
OPENING = re.compile(rb'<Report\b[^>]*\s[Nn]ame="wasde"[^>]*>')
"""The root's opening tag: ``<Report Name="wasde">``, or July 2010's, which names itself with
``name`` and carries a namespace."""
PAGE = re.compile(rb"<(sr\d+)>.*?</\1>", re.DOTALL)
AROUND_GROUPS = 4
"""The elements open around a table's groups: the root, the page's ``<srNN>``, its ``<Report>``
and the report item, whose child named ``..._Collection`` holds the groups."""
COPIED = {xlrd.XL_CELL_TEXT, xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_BOOLEAN}
"""The cell types the XLS copy keeps. An empty or blank cell holds no value to copy, nor
does a text cell holding no character, which xlwt writes as a blank one; a date or an
error cell is refused, since xlwt would write neither back as read."""

type Cells = dict[tuple[int, int], tuple[int, object]]
"""A sheet's cells that hold a value: type and value by row and column, from 0."""


@dataclasses.dataclass(frozen=True)
class Page:
    """One page of the file: its name and where its element and its lead-in sit.

    Attributes:
        name: The page's element name, e.g. ``"sr12"``.
        lead: Where the bytes before the element start: the end of the previous page,
            or of the root's opening tag for the first.
        start: Where the element starts, at ``<srNN>``.
        end: Where it ends, after ``</srNN>``.
    """

    name: str
    lead: int
    start: int
    end: int


@dataclasses.dataclass(frozen=True)
class Fetched:
    """One file of a release, downloaded once, by this run or before it.

    Attributes:
        url: The file's URL, as the release lists it.
        content: The file's bytes.
        fetched: When the file was complete, UTC, to the second.
        response: The exchange of the file's GET, sent by core's ``send_once`` through this
            package's client, where the run records the download's fixture; ``None`` where
            esmis's ``download_release_file`` downloaded the file, or it was on disk.
    """

    url: str
    content: bytes
    fetched: datetime
    response: httpx.Response | None


@dataclasses.dataclass(frozen=True)
class Sample:
    """One sample to write: its case, its bytes and what it keeps of the file.

    Attributes:
        case: The sample's name without its extension, e.g. ``"sr12_sr37"``.
        content: The sample's bytes.
        kept: What it keeps, for the provenance row, e.g. ``"sr12, sr37"``.
    """

    case: str
    content: bytes
    kept: str


def pages(content: bytes) -> tuple[int, list[Page]]:
    """The end of the root's opening tag and the file's pages, in file order.

    Raises:
        SystemExit: The file has no root named ``wasde``.
    """
    opening = OPENING.search(content)
    if opening is None:
        raise SystemExit("the file has no root <Report> named wasde; nothing written")
    head = opening.end()
    found, lead = [], head
    for match in PAGE.finditer(content, head):
        found.append(Page(match.group(1).decode("ascii"), lead, match.start(), match.end()))
        lead = match.end()
    return head, found


def cut(content: bytes, keep: Sequence[str]) -> Sample:
    """The XML sample keeping the pages ``keep``, named after them in file order.

    Raises:
        SystemExit: A page the file does not hold, or a cut that is not well-formed.
    """
    head, found = pages(content)
    by_name = {page.name: page for page in found}
    unknown = [name for name in keep if name not in by_name]
    if unknown:
        raise SystemExit(f"the file holds no page {unknown}; it holds {list(by_name)}")
    kept = [page for page in found if page.name in keep]
    sample = content[:head]
    sample += b"".join(content[page.lead : page.end] for page in kept)
    sample += content[found[-1].end :]
    ET.fromstring(sample)  # well-formed, or ParseError
    names = [page.name for page in kept]
    return Sample("_".join(names), sample, ", ".join(names))


def _space_before(content: bytes, index: int) -> int:
    """Where the run of whitespace that ends at ``index`` starts, ``index`` where none does."""
    while index and content[index - 1 : index].isspace():
        index -= 1
    return index


def first_groups(content: bytes, groups: int) -> bytes:
    """The XML ``content`` with each table of its pages cut to its first ``groups`` groups.

    A page's ``<Report>`` holds its tables, the report items, and each item its groups in one
    child named ``..._Collection``: a region, a commodity, a year or a row label each, with
    what it nests. Of each such collection the first ``groups`` stay byte for byte, and each
    later one is left out with the bytes before it, a line break and an indent in the indented
    files and none in those on one line; the bytes before the collection's closing tag stay. A
    collection that a group nests stays whole, so a group keeps all its rows and columns.
    """
    parser = xml.parsers.expat.ParserCreate()
    children: list[list[int]] = []
    """Where each open element's children start, the innermost element's last."""
    left_out: list[tuple[int, int]] = []

    def start(name: str, attributes: dict[str, str]) -> None:
        if children:
            children[-1].append(parser.CurrentByteIndex)
        children.append([])

    def end(name: str) -> None:
        starts = children.pop()
        if len(children) == AROUND_GROUPS and name.endswith("_Collection") and len(starts) > groups:
            closing = parser.CurrentByteIndex
            left_out.append(
                (_space_before(content, starts[groups]), _space_before(content, closing))
            )

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.Parse(content, True)
    kept, at = [], 0
    for begin, finish in left_out:
        kept.append(content[at:begin])
        at = finish
    kept.append(content[at:])
    return b"".join(kept)


def tables_first_groups(content: bytes, groups: int) -> bytes:
    """The XML ``content`` as ElementTree reads it, each table cut to its first ``groups`` groups.

    The groups that ``first_groups`` keeps, each collection of a report item's children cut to
    its first ``groups``, found by the tree and not by byte offsets, so ``grouped`` reads in it
    the records that a cut of each table's first groups gives.
    """
    root = ET.fromstring(content)
    for collection in root.iterfind("./*/*/*/*"):
        if collection.tag.endswith("_Collection"):
            del collection[groups:]
    return ET.tostring(root)


def grouped(sample: Sample, groups: int) -> Sample:
    """The XML sample cut to each table's first ``groups`` groups, named after it.

    ``parse_wasde_xml`` reads the cut, the pages it was cut from, and those pages with each
    table cut to its first ``groups`` groups by ``tables_first_groups``. The cut's records must
    be the last one's, in their order, and each of them one of the pages' own, in their order.

    Raises:
        SystemExit: The cut gives other records than each table's first groups, or a record
            that is not one of the pages', in their order.
    """
    content = first_groups(sample.content, groups)
    with tempfile.TemporaryDirectory(prefix="xippios-usda-wasde-cut-") as directory:
        cut_path, pages_path = Path(directory) / "cut.xml", Path(directory) / "pages.xml"
        first_path = Path(directory) / "first.xml"
        cut_path.write_bytes(content)
        pages_path.write_bytes(sample.content)
        first_path.write_bytes(tables_first_groups(sample.content, groups))
        kept, read = parse_wasde_xml(cut_path), parse_wasde_xml(pages_path)
        first = parse_wasde_xml(first_path)
    rest = iter(read)
    if (
        not kept
        or kept != first
        or not all(any(record == other for other in rest) for record in kept)
    ):
        raise SystemExit(
            f"the cut of {sample.case} to {groups} groups gives records that are not each "
            "table's first groups of the pages' own, in their order; nothing written"
        )
    return Sample(
        f"{sample.case}_first{groups}",
        content,
        f"{sample.kept}, each table's first {groups} groups",
    )


def cells(sheet: xlrd.sheet.Sheet) -> Cells:
    """Every cell of ``sheet`` that holds a value, by row and column.

    Raises:
        SystemExit: A cell of a type the copy does not keep (a date, an error).
    """
    found: Cells = {}
    for row in range(sheet.nrows):
        for column, cell in enumerate(sheet.row(row)):
            if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK) or cell.value == "":
                continue
            if cell.ctype not in COPIED:
                kind = xlrd.sheet.ctype_text.get(cell.ctype, cell.ctype)
                raise SystemExit(
                    f"sheet {sheet.name!r}, row {row}, column {column}: a {kind} cell, which "
                    "the copy does not keep; nothing written"
                )
            found[(row, column)] = (cell.ctype, cell.value)
    return found


def snake(name: str) -> str:
    """A sheet's name as a case's words, e.g. ``"WASDE Text"`` gives ``"wasde_text"``."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def copy_sheets(content: bytes, names: Sequence[str]) -> Sample:
    """The XLS sample: the sheets ``names`` copied cell by cell into a workbook of xlwt's.

    Raises:
        SystemExit: A sheet the workbook lacks, a cell the copy does not keep, or a copy
            that reads back other than the original.
    """
    originals: dict[str, Cells] = {}
    workbook = xlwt.Workbook()
    with xlrd.open_workbook(file_contents=content, logfile=io.StringIO(), on_demand=True) as book:
        missing = [name for name in names if name not in book.sheet_names()]
        if missing:
            raise SystemExit(f"the workbook has no sheet {missing}; it has {book.sheet_names()}")
        for name in names:
            originals[name] = cells(book.sheet_by_name(name))
            target = workbook.add_sheet(name)
            for (row, column), (ctype, value) in originals[name].items():
                target.write(row, column, bool(value) if ctype == xlrd.XL_CELL_BOOLEAN else value)
    buffer = io.BytesIO()
    workbook.save(buffer)
    sample = buffer.getvalue()
    with xlrd.open_workbook(file_contents=sample, logfile=io.StringIO()) as copy:
        if copy.sheet_names() != list(names):
            raise SystemExit(f"the copy has the sheets {copy.sheet_names()}, not {list(names)}")
        for name in names:
            copied = cells(copy.sheet_by_name(name))
            differ = sorted(
                place
                for place in originals[name].keys() | copied.keys()
                if originals[name].get(place) != copied.get(place)
            )
            if differ:
                raise SystemExit(
                    f"the copy of sheet {name!r} reads back other than the original in "
                    f"{len(differ)} cells, the first at (row, column) {differ[:5]}; nothing written"
                )
    kept = ", ".join(names)
    return Sample(
        "_".join(snake(name) for name in names),
        sample,
        f"sheets {kept}, copied cell by cell (values and types, no formatting) into a workbook "
        "written with xlwt",
    )


def on_disk(path: Path, url: str, fetched: datetime) -> Fetched:
    """A file downloaded before, with the URL and the time recorded at its download."""
    return Fetched(url, path.read_bytes(), fetched, None)


async def fetch(release_id: int, format: str, name: str | None, *, record: bool) -> Fetched:
    """The release's file named ``name``, or its first in ``format``, downloaded once.

    Without ``record`` by esmis's ``download_release_file``, into a temporary directory that
    is removed; with ``record`` by core's ``send_once`` through this package's client, so
    that the fixture records the exchange, after esmis's ``get_release`` read the release.

    Raises:
        SystemExit: The release has no file in ``format`` or of that name, or the GET
            answered no 200.
    """
    if not record:
        with tempfile.TemporaryDirectory(prefix="xippios-usda-wasde-cut-") as directory:
            dest = Path(directory) / f"release.{format}"
            try:
                answer = await esmis.download_release_file_async(
                    release_id, dest=dest, format=format, name=name
                )
            except InvalidRequestError as error:
                raise SystemExit(str(error)) from None
            content = dest.read_bytes()
        complete = answer.data.retrieved_at.astimezone(UTC).replace(microsecond=0)
        return Fetched(str(answer.meta.request["url"]), content, complete, None)
    files = (await esmis.get_release_async(release_id)).data.release_files()
    chosen = next(
        (file for file in files if file.format == format and name in (None, file.name)), None
    )
    if chosen is None:
        wanted = f"{format} file" if name is None else f"{format} file named {name}"
        listed = ", ".join(file.name for file in files) or "none"
        raise SystemExit(f"release {release_id} has no {wanted}; its files: {listed}")
    response = await send_once.async_fn(client, chosen.url, max_read_bytes=None)
    fetched = datetime.now(UTC).replace(microsecond=0)
    if response.status_code != 200:
        raise SystemExit(f"GET {chosen.name} answered HTTP {response.status_code}")
    return Fetched(chosen.url, response.content, fetched, response)


def write_download_fixture(
    response: httpx.Response, sample: bytes, case: str, *, binary: bool
) -> Path:
    """The download's replay fixture: the recorded exchange, its body the sample.

    A sample that is the whole file leaves the exchange as recorded; another becomes the
    body, marked ``sample`` with the whole file's size and sha256. Core's ``write_fixture``
    writes it; a fixture of 256 KiB or more is refused and nothing written.
    """
    recorded = fixture_from_response(response, scrub=Scrub(allow_binary=binary))
    content = response.content
    fixture = recorded
    if sample != content:
        body = base64.b64encode(sample).decode("ascii") if binary else sample.decode("utf-8")
        rewritten = recorded.response.model_copy(
            update={
                "body": body,
                "body_base64": binary,
                "sample": True,
                "original_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        )
        fixture = recorded.model_copy(update={"response": rewritten})
    path = fixture_path(FIXTURES, FIXTURE_DIRECTORY, case)
    size = len(fixture_text(fixture).encode())
    if size >= CAP:
        raise SystemExit(f"the fixture would be {size} bytes, over 256 KiB")
    write_fixture(fixture, path)
    return path


def arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    """The run's arguments, refused by argparse where they do not go together."""
    parser = argparse.ArgumentParser(description="Cut WASDE samples from one release's file.")
    parser.add_argument("--release", type=int, required=True, help="ESMIS release id")
    parser.add_argument("--format", choices=sorted(KINDS), default="xml", help="the file read")
    parser.add_argument("--name", help="the file's name, where the release has several")
    parser.add_argument(
        "--keep",
        action="append",
        help="xml: pages to keep in one sample, comma-separated, e.g. sr12,sr37; repeatable",
    )
    parser.add_argument(
        "--sheet", action="append", help="xls: a sheet to keep, e.g. 'WASDE Text'; repeatable"
    )
    parser.add_argument(
        "--groups", type=int, help="xml: cut each table of the pages kept to its first N groups"
    )
    parser.add_argument("--prefix", default="", help="the samples' month, e.g. 2014_10")
    parser.add_argument("--fixture", help="the sample to record the download fixture with")
    parser.add_argument("--case", help="the fixture's case; <file>_<ext> by default")
    parser.add_argument("--sha256", help="refuse to write unless the file has this sha256")
    parser.add_argument("--save", type=Path, help="write the downloaded file whole to this path")
    parser.add_argument("--file", type=Path, help="cut this file, downloaded before")
    parser.add_argument("--url", help="with --file: the URL it was downloaded from")
    parser.add_argument(
        "--fetched",
        type=datetime.fromisoformat,
        help="with --file: when, e.g. 2026-11-27T07:53:28Z",
    )
    args = parser.parse_args(argv)
    if bool(args.keep) != (args.format == "xml"):
        parser.error("--keep goes with --format xml, which needs it")
    if bool(args.sheet) != (args.format == "xls"):
        parser.error("--sheet goes with --format xls, which needs it")
    if args.groups is not None and args.format != "xml":
        parser.error("--groups goes with --format xml")
    if args.groups is not None and args.groups < 1:
        parser.error("--groups keeps 1 group at least")
    if args.file and not (args.url and args.fetched and args.sha256):
        parser.error("--file needs --url, --fetched and --sha256, as its download recorded them")
    if args.file and (args.fixture or args.name or args.save):
        parser.error("--file downloads nothing: it takes no --fixture, no --name and no --save")
    if not args.file and (args.url or args.fetched):
        parser.error("--url and --fetched go with --file")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    """Read the file, downloaded once or on disk, and write the samples and the fixture."""
    args = arguments(argv)
    if args.file:
        downloaded = on_disk(args.file, args.url, args.fetched)
    else:
        downloaded = sync(fetch)(args.release, args.format, args.name, record=bool(args.fixture))
    url, content, fetched = downloaded.url, downloaded.content, downloaded.fetched
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    if args.sha256 and digest != args.sha256:
        raise SystemExit(f"the file's sha256 is {digest}, not {args.sha256}; nothing written")
    name = url.rsplit("/", 1)[-1]
    stem, _, extension = name.rpartition(".")
    if args.format == "xml":
        samples = [cut(content, keep.split(",")) for keep in args.keep]
        if args.groups:
            samples = [grouped(sample, args.groups) for sample in samples]
    elif args.format == "xls":
        samples = [copy_sheets(content, args.sheet)]
    else:
        samples = [Sample(stem, content, "the whole file")]
    if args.prefix:
        samples = [
            dataclasses.replace(sample, case=f"{args.prefix}_{sample.case}") for sample in samples
        ]
    by_case = {sample.case: sample for sample in samples}
    oversized = {
        sample.case: len(sample.content) for sample in samples if len(sample.content) >= CAP
    }
    if oversized:
        raise SystemExit(f"samples over 256 KiB: {oversized}; nothing written")
    if args.fixture and args.fixture not in by_case:
        raise SystemExit(f"--fixture {args.fixture} names no sample of {list(by_case)}")
    directory = FILES / KINDS[args.format]
    directory.mkdir(parents=True, exist_ok=True)
    stamp = fetched.isoformat().replace("+00:00", "Z")
    for sample in samples:
        file = f"{sample.case}.{extension.lower()}"
        (directory / file).write_bytes(sample.content)
        row = f"| `{KINDS[args.format]}/{file}` | {args.release} | {url} | {len(content)} "
        print(f"{row}| {digest} | {sample.kept} | {stamp} |")  # noqa: T201
    if args.fixture:
        assert downloaded.response is not None, "a run with --fixture keeps the exchange"
        case = args.case or f"{stem}_{extension.lower()}"
        binary = args.format != "xml"
        body = by_case[args.fixture].content
        path = write_download_fixture(downloaded.response, body, case, binary=binary)
        print(f"fixture: {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
