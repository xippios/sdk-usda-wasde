"""Task functions, the public API: the adapters serve ``__all__`` (conventions §2).

``/add-endpoint`` adds them.

This package sends no request of its own: ESMIS's catalog and the download are
``xippios-usda-esmis``'s tasks, which it imports with their models and nothing else, never
``api/`` or ``_client`` (sdk-core ADR-0021), for the publication whose ESMIS identifier is
``"wasde"``. Every argument after the first is passed to them by name. The pace is
esmis's client's, 30 requests a minute.

What every task follows:

- ``meta.source`` is this package's, ``"usda-wasde"``; ``meta.retrieved_at`` is the time
  esmis's client retrieved its answer, the oldest of the release list's and each file's for
  the tasks that read a file (conventions §4). Esmis's client keeps its answers for 300
  seconds, so a repeated read of a page of the list or of a release sends nothing.
- A report is named by its year and its month, two integers, positional and first
  (https://github.com/xippios/sdk-usda-esr/issues/60, part 1), and is the month's latest
  release by ESMIS's printed date of ``release_datetime`` that carries the file read; every
  other argument is keyword-only. A month from 1 to 12 is checked before anything is sent.
- Of the release's files of the format read, a task reads the first that ESMIS lists whose
  name marks no original, revision or special report (``PASSED_OVER``), else the first:
  August 2013 reads ``wasde-08-12-2013.xml``, listed after ``ORIGwasde-08-12-2013.xml``
  (https://github.com/xippios/sdk-usda-wasde/issues/20), and May 2001's narrative
  ``wasde-05-10-2001.pdf``, listed after ``wasde-05-10-2001_wheat-revision.pdf``.
  ``release_id`` and ``name``, the words of xippios-usda-esmis's ``download_release_file``,
  name the release and the file instead
  (https://github.com/xippios/sdk-usda-wasde/issues/16). With ``release_id`` the release is
  read by its id, ``esmis.get_release``, and the list is not walked; an id that is no WASDE
  release or one of another month is refused with ``InvalidRequestError`` naming both dates.
  ``name`` is the file's name as ESMIS lists it, the latest release of the month that lists
  it read; a name that no release read lists, or one of a format the task does not read, is
  refused with ``InvalidRequestError`` naming the release's files. Both refusals come before
  any file is requested. ``meta.notes`` names the month's other releases that carry a file of
  the format read, where the walk found several, and the release's other files of the format
  read.
- ``get_data``, ``list_tables``, ``list_commodities``, ``list_regions`` and
  ``list_attributes`` read the release's XML (``parse.wasde_xml``) and refuse a month before
  July 2010, the first with an XML
  file, before anything is sent (the maintainer's decision of 2026-11-27). Where the
  release has an XLS, ``list_commodities`` reads it too wherever the month's records hold
  one of pages 12 to 15, and ``get_data`` wherever its ``table``, ``region`` and
  ``attribute`` keep one, whatever its ``commodity`` then keeps, for the block titles that
  name those tables' commodities (``parse.wasde_xls.read_block_titles``); where the XLS does
  not give them, the fixed table of the report's layout names them
  (``parse.wasde_xml.LAYOUT``; sdk-core ADR-0060, decision 7, amendment 2026-11-29).
  ``get_data`` reads it too wherever those filters keep a record of the U.S. pages, 11 to 17
  and 31 to 34, for the unit it prints over each value, which their XML states for no row
  (``parse.wasde_xls.read_units``; sdk-core ADR-0060, decision 7): where it gives none, a
  note names the pages whose units stay empty, and why.
  ``list_tables``, ``list_regions`` and ``list_attributes`` never read the XLS.
- ``get_report_text`` reads the release's XLS, sheet ``WASDE Text``, or its PDF's narrative
  pages, text only, where the release has no XLS, or its XLS has no such sheet, no text in
  it or only its placeholder (``parse.wasde_xls.PLACEHOLDER``) while the release has a PDF
  (sdk-core ADR-0020 decision 4). Where that PDF cannot be read, or the release has none,
  the placeholder answers, as it did in 0.3.0, and a note says why. It refuses no month
  before July 2010: an older month's narrative is read as far back as ESMIS's list of
  releases is walked.
- ESMIS serves a month's file whole and filters nothing in it, so the package filters after
  the fetch (conventions §2; sdk-core ADR-0061, decision 2): ``get_data``'s ``commodity``,
  ``region``, ``table`` and ``attribute`` keep the records whose ``_label`` equals them, and
  the lists' ``search`` the rows where its text occurs, ignoring case (core's ``matches``).
- Each call downloads its files into a temporary directory, which it removes, and keeps no
  file between calls. Each task's description states the most requests that one call
  sends and, at the 4 attempts that esmis's client gives each, the most it can spend
  (conventions §8).
- A task that reads a file answers ``meta.endpoint`` the file's name as ESMIS catalogs it
  (``"wasde1026.xml"``), ``meta.vintage`` the ESMIS release id (``"796099"``; sdk-core
  ADR-0060, decision 8), ``meta.published_at`` the release time as ESMIS prints it with
  its ``+0000`` dropped, flagged ``published_at_naive`` (sdk-core ADR-0041), and
  ``meta.request`` the arguments given, none left ``None``, with the release id and the
  file's URL, and ``xls_url`` where a record reads its commodity or its unit from the XLS.
  The file's
  name in ``meta.endpoint`` says which of a release's files of the format answered.
- A month in the past in which ESMIS lists no WASDE answers the empty list with a note, and
  a month after the latest release raises ``NotFoundError`` naming it, the first row of
  ESMIS's first page of WASDE's releases (https://github.com/xippios/sdk-usda-esr/issues/88).
  One call reads at most 24 pages of that list, back to about 1982: a month further back is
  refused after them. A refusal after a request says what was sent.
- ``list_releases`` keeps esmis's ``meta.endpoint`` (``esmis_api_release_findByIdentifier``)
  and its ``meta.total``.
"""

import calendar
import contextlib
import re
import tempfile
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from pathlib import Path

from xippios.core import (
    Downloaded,
    InvalidRequestError,
    NotFoundError,
    Result,
    ResultCap,
    ResultMeta,
    ValidationError,
    XippiosError,
    matches,
    sync,
)
from xippios.usda.esmis import tasks as esmis
from xippios.usda.esmis.models import Release as EsmisRelease
from xippios.usda.esmis.models import ReleaseFile

from xippios.usda.wasde._client import SOURCE
from xippios.usda.wasde.models import (
    Release,
    WasdeAttribute,
    WasdeCommodity,
    WasdePdfPage,
    WasdeRecord,
    WasdeRegion,
    WasdeTable,
    WasdeXlsText,
)
from xippios.usda.wasde.parse.wasde_pdf import parse_wasde_pdf
from xippios.usda.wasde.parse.wasde_xls import (
    PLACEHOLDER,
    TEXT_SHEET,
    parse_wasde_xls,
    read_block_titles,
    read_units,
    unit_pages,
)
from xippios.usda.wasde.parse.wasde_xml import PAGES, parse_wasde_xml

__all__ = [
    "get_data",
    "get_report_text",
    "list_attributes",
    "list_commodities",
    "list_regions",
    "list_releases",
    "list_tables",
]

# A task named here is Python-only: no tool, no route; the adapters skip it (sdk-core ADR-0040
# decision 4). None is.
BULK_TASKS: frozenset[str] = frozenset()

# MCP_CAPS, only where a tool needs a result cap of its own (conventions §8, sdk-core
# ADR-0038). get_data's holds every table of a month whole, which an agent reads as one
# (ADR-0038, decision 4), by the maintainer's decision on the review of the cap: measured on
# the files of 2010 to 2026 that docs/upstream/OBSERVED.md records as read whole, the largest
# and the longest of their 34 tables is World Cotton Supply and Use, pages 26 and 27 under one
# title, 588 records of at most 537,886 bytes, September 2022's, so 640 rows, room for one
# more region of 28 records, and 655,360 bytes, ten times the default and more than a fifth
# above that, hold it; the nine samples' largest, page 35's, is 338,191 bytes
# (tests/test_tasks.py). An answer may pass 500,000 bytes. It is unpaged: a continuation
# would run the task again and download the month's file again (sdk-core ADR-0061,
# decision 9). Its note names the filters and the tools that list them (ADR-0038, decisions
# 2 and 3). Every other tool keeps the default, 200 rows or 64 KB: list_attributes' longest
# answer of those files, April 2015's, is 138 rows of 21,936 bytes (tests/test_tasks.py).
MCP_CAPS: Mapping[str, ResultCap] = {
    "get_data": ResultCap(
        max_rows=640,
        max_bytes=655_360,
        note=(
            "pass table, from usda_wasde_list_tables, to read one table whole, and commodity, "
            "region or attribute, from usda_wasde_list_commodities, usda_wasde_list_regions "
            "and usda_wasde_list_attributes, to read a part of it; each keeps the records "
            "whose _label equals it"
        ),
    ),
}

MCP_INSTRUCTIONS = (
    "USDA WAOB World Agricultural Supply and Demand Estimates via xippios. "
    "Tools are read-only. "
    "Where list tools (usda_wasde_list_*) exist, call them first to find valid values, "
    "then query."
)
"""The server's instructions, which core's tool set reads from this module (sdk-core
ADR-0063, decision 7)."""

PUBLICATION = "wasde"
"""WASDE's publication identifier in ESMIS, which esmis's release tasks take."""

READ_NOTHING = "ESMIS's list of WASDE releases was read, and no file was requested."
"""What a refusal after the list's read and before a download says was sent (conventions §5)."""

READ_BY_ID = "ESMIS's release was read by its id, and no file was requested."
"""What a refusal after the lookup of ``release_id`` and before a download says was sent."""

PASSED_OVER = re.compile(r"(?:ORIG|R1)|wasde-\d{2}-\d{2}-\d{4}[^.]")
"""The names of the files a release lists beside the report's own, which a task passes over
where a file of the format with another name stands (``docs/upstream/OBSERVED.md``, "File
names"): a name that starts with ``ORIG`` or ``R1``, the original and the first revision of
a report that the plain file replaced, in August 2013 ``ORIGwasde-08-12-2013.xml`` and in
July 2013 workbooks and PDFs, the plain workbook the last of three ("The files of a month
with several"); and a name that runs on after ``wasde-MM-DD-YYYY`` before its extension, a
revision table or a special report of 2001 to 2008, ``wasde-05-10-2001_wheat-revision.pdf``
listed before ``wasde-05-10-2001.pdf``."""

_WALK_REFUSED = "the walk needs more than"
"""The opening of core's refusal of a walk past its bound, which esmis's ``list_releases``
raises (sdk-core ADR-0034); the refusal names esmis's ``page``, which no task here takes."""

FIRST_XML = (2010, 7)
"""The year and month of the first WASDE release with an XML file, that of 2010-07-09
(release 95659), as observed on 2026-10-28 (``docs/upstream/OBSERVED.md``)."""

TXT_TABLES = "https://github.com/xippios/sdk-usda-wasde/issues/31"
"""The issue that asks for the TXT tables of the releases before July 2010."""

_FIRST_XML_RELEASE = "the first with an XML file is that of 2010-07-09 (release 95659)"


def _month(year: int, month: int) -> tuple[date, date]:
    """The first and the last day of the month; a month outside 1 to 12 is refused."""
    if not 1 <= month <= 12:
        raise InvalidRequestError(
            f"month must be 1 to 12, e.g. 10 for October; got {month}. Nothing was sent.",
            source=SOURCE,
        )
    if not 1 <= year <= 9999:
        raise InvalidRequestError(
            f"year must be a year such as 2026; got {year}. Nothing was sent.", source=SOURCE
        )
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _with_tables(year: int, month: int) -> tuple[date, date]:
    """The month's first and last day; a month before July 2010 is refused as well."""
    bounds = _month(year, month)
    if (year, month) < FIRST_XML:
        raise InvalidRequestError(
            f"{year}-{month:02d} is before July 2010, the first month whose WASDE has an XML "
            "file, from which this package reads the tables; the releases before it carry "
            f"them as TXT files, which it does not read ({TXT_TABLES}). Nothing was sent.",
            source=SOURCE,
        )
    return bounds


def _release(release: EsmisRelease) -> Release:
    """ESMIS's release projected: its id and time copied, its files as esmis reads them."""
    return Release.project(release, files=release.release_files())


def _formats(release: Release) -> str:
    """The release's formats in ESMIS's order, each once, e.g. ``"pdf, txt"``."""
    return ", ".join(dict.fromkeys(file.format for file in release.files)) or "none"


def _carrying(
    releases: list[Release],
    formats: tuple[str, ...],
    refusal: str,
    after: str = "",
    sent: str = READ_NOTHING,
) -> Release:
    """Of the releases checked, the latest that carries a file in one of ``formats``.

    The latest by release time, the first ESMIS lists where several share it (in 2010-12
    and 2014-01 a later release carries a TXT or an ASC file only). None is refused with
    ``NotFoundError``: ``refusal`` opens the message, then every release checked with its
    formats, then ``after`` and ``sent``, what was sent.
    """
    carrying = [
        release for release in releases if any(file.format in formats for file in release.files)
    ]
    if carrying:
        return max(carrying, key=lambda release: release.release_datetime)
    listed = "; ".join(f"{_day(release)} has {_formats(release)}" for release in releases)
    raise NotFoundError(f"{refusal}: {listed}.{after} {sent}", source=SOURCE)


def _day(release: Release) -> str:
    """A release by its id and its printed date, e.g. ``release 95621 (2013-08-12)``."""
    return f"release {release.id} ({release.release_datetime:%Y-%m-%d})"


def _or(items: Sequence[str]) -> str:
    """``a``, ``a or b``, ``a, b or c``."""
    return " or ".join(item for item in (", ".join(items[:-1]), items[-1]) if item)


def _files(release: Release, format: str) -> list[ReleaseFile]:
    """The release's files of ``format``, the one a task reads without ``name`` first.

    In ESMIS's order, those whose names ``PASSED_OVER`` matches after the others, so the first
    is the first of the report's own, else the first file; empty where the release has no
    file of the format.
    """
    files = [file for file in release.files if file.format == format]
    return sorted(files, key=lambda file: bool(PASSED_OVER.match(file.name)))


def _named(
    releases: list[Release], name: str, formats: tuple[str, ...], period: str, sent: str
) -> tuple[Release, ReleaseFile]:
    """The latest of ``releases`` that lists a file named ``name``, and that file.

    Refused with ``InvalidRequestError``, ``sent`` closing the message: a name that no release
    lists, naming each release's files, and a file of a format outside ``formats``, naming the
    release's files of those.
    """
    listing = [release for release in releases if any(f.name == name for f in release.files)]
    if not listing:
        files = "; ".join(
            f"{_day(release)} has {', '.join(f.name for f in release.files) or 'no file'}"
            for release in releases
        )
        raise InvalidRequestError(
            f"no WASDE release of {period} that was read has a file named {name!r}: {files}. "
            f"{sent}",
            source=SOURCE,
        )
    release = max(listing, key=lambda release: release.release_datetime)
    chosen = next(file for file in release.files if file.name == name)
    if chosen.format not in formats:
        readable = ", ".join(f.name for f in release.files if f.format in formats) or "none"
        raise InvalidRequestError(
            f"{name} is release {release.id}'s {chosen.format.upper()} file, and this task reads "
            f"an {' or '.join(kind.upper() for kind in formats)} file, of which the release "
            f"has {readable}. {sent}",
            source=SOURCE,
        )
    return release, chosen


def _others(
    releases: list[Release], release: Release, period: str, formats: tuple[str, ...]
) -> list[str]:
    """The note naming the month's releases not read, where the walk found several.

    Only those that carry a file of one of ``formats``, the formats the task reads, since
    ``release_id`` reads nothing of another: in 2014-01 the release of 2014-01-23 carries an
    ASC file alone (``docs/upstream/OBSERVED.md``, "Files by year").
    """
    carrying = [other for other in releases if any(file.format in formats for file in other.files)]
    others = [_day(other) for other in carrying if other.id != release.id]
    if not others:
        return []
    kinds = " or ".join(kind.upper() for kind in formats)
    return [
        f"ESMIS lists {len(carrying)} WASDE releases with an {kinds} file in {period}: "
        f"{_day(release)} was read, not {_or(others)}; release_id reads another."
    ]


def _other_files(release: Release, chosen: ReleaseFile, *, by_name: bool = True) -> list[str]:
    """The note naming the release's files of the format read that were not read.

    ``by_name`` says that ``name`` reaches them, as it does the file a task reads first, and
    not the workbook that ``get_data`` reads for its block titles.
    """
    others = [f.name for f in _files(release, chosen.format) if f.name != chosen.name]
    if not others:
        return []
    reach = "; name reads another" if by_name else ""
    return [
        f"Release {release.id} lists {len(others) + 1} {chosen.format.upper()} files: "
        f"{chosen.name} was read, not {_or(others)}{reach}."
    ]


def _walk_refused(since: str) -> str:
    """Esmis's refusal of a walk from ``since`` past its bound, in this package's words."""
    return (
        f"{since} lies further back than one call reads ESMIS's list of WASDE releases: its "
        f"{esmis.WALK_PAGES} pages from the newest were read, {esmis.WALK_PAGES} requests, "
        "back to about 1982"
    )


async def _releases(year: int, month: int, bounds: tuple[date, date]) -> Result[list[Release]]:
    """Every release of the month, with the list's ``meta``; none for a past month without.

    Requests: the pages of esmis's ``list_releases`` from the newest to the first whose
    newest release is dated before the month, at most 24, and, for a month without a
    release, ESMIS's first page once more for the latest, which esmis's cache answers. A
    month after the latest is refused with ``NotFoundError`` naming it, and a month further
    back than 24 pages reach with ``InvalidRequestError``.
    """
    since, until = bounds
    try:
        listed = await esmis.list_releases_async(PUBLICATION, since=since, until=until)
    except InvalidRequestError as error:
        if not str(error).startswith(_WALK_REFUSED):
            raise
        refusal = _walk_refused(f"{year}-{month:02d}")
        raise InvalidRequestError(f"{refusal}, and no file was requested.", source=SOURCE) from None
    releases = [_release(item) for item in listed.data]
    if releases:
        return Result(data=releases, meta=listed.meta)
    first = await esmis.list_releases_async(PUBLICATION, page=0)
    if not first.data:
        raise NotFoundError(f"ESMIS lists no WASDE release. {READ_NOTHING}", source=SOURCE)
    latest = first.data[0].release_datetime
    if (year, month) > (latest.year, latest.month):
        raise NotFoundError(
            f"ESMIS lists no WASDE release in {year}-{month:02d} yet: the latest is that of "
            f"{latest:%Y-%m} (release {first.data[0].id}, {latest:%Y-%m-%d}). {READ_NOTHING}",
            source=SOURCE,
        )
    return Result(data=[], meta=listed.meta)


async def _candidates(
    year: int, month: int, bounds: tuple[date, date], release_id: int | None
) -> tuple[list[Release], ResultMeta, str]:
    """The releases a task chooses from, the ``meta`` of their read and what was sent.

    Without ``release_id``, every release of the month, by the walk of ``_releases``. With
    it, the release that ESMIS answers for the id, one request, ``esmis.get_release``, whose
    answer esmis's cache gives the download's lookup again; a release that is no WASDE
    release, or one of another month by its printed date, is refused with
    ``InvalidRequestError`` naming both dates, and an id ESMIS does not know raises esmis's
    ``NotFoundError``.
    """
    if release_id is None:
        listed = await _releases(year, month, bounds)
        return listed.data, listed.meta, READ_NOTHING
    found = await esmis.get_release_async(release_id)
    upstream = found.data
    printed = upstream.release_datetime
    if PUBLICATION not in upstream.identifier:
        raise InvalidRequestError(
            f"release {release_id} is no WASDE release: ESMIS lists it as {upstream.title!r} "
            f"({', '.join(upstream.identifier)}) of {printed:%Y-%m-%d}, where the WASDE of "
            f"{year}-{month:02d} was asked for. {READ_BY_ID}",
            source=SOURCE,
        )
    if (printed.year, printed.month) != (year, month):
        raise InvalidRequestError(
            f"release {release_id} is the WASDE of {printed:%Y-%m-%d}, not of "
            f"{year}-{month:02d}: pass year={printed.year} and month={printed.month} with it. "
            f"{READ_BY_ID}",
            source=SOURCE,
        )
    return [_release(upstream)], found.meta, READ_BY_ID


def _none_in(year: int, month: int, listed: ResultMeta, request: dict[str, object]) -> ResultMeta:
    """The meta of a past month without a WASDE: the list's, with a note (conventions §4)."""
    return ResultMeta(
        source=SOURCE,
        endpoint=listed.endpoint,
        retrieved_at=listed.retrieved_at,
        request={name: value for name, value in request.items() if value is not None},
        notes=[f"ESMIS lists no WASDE release in {year}-{month:02d}, so no file was read."],
    )


def _meta(
    downloaded: Result[Downloaded],
    release: Release,
    request: dict[str, object],
    *read: ResultMeta,
    xls_url: str | None = None,
    notes: Sequence[str] = (),
) -> ResultMeta:
    """The meta of a task that reads a release's file, dated by its oldest read (§4).

    ``request`` is what the caller gave, with the release id, the file's URL and, where a
    record read its commodity or its unit from the XLS, ``xls_url``, built whole by
    ``ResultMeta``, so that its drop of a top-level ``None`` and its redaction reach every key
    (conventions §4).
    ``notes`` name the releases and the files not read.
    """
    return ResultMeta(
        source=SOURCE,
        endpoint=downloaded.meta.endpoint,
        retrieved_at=min(meta.retrieved_at for meta in (downloaded.meta, *read)),
        published_at=downloaded.meta.published_at,
        published_at_naive=downloaded.meta.published_at_naive,
        vintage=release.id,
        request={
            **request,
            "release_id": int(release.id),
            "url": downloaded.meta.request["url"],
            "xls_url": xls_url,
        },
        notes=list(notes),
    )


def _never(records: Sequence[WasdeRecord]) -> bool:
    """A task that reads no commodity needs no XLS."""
    return False


def _no_page(records: Sequence[WasdeRecord]) -> list[int]:
    """A task that reads no unit needs no page of the XLS."""
    return []


def _pages(pages: Sequence[int]) -> str:
    """``page 11``, ``pages 11 and 12``, ``pages 11, 12 and 13``."""
    if len(pages) == 1:
        return f"page {pages[0]}"
    return f"pages {', '.join(str(page) for page in pages[:-1])} and {pages[-1]}"


def _units_left(pages: Sequence[int], why: str) -> str:
    """The note of the U.S. pages whose units stay empty, and why."""
    return f"The units of {_pages(pages)} are left empty: their XML states none, and {why}."


async def _read(
    year: int,
    month: int,
    request: dict[str, object],
    release_id: int | None = None,
    name: str | None = None,
    *,
    needs_titles: Callable[[list[WasdeRecord]], bool] = _never,
    needs_units: Callable[[list[WasdeRecord]], list[int]] = _no_page,
) -> Result[list[WasdeRecord]]:
    """The records of the month's XML, read with what its XLS gives where the records need it.

    The release is the month's latest that carries an XML file, or the one ``release_id``
    names, and the file the first of ``_files``, or the one ``name`` names
    (``_candidates``, ``_named``). Its XML is downloaded into a temporary directory and parsed,
    refused unless it holds pages 8 to 37 (``PAGES``), its records of pages 12 to 15 taking
    their commodity from the fixed table of the layout and those of the U.S. pages no unit.
    Where ``needs_titles`` asks the block titles of those records, or ``needs_units`` names
    U.S. pages whose units it needs, and the release has an XLS, the first of ``_files`` is
    downloaded and the XML read again with its block titles and its units.
    An XLS that cannot be read, its download refused or its workbook one xlrd cannot read,
    leaves the layout's commodity and no unit, and so do sheets that give no page as many
    titles as tables or do not print a page's values as its XML does, for that page. A
    note names the pages of ``needs_units`` whose units stay empty, and why. The answer
    names ``xls_url`` where a record reads its commodity or its unit from the XLS, and else
    none, and its notes the releases and the files not read. The directory is removed.
    """
    bounds = _with_tables(year, month)
    period = f"{year}-{month:02d}"
    releases, listed, sent = await _candidates(year, month, bounds, release_id)
    if not releases:
        return Result(data=[], meta=_none_in(year, month, listed, request))
    if name is None:
        release = _carrying(
            releases,
            ("xml",),
            f"no WASDE release of {period} has an XML file",
            f" Of the WASDE releases ESMIS lists, {_FIRST_XML_RELEASE}.",
            sent,
        )
        chosen = _files(release, "xml")[0]
    else:
        release, chosen = _named(releases, name, ("xml",), period, sent)
    notes = [*_others(releases, release, period, ("xml",)), *_other_files(release, chosen)]
    read = [listed]
    xls_url: str | None = None
    with tempfile.TemporaryDirectory(prefix="xippios-usda-wasde-") as directory:
        xml = Path(directory) / "release.xml"
        downloaded = await esmis.download_release_file_async(
            int(release.id), name=chosen.name, dest=xml
        )
        records = _parsed(downloaded, release, lambda: parse_wasde_xml(xml, pages=PAGES))
        workbooks = _files(release, "xls")
        titled, wanted = needs_titles(records), needs_units(records)
        unread = "the release lists no XLS, whose sheets print them"
        if workbooks and (titled or wanted):
            xls = Path(directory) / "release.xls"
            titles: dict[int, list[str]] = {}
            units: dict[int, list[str | None]] = {}
            unread = "the release's XLS could not be read"
            with contextlib.suppress(XippiosError):
                workbook = await esmis.download_release_file_async(
                    int(release.id), name=workbooks[0].name, dest=xls
                )
                if titled:
                    titles = read_block_titles(xls)
                if wanted:
                    units = read_units(xls, records)
                    unread = f"{workbooks[0].name} does not print their values as their XML does"
            wanted = [page for page in wanted if page not in units]
            if titles or units:
                records = _parsed(
                    downloaded,
                    release,
                    lambda: parse_wasde_xml(xml, block_titles=titles, units=units, pages=PAGES),
                )
                if any(r.commodity_source == "xls" or r.unit_source == "xls" for r in records):
                    xls_url = str(workbook.meta.request["url"])
                    read.append(workbook.meta)
                    notes.extend(_other_files(release, workbooks[0], by_name=False))
        if wanted:
            notes.append(_units_left(wanted, unread))
    meta = _meta(downloaded, release, request, *read, xls_url=xls_url, notes=notes)
    return Result(data=records, meta=meta)


def _parsed[T](downloaded: Result[Downloaded], release: Release, parse: Callable[[], T]) -> T:
    """What ``parse`` reads of the file downloaded; its refusal names that file (§5)."""
    try:
        return parse()
    except ValidationError as error:
        raise ValidationError(
            f"{downloaded.meta.endpoint} of release {release.id} was downloaded and could not "
            f"be read: {error}",
            raw=error.raw,
            source=SOURCE,
        ) from None


def _on_layout(records: Sequence[WasdeRecord]) -> bool:
    """Whether a record takes its commodity from the fixed table of the layout."""
    return any(record.commodity_source == "layout" for record in records)


def _kept(
    record: WasdeRecord, table: str | None, region: str | None, attribute: str | None
) -> bool:
    """Whether ``get_data``'s filters that read no XLS keep the record: table, region, attribute."""
    return (
        (table is None or record.table_label == table)
        and (region is None or record.region_label == region)
        and (attribute is None or record.attribute_label == attribute)
    )


async def get_data_async(
    year: int,
    month: int,
    *,
    commodity: str | None = None,
    region: str | None = None,
    table: str | None = None,
    attribute: str | None = None,
    release_id: int | None = None,
    name: str | None = None,
) -> Result[list[WasdeRecord]]:
    """Every value of a month's WASDE tables, one record each, complete in itself.

    Read from the release's XML, pages 8 to 37: 6543 values for October 2026. A record
    holds the page's title with the report's number, the month, table, commodity, region,
    market year, forecast month, row label, class, statistic, unit, the value as printed
    with its number, its footnotes, each label beside its ``_label``. The XLS names the
    commodities of pages 12 to 15, else the report's layout (``commodity_source``), and the
    U.S. pages' units (``unit_source``). After the fetch, the filters keep the records
    whose ``_label`` equals them. Requests: the pages of ESMIS's list from the newest to one
    past the month, at most 24, the release, the XML, and the XLS: 27 at most, 108 with 4
    attempts each. ``release_id`` reads no list: 3 at most, 12. A month before July 2010
    raises ``InvalidRequestError`` before anything is sent; a past month without a WASDE
    gives the empty list and a note, a later one ``NotFoundError``.

    Args:
        year: The report's year, e.g. ``2026``.
        month: The report's month, 1 to 12, e.g. ``10``. A month before July 2010 raises
            ``InvalidRequestError``, and a file of a form that the reader does not know
            raises ``ValidationError`` after its download, naming the file.
        commodity: Keep the records whose ``commodity_label`` is this, e.g. ``"CORN"``
            (page 12, U.S.), ``"Corn"`` (world pages), ``"Total Grains"``;
            ``list_commodities`` lists them.
        region: Keep the records whose ``region_label`` is this, e.g. ``"Argentina"``,
            ``"World"``, ``"U.S."``; ``list_regions`` lists them.
        table: Keep the records whose ``table_label`` is this, e.g. ``"World Wheat Supply
            and Use"``; ``list_tables`` lists them.
        attribute: Keep the records whose ``attribute_label`` is this, the row label as
            read, e.g. ``"Ending Stocks"``, which the world pages print with a line break;
            ``list_attributes`` lists them.
        release_id: The ESMIS id of the month's release to read, e.g. ``95546``, one of
            November 2019's three, as ``list_releases`` gives it; the list is then not
            walked. ``None`` (the default) reads the month's latest release with an XML
            file. An id of another month or publication raises ``InvalidRequestError``
            naming both dates.
        name: The XML file to read, by its name as ``list_releases`` gives it, e.g.
            ``"ORIGwasde-08-12-2013.xml"``, August 2013's original. ``None`` (the default)
            reads the release's first XML file whose name marks no original or revision
            (``ORIG…``, ``R1…``), else its first, and ``meta.notes`` names the others. A name
            the release lacks, or of another format, raises ``InvalidRequestError`` naming
            its files.
    """
    request: dict[str, object] = {
        "year": year,
        "month": month,
        "commodity": commodity,
        "region": region,
        "table": table,
        "attribute": attribute,
        "release_id": release_id,
        "name": name,
    }
    result = await _read(
        year,
        month,
        request,
        release_id,
        name,
        needs_titles=lambda records: _on_layout(
            [r for r in records if _kept(r, table, region, attribute)]
        ),
        needs_units=lambda records: unit_pages(
            r for r in records if _kept(r, table, region, attribute)
        ),
    )
    kept = [
        record
        for record in result.data
        if _kept(record, table, region, attribute)
        and (commodity is None or record.commodity_label == commodity)
    ]
    return Result(data=kept, meta=result.meta)


async def list_tables_async(
    year: int,
    month: int,
    *,
    search: str | None = None,
    release_id: int | None = None,
    name: str | None = None,
) -> Result[list[WasdeTable]]:
    """The tables of a month's WASDE release, their titles as printed and as read.

    One row per distinct title of the month's records in the order of the file, read from
    the release's XML: 34 for October 2026, from ``"World and U.S. Supply and Use for
    Grains  1/"`` to the reliability tables. A row's ``table_label`` is what ``get_data``'s
    ``table`` compares; ``release_id`` and ``name`` choose a release or a file as there.
    Requests: the pages of ESMIS's list from the newest to one past the month, at most 24,
    then the release and the XML: 26 at most, 104 with 4 attempts each. ``release_id`` reads
    no list: 2 at most, 8. A month before July 2010 raises ``InvalidRequestError`` before
    anything is sent, a past month without a WASDE answers the empty list with a note, and a
    month after the latest raises ``NotFoundError``.

    Args:
        year: The report's year, e.g. ``2026``.
        month: The report's month, 1 to 12, e.g. ``10``. A month before July 2010 raises
            ``InvalidRequestError``, and a file of a form that the reader does not know
            raises ``ValidationError`` after its download, naming the file.
        search: Keep the rows where this text occurs, ignoring case, in the title as
            printed or as read, e.g. ``"wheat"``, ``"reliability"``; ``None`` (the
            default) keeps every row.
        release_id: The ESMIS id of the month's release to read, e.g. ``95546``, one of
            November 2019's three, as ``list_releases`` gives it; the list is then not
            walked. ``None`` (the default) reads the month's latest release with an XML
            file. An id of another month or publication raises ``InvalidRequestError``
            naming both dates.
        name: The XML file to read, by its name as ``list_releases`` gives it, e.g.
            ``"ORIGwasde-08-12-2013.xml"``, August 2013's original. ``None`` (the default)
            reads the release's first XML file whose name marks no original or revision
            (``ORIG…``, ``R1…``), else its first, and ``meta.notes`` names the others. A name
            the release lacks, or of another format, raises ``InvalidRequestError`` naming
            its files.
    """
    request = _list_request(year, month, search, release_id, name)
    result = await _read(year, month, request, release_id, name)
    rows: dict[str, WasdeTable] = {}
    for record in result.data:
        rows.setdefault(
            record.table, WasdeTable(table=record.table, table_label=record.table_label)
        )
    kept = [row for row in rows.values() if matches(search, row.table, row.table_label)]
    return Result(data=kept, meta=result.meta)


def _list_request(
    year: int, month: int, search: str | None, release_id: int | None, name: str | None
) -> dict[str, object]:
    """A list task's arguments as given, for ``meta.request``."""
    return {"year": year, "month": month, "search": search, "release_id": release_id, "name": name}


async def list_commodities_async(
    year: int,
    month: int,
    *,
    search: str | None = None,
    release_id: int | None = None,
    name: str | None = None,
) -> Result[list[WasdeCommodity]]:
    """The commodities of a month's WASDE release, as printed and as read, with their tables.

    One row per distinct commodity and source of the month's records in the order of the
    file, read from the release's XML, and for pages 12 to 15 the block titles of its XLS
    (``commodity_source`` ``"xls"``, else ``"layout"``): ``"CORN"`` is page 12's U.S. corn,
    ``"Corn"`` the world corn pages. A row's ``commodity_label`` is what ``get_data``'s
    ``commodity`` compares, and its ``tables`` the tables that print it; ``release_id`` and
    ``name`` choose a release or a file as there. Requests: the pages of ESMIS's list from
    the newest to one past the month, at most 24, the release, the XML and the XLS: 27 at
    most, 108 with 4 attempts each. ``release_id`` reads no list: 3 at most, 12. A month
    before July 2010 raises ``InvalidRequestError`` before anything is sent, a past month
    without a WASDE answers the empty list with a note, and a month after the latest raises
    ``NotFoundError``.

    Args:
        year: The report's year, e.g. ``2026``.
        month: The report's month, 1 to 12, e.g. ``10``. A month before July 2010 raises
            ``InvalidRequestError``, and a file of a form that the reader does not know
            raises ``ValidationError`` after its download, naming the file.
        search: Keep the rows where this text occurs, ignoring case, in the commodity as
            printed or as read or in one of its tables, e.g. ``"rice"``, ``"soybean"``;
            ``None`` (the default) keeps every row.
        release_id: The ESMIS id of the month's release to read, e.g. ``95546``, one of
            November 2019's three, as ``list_releases`` gives it; the list is then not
            walked. ``None`` (the default) reads the month's latest release with an XML
            file. An id of another month or publication raises ``InvalidRequestError``
            naming both dates.
        name: The XML file to read, by its name as ``list_releases`` gives it, e.g.
            ``"ORIGwasde-08-12-2013.xml"``, August 2013's original. ``None`` (the default)
            reads the release's first XML file whose name marks no original or revision
            (``ORIG…``, ``R1…``), else its first, and ``meta.notes`` names the others. A name
            the release lacks, or of another format, raises ``InvalidRequestError`` naming
            its files.
    """
    request = _list_request(year, month, search, release_id, name)
    result = await _read(year, month, request, release_id, name, needs_titles=_on_layout)
    rows: dict[tuple[str, str | None], WasdeCommodity] = {}
    for record in result.data:
        if record.commodity is None or record.commodity_label is None:
            continue
        row = rows.setdefault(
            (record.commodity, record.commodity_source),
            WasdeCommodity(
                commodity=record.commodity,
                commodity_label=record.commodity_label,
                commodity_source=record.commodity_source,
                tables=[],
            ),
        )
        if record.table_label not in row.tables:
            row.tables.append(record.table_label)
    kept = [
        row
        for row in rows.values()
        if matches(search, row.commodity, row.commodity_label, *row.tables)
    ]
    return Result(data=kept, meta=result.meta)


async def list_regions_async(
    year: int,
    month: int,
    *,
    search: str | None = None,
    release_id: int | None = None,
    name: str | None = None,
) -> Result[list[WasdeRegion]]:
    """The regions of a month's WASDE release, as printed and as read, with their tables.

    One row per distinct region text of the month's records in the order of the file,
    read from the release's XML, so a region printed with several indents or marks has a
    row for each: ``"World"``, ``"World  2/"`` and ``"World  3/"`` all read ``"World"``. A
    row's ``region_label`` is what ``get_data``'s ``region`` compares, and its ``tables``
    the tables that print it; ``release_id`` and ``name`` choose a release or a file as
    there. Requests: the pages of ESMIS's list from the newest to one past the month, at
    most 24, then the release and the XML: 26 at most, 104 with 4 attempts each.
    ``release_id`` reads no list: 2 at most, 8. A month before July 2010 raises
    ``InvalidRequestError`` before anything is sent, a past month without a WASDE answers
    the empty list with a note, and a month after the latest ``NotFoundError``.

    Args:
        year: The report's year, e.g. ``2026``.
        month: The report's month, 1 to 12, e.g. ``10``. A month before July 2010 raises
            ``InvalidRequestError``, and a file of a form that the reader does not know
            raises ``ValidationError`` after its download, naming the file.
        search: Keep the rows where this text occurs, ignoring case, in the region as
            printed or as read or in one of its tables, e.g. ``"china"``, ``"european
            union"``; ``None`` (the default) keeps every row.
        release_id: The ESMIS id of the month's release to read, e.g. ``95546``, one of
            November 2019's three, as ``list_releases`` gives it; the list is then not
            walked. ``None`` (the default) reads the month's latest release with an XML
            file. An id of another month or publication raises ``InvalidRequestError``
            naming both dates.
        name: The XML file to read, by its name as ``list_releases`` gives it, e.g.
            ``"ORIGwasde-08-12-2013.xml"``, August 2013's original. ``None`` (the default)
            reads the release's first XML file whose name marks no original or revision
            (``ORIG…``, ``R1…``), else its first, and ``meta.notes`` names the others. A name
            the release lacks, or of another format, raises ``InvalidRequestError`` naming
            its files.
    """
    request = _list_request(year, month, search, release_id, name)
    result = await _read(year, month, request, release_id, name)
    rows: dict[str, WasdeRegion] = {}
    for record in result.data:
        if record.region is None or record.region_label is None:
            continue
        row = rows.setdefault(
            record.region,
            WasdeRegion(region=record.region, region_label=record.region_label, tables=[]),
        )
        if record.table_label not in row.tables:
            row.tables.append(record.table_label)
    kept = [
        row for row in rows.values() if matches(search, row.region, row.region_label, *row.tables)
    ]
    return Result(data=kept, meta=result.meta)


async def list_attributes_async(
    year: int,
    month: int,
    *,
    search: str | None = None,
    release_id: int | None = None,
    name: str | None = None,
) -> Result[list[WasdeAttribute]]:
    r"""The row labels of a month's WASDE release, as printed and as read, with their tables.

    One row per distinct row label text of the month's records in the order of the file,
    read from the release's XML, 110 to 138 a month in the files read whole: page 14's
    ``"  Ending Stocks"`` and the world pages' ``"Ending\r\nStocks"`` both read ``"Ending
    Stocks"``, the ``attribute_label`` that ``get_data``'s ``attribute`` compares. A row's
    ``tables`` are those that print it; ``release_id`` and ``name`` choose a release or a file
    as there. Requests: the pages of ESMIS's list from the newest to one past the month, at
    most 24, then the release and the XML: 26 at most, 104 with 4 attempts each.
    ``release_id`` reads no list: 2 at most, 8. A month before July 2010 raises
    ``InvalidRequestError`` before anything is sent, a past month without a WASDE answers the
    empty list with a note, and a month after the latest ``NotFoundError``.

    Args:
        year: The report's year, e.g. ``2026``.
        month: The report's month, 1 to 12, e.g. ``10``. A month before July 2010 raises
            ``InvalidRequestError``, and a file of a form that the reader does not know
            raises ``ValidationError`` after its download, naming the file.
        search: Keep the rows where this text occurs, ignoring case, in the row label as
            printed or as read or in one of its tables, e.g. ``"ending stocks"``,
            ``"price"``; ``None`` (the default) keeps every row.
        release_id: The ESMIS id of the month's release to read, e.g. ``95546``, one of
            November 2019's three, as ``list_releases`` gives it; the list is then not
            walked. ``None`` (the default) reads the month's latest release with an XML
            file. An id of another month or publication raises ``InvalidRequestError``
            naming both dates.
        name: The XML file to read, by its name as ``list_releases`` gives it, e.g.
            ``"ORIGwasde-08-12-2013.xml"``, August 2013's original. ``None`` (the default)
            reads the release's first XML file whose name marks no original or revision
            (``ORIG…``, ``R1…``), else its first, and ``meta.notes`` names the others. A name
            the release lacks, or of another format, raises ``InvalidRequestError`` naming
            its files.
    """
    request = _list_request(year, month, search, release_id, name)
    result = await _read(year, month, request, release_id, name)
    rows: dict[str, WasdeAttribute] = {}
    for record in result.data:
        if record.attribute is None or record.attribute_label is None:
            continue
        row = rows.setdefault(
            record.attribute,
            WasdeAttribute(
                attribute=record.attribute, attribute_label=record.attribute_label, tables=[]
            ),
        )
        if record.table_label not in row.tables:
            row.tables.append(record.table_label)
    kept = [
        row
        for row in rows.values()
        if matches(search, row.attribute, row.attribute_label, *row.tables)
    ]
    return Result(data=kept, meta=result.meta)


async def list_releases_async(
    *, since: date | None = None, until: date | None = None
) -> Result[list[Release]]:
    """WASDE's releases in ESMIS, newest first, each with its id, release time and files.

    Read through xippios-usda-esmis's ``list_releases`` for ``"wasde"``
    (``esmis_api_release_findByIdentifier``). Requests: one per page of 25 releases, from
    the newest to the first whose newest release is dated before ``since``, at most 24, 96
    with 4 attempts each, which reach back to about 1982. ``since`` and ``until`` keep the
    releases whose printed release date lies between them, both included. Without ``since``
    the call is refused with ``InvalidRequestError`` after its first request, since the
    704 releases of 2026-11-27 fill 29 pages: bound it with ``since``. A file name ending in
    ``v2`` (``wasde0626v2.xml``) marks a month WAOB reposted. ``meta.total`` is ESMIS's
    count before the date filter. A ``since`` after ``until`` raises
    ``InvalidRequestError``, refused by xippios-usda-esmis before anything is sent.

    Args:
        since: The earliest release date to keep, e.g. ``2026-01-01`` (a date); ``None``
            (the default) is refused after the first request, as WASDE's releases fill
            more pages than one call reads.
        until: The latest release date to keep, e.g. ``2026-06-30`` (a date); ``None``
            (the default) keeps every release up to the latest.
    """
    try:
        answer = await esmis.list_releases_async(PUBLICATION, since=since, until=until)
    except InvalidRequestError as error:
        if not str(error).startswith(_WALK_REFUSED):
            raise
        if since is not None:
            raise InvalidRequestError(
                f"{_walk_refused(since.isoformat())}.", source=SOURCE
            ) from None
        raise InvalidRequestError(
            "WASDE's releases fill more pages of ESMIS's list than the "
            f"{esmis.WALK_PAGES} that one call reads: pass since, e.g. 2015-01-01, to read the "
            "releases from then on. The first page was read, 1 request.",
            source=SOURCE,
        ) from None
    meta = ResultMeta(
        source=SOURCE,
        endpoint=answer.meta.endpoint,
        retrieved_at=answer.meta.retrieved_at,
        request={name: value for name, value in (("since", since), ("until", until)) if value},
        total=answer.meta.total,
    )
    return Result(data=[_release(release) for release in answer.data], meta=meta)


def _narrative_files(release: Release) -> list[ReleaseFile]:
    """The files ``get_report_text`` reads in turn, the first XLS and PDF of ``_files``.

    Those the release has: its PDF where its XLS holds no narrative, or where it has none.
    """
    return [*_files(release, "xls")[:1], *_files(release, "pdf")[:1]]


async def _narrative(
    release: Release,
    request: dict[str, object],
    *read: ResultMeta,
    files: Sequence[ReleaseFile] | None = None,
    notes: Sequence[str] = (),
) -> Result[list[str]]:
    """The release's narrative: its XLS's sheet ``WASDE Text``, else its PDF's pages.

    ``files`` in turn, by default ``_narrative_files``: the XLS where the release has one; its
    PDF where it has none, or where its XLS holds no narrative or only its placeholder
    (``PLACEHOLDER``) and it has a PDF (https://github.com/xippios/sdk-usda-wasde/pull/5;
    https://github.com/xippios/sdk-usda-wasde/issues/62; sdk-core ADR-0020 decision 4). The
    placeholder answers where the release has no PDF, or where its PDF cannot be read, its
    download or its reader refusing it, as 0.3.0 answered it, a note saying why: no call that
    0.3.0 answered is refused. So too, by default, where the report's PDF cannot be read and
    ESMIS lists another PDF before it, the file 0.3.0 read (``PASSED_OVER``), that file answers
    with a note, and where it is refused too, its refusal stands, as in 0.3.0. Each file is
    downloaded into a temporary directory, which is removed. ``read`` holds the ``meta`` of the
    answers read before, the release list's or the release's, which date the answer with the
    file's (conventions §4), and ``notes`` the releases not read, beside which the answer names
    the files of the format not read.
    """
    kept = None
    if files is None:
        files = _narrative_files(release)
        kept = next((file for file in release.files if file.format == "pdf"), None)
    chosen, *then = files
    placeholder: Callable[[str, XippiosError | None], Result[list[str]]] | None = None
    with tempfile.TemporaryDirectory(prefix="xippios-usda-wasde-") as directory:
        if chosen.format == "xls":
            dest = Path(directory) / "release.xls"
            downloaded = await esmis.download_release_file_async(
                int(release.id), name=chosen.name, dest=dest
            )
            try:
                rows = _parsed(downloaded, release, lambda: parse_wasde_xls(dest))
            except NotFoundError as error:
                if not then:
                    raise NotFoundError(
                        f"{downloaded.meta.endpoint} of release {release.id} was downloaded "
                        f"and holds no narrative, and the release has no PDF file (its "
                        f"formats: {_formats(release)}): {error}",
                        source=SOURCE,
                    ) from None
            else:
                found = [*notes, *_other_files(release, chosen)]
                if not all(row.text.strip() == PLACEHOLDER for row in rows):
                    meta = _meta(downloaded, release, request, *read, notes=found)
                    return Result(data=[row.text for row in rows], meta=meta)
                placeholder = _placeholder(rows, downloaded, release, request, read, found)
                if not then:
                    why = f"the release has no PDF file (its formats: {_formats(release)})"
                    return placeholder(why, None)
            chosen = then[0]
        pdf = Path(directory) / "release.pdf"
        try:
            downloaded, pages = await _pdf(release, chosen, pdf)
        except XippiosError as error:
            if kept is None or kept.name == chosen.name:
                if placeholder is None:
                    raise
                return placeholder("the PDF could not be read", error)
            try:
                downloaded, pages = await _pdf(release, kept, pdf)
            except XippiosError as refusal:
                if placeholder is None:
                    raise refusal from None
                return placeholder("the PDF could not be read", refusal)
            why = (
                f"{chosen.name} could not be read, so {kept.name}, which ESMIS lists before it, "
                f"answers: {error}"
            )
            found = [*notes, *_other_files(release, kept), why]
            meta = _meta(downloaded, release, request, *read, notes=found)
            return Result(data=[page.text for page in pages], meta=meta)
    meta = _meta(
        downloaded, release, request, *read, notes=[*notes, *_other_files(release, chosen)]
    )
    return Result(data=[page.text for page in pages], meta=meta)


async def _pdf(
    release: Release, file: ReleaseFile, dest: Path
) -> tuple[Result[Downloaded], list[WasdePdfPage]]:
    """The release's PDF ``file`` downloaded to ``dest``, and its narrative pages."""
    downloaded = await esmis.download_release_file_async(int(release.id), name=file.name, dest=dest)
    return downloaded, _parsed(downloaded, release, lambda: parse_wasde_pdf(dest))


def _placeholder(
    rows: Sequence[WasdeXlsText],
    workbook: Result[Downloaded],
    release: Release,
    request: dict[str, object],
    read: Sequence[ResultMeta],
    notes: Sequence[str],
) -> Callable[[str, XippiosError | None], Result[list[str]]]:
    """The answer of a workbook whose sheet holds only its placeholder, as 0.3.0 gave it.

    Called with why the release's PDF did not answer instead, and the error that refused it,
    which the answer's last note names.
    """

    def answer(why: str, error: XippiosError | None) -> Result[list[str]]:
        note = (
            f"{workbook.meta.endpoint}'s sheet {TEXT_SHEET!r} holds only its placeholder, and "
            f"{why}, so the placeholder answers{f': {error}' if error else '.'}"
        )
        meta = _meta(workbook, release, request, *read, notes=[*notes, note])
        return Result(data=[row.text for row in rows], meta=meta)

    return answer


async def get_report_text_async(
    year: int, month: int, *, release_id: int | None = None, name: str | None = None
) -> Result[list[str]]:
    r"""The narrative of a month's WASDE release, WAOB's commodity paragraphs, as text.

    Read from the release's XLS, sheet ``WASDE Text``: one string a row with text, as
    printed, the first the report's number (``"WASDE - 676\r"``). A release without an XLS,
    or whose XLS holds no such sheet or no text in it while it has a PDF, a placeholder
    counting as none, is read from its PDF: one string a page before the one headed
    Interagency Commodity Estimates Committees; no figure comes from a PDF. The release is
    the month's latest with an XLS or a PDF. Requests: the pages of ESMIS's list from the
    newest to one past the month, at most 24, the release, the file, the PDF after such an
    XLS, and a revision PDF where the report's is refused: 28 at most, 112 with 4 attempts
    each. ``release_id`` reads no list: 4 at most, 16. A past month without a WASDE gives
    the empty list and a note; a later one, or one whose releases hold neither file,
    ``NotFoundError``; one before about 1982 ``InvalidRequestError``.

    Args:
        year: The report's year, e.g. ``2026``.
        month: The report's month, 1 to 12, e.g. ``10``. A file that the reader cannot read
            raises ``ValidationError`` after its download, naming the file.
        release_id: The ESMIS id of the month's release to read, e.g. ``95659``, July 2010's,
            as ``list_releases`` gives it; the list is then not walked. ``None`` (the
            default) reads the month's latest release with an XLS or a PDF file. An id of
            another month or publication raises ``InvalidRequestError`` naming both dates.
        name: The XLS or PDF file to read first, by its name as ``list_releases`` gives it,
            e.g. ``"R1wasde-07-11-2013.xls"``, July 2013's first revision; an XLS without a
            narrative gives way to the release's PDF. ``None`` (the default) reads the
            release's first XLS whose name marks no original, revision or special report
            (``ORIG…``, ``R1…``, ``wasde-05-10-2001_wheat-revision.pdf``), else its first,
            then its PDF chosen alike, and ``meta.notes`` names the others. A name the
            release lacks, or of another format, raises ``InvalidRequestError`` naming its
            files.
    """
    bounds = _month(year, month)
    period = f"{year}-{month:02d}"
    request: dict[str, object] = {
        "year": year,
        "month": month,
        "release_id": release_id,
        "name": name,
    }
    releases, listed, sent = await _candidates(year, month, bounds, release_id)
    if not releases:
        return Result(data=[], meta=_none_in(year, month, listed, request))
    if name is None:
        release = _carrying(
            releases,
            ("xls", "pdf"),
            f"no WASDE release of {period} has an XLS or PDF file",
            sent=sent,
        )
        files = None
    else:
        release, chosen = _named(releases, name, ("xls", "pdf"), period, sent)
        files = [chosen] if chosen.format == "pdf" else [chosen, *_files(release, "pdf")[:1]]
    notes = _others(releases, release, period, ("xls", "pdf"))
    return await _narrative(release, request, listed, files=files, notes=notes)


get_data = sync(get_data_async)
get_report_text = sync(get_report_text_async)
list_attributes = sync(list_attributes_async)
list_commodities = sync(list_commodities_async)
list_regions = sync(list_regions_async)
list_releases = sync(list_releases_async)
list_tables = sync(list_tables_async)
