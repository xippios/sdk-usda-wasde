"""Replay tests on recorded fixtures, at least one per task (conventions §10).

``/add-endpoint`` and ``/record-fixture`` add them.

The tasks send through xippios-usda-esmis's tasks, so the fixtures are esmis's answers,
recorded under esmis's wrapper names (sdk-core ADR-0021 decision 4): WASDE's release
pages 0 and 1 (``release_find_by_identifier/wasde_page0.json``, 2026-10-28, and
``wasde_page1.json``, recorded by xippios-usda-esmis on 2026-10-27, whose page 0 lists the
same releases), release 796099 (``release_find_by_id/796099.json``) and the downloads of
its XML and its XLS. A walk from a month's first day reads page 0 and the page after it,
since esmis's walk ends after the first page whose newest release is dated before it, and
esmis's client answers a second read of a page or a release from its cache. Three
fixtures of the XML, whose bodies are samples of whole pages
(``download_release_file/wasde1026_xml.json``, ``files/wasde_xml/sr08_sr35_sr36.xml``;
``wasde1026_xml_sr11_sr24.json``, ``sr11_sr24.xml``; ``wasde1026_xml_sr14.json``,
``sr14.xml``, cut on 2026-11-27), so a task replays as the parser reads that sample, the
pages a task asks for of a month's file left to one test and to the live suite, and two of
the XLS: ``wasde1026_xls.json``, whose body is the six-sheet sample
``files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls``, and
``wasde1026_xls_us_pages.json``, whose body is the sample of the other U.S. pages' sheets,
``files/wasde_xls/page_11_page_16_page_17_page_31_page_32_page_33_page_34.xls``, recorded on
2026-12-03 from the same file. One test serves the
sample of pages 31 and 32, ``files/wasde_xml/sr31_sr32.xml``, at the XML's URL in memory, as
its helper says. The PDF path of
``get_report_text`` replays release 95659 of 2010-07 (``release_find_by_id/95659.json``)
and the download of its PDF, whole (``download_release_file/wasde-07-09-2010_pdf.json``).
Every tool is called end to end through the MCP server.

The months that name a release or a file replay WASDE's release pages 0 to 7 as
xippios-usda-esmis recorded them on 2026-11-27 (``wasde_2026_11_27_page0.json`` to
``page7.json``, byte for byte) and page 8 of 2026-12-03 (``wasde_page8.json``), release 95621
of 2013-08 (``release_find_by_id/95621.json``, xippios-usda-esmis's recording, byte for byte),
its XML without a prefix (``download_release_file/wasde-08-12-2013_xml.json``, a sample of page
37) and the three releases of 2019-11 (``release_find_by_id/95544.json`` to ``95546.json``).
"""

import dataclasses
import importlib.util
import inspect
import json
import re
import tempfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from pydantic import TypeAdapter
from pydantic_core import to_jsonable_python
from xippios.core import (
    InvalidRequestError,
    NotFoundError,
    ResultCap,
    RetryPolicy,
    ValidationError,
)
from xippios.core.mcp import ToolSet, build_server, cap_result
from xippios.core.pagination import fetch_pages
from xippios.core.testing import (
    ReplayFixture,
    assert_projection,
    assert_time_between,
    load_fixture,
    mcp_call,
    mcp_call_text,
    sent_urls,
)
from xippios.usda.esmis import tasks as esmis
from xippios.usda.esmis.models import Release as EsmisRelease
from xippios.usda.esmis.models import ReleaseFile, ReleaseResults

from xippios.usda import wasde
from xippios.usda.wasde import _client, tasks
from xippios.usda.wasde import mcp as wasde_mcp
from xippios.usda.wasde._client import SOURCE
from xippios.usda.wasde.mcp import server
from xippios.usda.wasde.models import (
    Release,
    WasdeAttribute,
    WasdeCommodity,
    WasdeRegion,
    WasdeTable,
)
from xippios.usda.wasde.parse import (
    parse_wasde_pdf,
    parse_wasde_xls,
    parse_wasde_xml,
    read_block_titles,
    read_units,
    wasde_xml,
)
from xippios.usda.wasde.parse.wasde_xls import PLACEHOLDER
from xippios.usda.wasde.parse.wasde_xml import label

FIXTURES = Path(__file__).parent / "fixtures"
FILES = FIXTURES / "files"
SAMPLE = FILES / "wasde_xml" / "sr08_sr35_sr36.xml"
SR11_SR24 = FILES / "wasde_xml" / "sr11_sr24.xml"
SR14 = FILES / "wasde_xml" / "sr14.xml"
SR31_SR32 = FILES / "wasde_xml" / "sr31_sr32.xml"
XLS_SAMPLE = FILES / "wasde_xls" / "wasde_text_page_8_page_12_page_13_page_14_page_15.xls"
US_SAMPLE = FILES / "wasde_xls" / "page_11_page_16_page_17_page_31_page_32_page_33_page_34.xls"
PDF_SAMPLE = FILES / "wasde_pdf" / "wasde-07-09-2010.pdf"
ESMIS = "https://esmis.nal.usda.gov"
PAGE_0 = f"{ESMIS}/api/v1/release/findByIdentifier/wasde?page=0"
PAGE_1 = f"{ESMIS}/api/v1/release/findByIdentifier/wasde?page=1"
RELEASE = f"{ESMIS}/api/v1/release/findById/796099"
RELEASE_2010 = f"{ESMIS}/api/v1/release/findById/95659"
XML = f"{ESMIS}/sites/default/release-files/796099/wasde1026.xml"
XLS = f"{ESMIS}/sites/default/release-files/796099/wasde1026.xls"
FILES_2010 = f"{ESMIS}/sites/default/release-files/3t945q76s/3n203z415"
PDF_2010 = f"{FILES_2010}/8c97kq758/wasde-07-09-2010.pdf"
XLS_2010 = f"{FILES_2010}/jh343s72z/wasde-07-09-2010.xls"
XLS_SAMPLE_2010 = FILES / "wasde_xls" / "2010_07_wasde_text.xls"
SAMPLE_2013 = FILES / "wasde_xml" / "2013_08_sr37.xml"
RELEASE_2013 = f"{ESMIS}/api/v1/release/findById/95621"
FILES_2013 = f"{ESMIS}/sites/default/release-files/3t945q76s/bk128b299"
XML_2013 = f"{FILES_2013}/wm117p338/wasde-08-12-2013.xml"
ORIGINAL_2013 = f"{FILES_2013}/tx31qj070/ORIGwasde-08-12-2013.xml"
NOVEMBER_2019 = ["95545", "95546", "95544"]
"""The three releases of 2019-11-08, all at noon, in the order of ESMIS's page 3."""
RELEASES = "esmis_api_release_findByIdentifier"
OCTOBER_PRINTED = datetime(2026, 10, 9, 12, 0)
"""The October 2026 release's ``release_datetime`` as printed, its ``+0000`` dropped."""
JULY_2010_PRINTED = datetime(2010, 7, 9, 12, 0)
"""The July 2010 release's ``release_datetime`` as printed, its ``+0000`` dropped."""
RICE = "U.S. Rice Supply and Use"


def page_0() -> list[EsmisRelease]:
    """ESMIS's releases on the recorded page 0, parsed as esmis parses them.

    Each release parsed here is an input of the test, not an answer from ESMIS.
    """
    fixture = load_fixture(FIXTURES / "release_find_by_identifier" / "wasde_page0.json")
    body = json.loads(fixture.response.content)
    return TypeAdapter(ReleaseResults).validate_python(body).results


def replay_pages(replay_fixture: ReplayFixture) -> list[respx.Route]:
    """WASDE's release pages 0 and 1, each at its recorded URL."""
    return [
        replay_fixture("release_find_by_identifier", f"wasde_page{page}", match_params=["page"])
        for page in (0, 1)
    ]


@pytest.fixture(autouse=True)
def read_as_cut(monkeypatch: pytest.MonkeyPatch) -> None:
    """The XML fixtures' bodies are samples, cuts of whole pages, which a task reads as cut.

    A task asks a month's file for pages 8 to 37, which no sample holds:
    ``test_a_month_s_file_without_all_its_pages_is_refused_naming_it`` asks for them.
    """
    monkeypatch.setattr(tasks, "PAGES", None)


def replay_october(replay_fixture: ReplayFixture, *downloads: str) -> list[respx.Route]:
    """Pages 0 and 1, release 796099 and the downloads named, each at its recorded URL."""
    return [
        *replay_pages(replay_fixture),
        replay_fixture("release_find_by_id", "796099"),
        *(replay_fixture("download_release_file", download) for download in downloads),
    ]


def test_the_package_answers_seven_tasks_and_no_bulk_one() -> None:
    assert tasks.__all__ == [
        "get_data",
        "get_report_text",
        "list_attributes",
        "list_commodities",
        "list_regions",
        "list_releases",
        "list_tables",
    ]
    assert not tasks.BULK_TASKS
    assert set(tasks.MCP_CAPS) == {"get_data"}, "get_data's cap alone; the rest keep core's"
    assert wasde.__all__ == ["__version__", *tasks.__all__], "conventions §2"
    assert all(getattr(wasde, name) is getattr(tasks, name) for name in tasks.__all__)


def test_the_tasks_take_year_and_month_first_and_the_rest_by_keyword() -> None:
    """https://github.com/xippios/sdk-usda-esr/issues/60, part 1."""

    def arguments(name: str) -> str:
        signature = inspect.signature(getattr(tasks, name))
        return str(signature.replace(return_annotation=inspect.Signature.empty))

    chosen = "release_id: int | None = None, name: str | None = None"
    lists = f"(year: int, month: int, *, search: str | None = None, {chosen})"
    assert {name: arguments(name) for name in tasks.__all__} == {
        "get_data": "(year: int, month: int, *, commodity: str | None = None, "
        "region: str | None = None, table: str | None = None, attribute: str | None = None, "
        f"{chosen})",
        "get_report_text": f"(year: int, month: int, *, {chosen})",
        "list_attributes": lists,
        "list_commodities": lists,
        "list_regions": lists,
        "list_releases": "(*, since: datetime.date | None = None, "
        "until: datetime.date | None = None)",
        "list_tables": lists,
    }


@pytest.mark.parametrize("name", tasks.__all__)
def test_a_tool_s_description_stays_under_1000_characters(name: str) -> None:
    """The docstring before ``Args:`` (https://github.com/xippios/sdk-core/issues/485)."""
    description = (inspect.getdoc(getattr(tasks, name)) or "").split("Args:")[0].strip()
    assert len(description) < 1000
    assert "Requests" in description, "each states the most requests one call spends"


def test_the_descriptions_say_where_the_package_filters_and_reads_the_pdf() -> None:
    """``get_data``'s filters act after the fetch (sdk-core ADR-0061, decision 2), and
    ``get_report_text`` reads the PDF where the XLS has no sheet ``WASDE Text`` or no text in
    it, as the README's scope and the module docstring say."""

    def described(task: Callable[..., Any]) -> str:
        return " ".join((inspect.getdoc(task) or "").split("Args:")[0].split())

    assert "After the fetch, the filters keep the records" in described(tasks.get_data)
    assert "holds no such sheet or no text in it while it has a PDF" in described(
        tasks.get_report_text
    )


MOST_BESIDE_THE_WALK = {
    "get_data": 3,
    "list_tables": 2,
    "list_commodities": 3,
    "list_regions": 2,
    "list_attributes": 2,
    "get_report_text": 4,
}
"""The requests a month's task sends beside its walk: the release and each file it can read,
all that it sends where ``release_id`` names the release. ``get_report_text`` reads the XLS,
the PDF and, where the report's PDF is refused, the revision PDF listed before it."""

ATTEMPTS = RetryPolicy().max_attempts
"""The attempts of each request, core's default ``RetryPolicy``, which xippios-usda-esmis's
client keeps: 4."""


def described(name: str) -> str:
    """A task's description, the docstring before ``Args:``, its lines joined by a space."""
    return " ".join((inspect.getdoc(getattr(tasks, name)) or "").split("Args:")[0].split())


@pytest.mark.parametrize("name", sorted(MOST_BESIDE_THE_WALK))
def test_a_month_s_description_states_the_walk_s_bound(name: str) -> None:
    """The most a call sends rests on the walk's bound of pages, never on a count of pages
    that grows by one with every 25 releases, and the most it spends counts the retries
    (conventions §8; sdk-core ADR-0061, decision 8)."""
    description = described(name)
    beside = MOST_BESIDE_THE_WALK[name]
    most = esmis.WALK_PAGES + beside
    assert f"at most {esmis.WALK_PAGES}," in description
    assert f": {most} at most, {most * ATTEMPTS} with {ATTEMPTS} attempts each." in description
    assert f"``release_id`` reads no list: {beside} at most, {beside * ATTEMPTS}." in description
    assert "July 2010)" not in description, "no count of pages that a release moves"
    assert "each tried up to" not in description, "the retries are counted, not named"


def test_list_releases_s_description_counts_the_retries() -> None:
    """One request a page, at most 24, each of 4 attempts (conventions §8)."""
    most = esmis.WALK_PAGES
    assert f"at most {most}, {most * ATTEMPTS} with {ATTEMPTS} attempts each," in described(
        "list_releases"
    )


def observed_titles_of_october_2026() -> list[str]:
    """The printed titles of ``OBSERVED.md``'s table of October 2026's pages, page by page."""
    text = OBSERVED.read_text(encoding="utf-8")
    note = text.split("### Pages, titles and the path to each value\n", 1)[1].split("\n### ")[0]
    rows = re.findall(r"^\| `sr\d+`, \d+ \| ([^|]+) \| ", note, re.MULTILINE)
    return [title for row in rows for title in row.split("<br>")]


def test_list_tables_counts_october_2026_s_printed_titles() -> None:
    """One row per distinct printed title: ``OBSERVED.md`` prints 35 titles on October
    2026's pages, of which page 27 repeats page 26's, so 34 rows."""
    titles = observed_titles_of_october_2026()
    assert (len(titles), len(set(titles))) == (35, 34)
    assert f"{len(set(titles))} for October 2026" in described("list_tables")


def test_list_releases_projects_esmis_releases(replay_fixture: ReplayFixture) -> None:
    """Page 0 holds the releases of 2026, and page 1, whose newest is of 2024, ends the walk."""
    route, after_it = replay_pages(replay_fixture)
    since = date(2026, 1, 1)
    before = datetime.now(UTC)
    result = tasks.list_releases(since=since)
    after = datetime.now(UTC)
    assert [release.release_datetime.month for release in result.data] == list(range(10, 0, -1))
    assert [release.id for release in result.data][:2] == ["796099", "796054"]
    october = result.data[0]
    assert october.release_datetime == datetime(2026, 10, 9, 12, 0, tzinfo=UTC)
    assert october.files == [
        ReleaseFile(
            url=f"{ESMIS}/sites/default/release-files/796099/wasde1026.{kind}",
            name=f"wasde1026.{kind}",
            format=kind,
        )
        for kind in ("pdf", "txt", "xls", "xml")
    ]
    assert list(Release.model_fields) == ["id", "release_datetime", "files"]
    assert result.meta.source == SOURCE
    assert result.meta.endpoint == RELEASES
    assert result.meta.total == 703, "ESMIS's count before the date filter"
    assert result.meta.request == {"since": since}, "until left None is omitted"
    assert (result.meta.vintage, result.meta.published_at) == (None, None)
    assert_time_between(result.meta.retrieved_at, before, after)
    assert (sent_urls(route), sent_urls(after_it)) == ([PAGE_0], [PAGE_1])


def test_a_release_is_a_projection_of_esmis_release() -> None:
    """Every release of page 0: id and time copied, files as esmis reads them."""
    for upstream in page_0():
        release = tasks._release(upstream)
        assert_projection(release, upstream, files=upstream.release_files())
        assert [file.url for file in release.files] == upstream.files


def test_release_keeps_the_time_as_printed() -> None:
    """``release_datetime`` stays aware at ``+00:00``, as ESMIS prints it; never converted."""
    release = tasks._release(page_0()[0])
    assert release.release_datetime.utcoffset() is not None
    assert release.model_dump(mode="json")["release_datetime"] == "2026-10-09T12:00:00Z"


def test_get_data_reads_the_month_s_xml(
    replay_fixture: ReplayFixture, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pages 8, 35 and 36: no record of pages 12 to 15, so no XLS is read."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    listed, after_it, release, download = replay_october(replay_fixture, "wasde1026_xml")
    xls = replay_fixture("download_release_file", "wasde1026_xls")
    before = datetime.now(UTC)
    result = tasks.get_data(2026, 10)
    after = datetime.now(UTC)
    assert result.data == parse_wasde_xml(SAMPLE), "the records of the replayed body"
    assert result.meta.source == SOURCE
    assert result.meta.endpoint == "wasde1026.xml", "the file's name as catalogued"
    assert result.meta.vintage == "796099", "the ESMIS release id (sdk-core ADR-0060, decision 8)"
    assert (result.meta.published_at, result.meta.published_at_naive) == (OCTOBER_PRINTED, True)
    assert result.meta.request == {"year": 2026, "month": 10, "release_id": 796099, "url": XML}
    assert result.meta.total is None
    assert_time_between(result.meta.retrieved_at, before, after)
    assert (sent_urls(listed), sent_urls(after_it), sent_urls(release), sent_urls(download)) == (
        [PAGE_0],
        [PAGE_1],
        [RELEASE],
        [XML],
    )
    assert sent_urls(xls) == []
    assert list(tmp_path.iterdir()) == [], "the temporary directory is removed"


def test_a_task_dates_its_answer_by_the_oldest_of_its_reads(replay_fixture: ReplayFixture) -> None:
    """``retrieved_at`` is the release list's time, read before the file (conventions §4).

    The second walk is answered by esmis's cache, which dates it as the first was stored.
    """
    listed, after_it, *_ = replay_october(replay_fixture, "wasde1026_xml")
    result = tasks.get_data(2026, 10)
    walk = esmis.list_releases("wasde", since=date(2026, 10, 1), until=date(2026, 10, 31))
    assert result.meta.retrieved_at == walk.meta.retrieved_at
    assert (sent_urls(listed), sent_urls(after_it)) == ([PAGE_0], [PAGE_1]), "read once"


def test_get_data_names_pages_12_to_15_from_the_xls(replay_fixture: ReplayFixture) -> None:
    """Page 14's record says ``xls`` where the replay serves the XLS sample, and takes the
    unit that the sample prints over its value."""
    *_, release, download, xls = replay_october(
        replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls"
    )
    result = tasks.get_data(2026, 10)
    titles = read_block_titles(XLS_SAMPLE)
    units = read_units(XLS_SAMPLE, parse_wasde_xml(SR14))
    assert result.data == parse_wasde_xml(SR14, block_titles=titles, units=units)
    assert "xls" in {record.unit_source for record in result.data}
    assert result.meta.notes == []
    assert list(dict.fromkeys((r.commodity, r.commodity_source) for r in result.data)) == [
        ("TOTAL RICE", "xls"),
        ("LONG-GRAIN RICE", "xls"),
        ("MEDIUM & SHORT-GRAIN RICE", "xls"),
    ]
    assert result.meta.endpoint == "wasde1026.xml"
    assert result.meta.request["xls_url"] == XLS
    assert sent_urls(release) == [RELEASE], "esmis's cache answers the XLS's lookup"
    assert (sent_urls(download), sent_urls(xls)) == ([XML], [XLS])


def without_xls(respx_mock: respx.MockRouter) -> respx.Route:
    """NOT RECORDED: release 796099's recorded answer with its XLS file left out
    (conventions §10, kind 4), as a release whose workbook ESMIS does not list."""
    fixture = load_fixture(FIXTURES / "release_find_by_id" / "796099.json")
    body = json.loads(fixture.response.content)
    body["results"][0]["files"] = [
        url for url in body["results"][0]["files"] if not url.endswith(".xls")
    ]
    return respx_mock.get(RELEASE).mock(return_value=httpx.Response(200, json=body))


def test_get_data_names_pages_12_to_15_from_the_layout_without_an_xls(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """Page 14's record says ``layout`` where the replay serves no XLS.

    Page 0 lists the release's XLS, the release's own entry, at the download, no more.
    """
    replay_pages(replay_fixture)
    release = without_xls(respx_mock)
    download = replay_fixture("download_release_file", "wasde1026_xml_sr14")
    result = tasks.get_data(2026, 10)
    assert {record.commodity_source for record in result.data} == {"layout"}
    assert {record.unit for record in result.data} == {None}
    assert "xls_url" not in result.meta.request
    assert result.meta.notes == [
        "The units of page 14 are left empty: their XML states none, and the release's XLS "
        "could not be read."
    ], "the walk's page lists the XLS that the release's entry lacks: its download is refused"
    assert sent_urls(release) == [RELEASE], "the XML's; esmis's cache answers the XLS's"
    assert sent_urls(download) == [XML]


@pytest.mark.parametrize("titles", [{14: ["ONE", "TWO"]}, {}], ids=["another-count", "none"])
def test_an_xls_whose_titles_and_units_are_not_read_names_no_xls_url(
    replay_fixture: ReplayFixture, monkeypatch: pytest.MonkeyPatch, titles: dict[int, list[str]]
) -> None:
    """Every record says ``layout`` and has no unit, and the answer names no ``xls_url``: no
    record read it.

    Each answer of ``read_block_titles`` and ``read_units`` here is an input of the test, not
    an answer from ESMIS.
    """
    monkeypatch.setattr(tasks, "read_block_titles", lambda path: titles)
    monkeypatch.setattr(tasks, "read_units", lambda path, records: {})
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls")
    result = tasks.get_data(2026, 10)
    assert {record.commodity_source for record in result.data} == {"layout"}
    assert {record.unit_source for record in result.data} == {None}
    assert "xls_url" not in result.meta.request
    assert sent_urls(xls) == [XLS], "the XLS was downloaded and could not be read"


def test_an_xls_read_for_its_units_alone_names_xls_url(
    replay_fixture: ReplayFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where the titles give no page as many as its tables, the units still read the XLS.

    The answer of ``read_block_titles`` here is an input of the test, not an answer from ESMIS.
    """
    monkeypatch.setattr(tasks, "read_block_titles", lambda path: {})
    replay_october(replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls")
    result = tasks.get_data(2026, 10)
    assert {record.commodity_source for record in result.data} == {"layout"}
    assert "xls" in {record.unit_source for record in result.data}
    assert result.meta.request["xls_url"] == XLS


UNITS_LEFT = "The units of page 14 are left empty: their XML states none, and "
"""The opening of the note of page 14's units, where the XLS gives none."""


def test_a_release_without_an_xls_leaves_the_units_empty_and_says_so(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """``release_id`` reads the release's own entry, which here lists no XLS."""
    without_xls(respx_mock)
    replay_fixture("download_release_file", "wasde1026_xml_sr14")
    result = tasks.get_data(2026, 10, release_id=796099)
    assert {record.unit for record in result.data} == {None}
    assert result.meta.notes == [f"{UNITS_LEFT}the release lists no XLS, whose sheets print them."]


def unreadable(path: object, records: object) -> dict[int, list[str | None]]:
    """A workbook that xlrd cannot read, as ``read_units`` refuses it: an input of the test."""
    raise ValidationError("wasde.xls: not a workbook xlrd reads: XLRDError: test", raw="test")


@pytest.mark.parametrize(
    ("read", "why"),
    [
        (lambda path, records: {}, "wasde1026.xls does not print their values as their XML does."),
        (unreadable, "the release's XLS could not be read."),
    ],
    ids=["not-printed", "unreadable"],
)
def test_an_xls_that_gives_no_unit_leaves_them_empty_and_says_why(
    replay_fixture: ReplayFixture,
    monkeypatch: pytest.MonkeyPatch,
    read: Callable[..., dict[int, list[str | None]]],
    why: str,
) -> None:
    """Each ``read_units`` here is an input of the test, not an answer from ESMIS."""
    monkeypatch.setattr(tasks, "read_units", read)
    replay_october(replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls")
    result = tasks.get_data(2026, 10)
    assert {record.unit for record in result.data} == {None}
    assert result.meta.notes == [f"{UNITS_LEFT}{why}"]


def test_get_data_reads_the_xls_for_the_units_of_a_us_page_alone(
    replay_fixture: ReplayFixture,
) -> None:
    """Page 11 names no commodity from the XLS, and its records ask the XLS for their units,
    which the sample of the U.S. pages' sheets gives."""
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr11_sr24", "wasde1026_xls_us_pages")
    result = tasks.get_data(2026, 10, table="U.S. Wheat Supply and Use")
    units = read_units(US_SAMPLE, parse_wasde_xml(SR11_SR24))
    kept = parse_wasde_xml(SR11_SR24, units=units)
    assert result.data == [r for r in kept if r.table_label == "U.S. Wheat Supply and Use"]
    assert {record.commodity_source for record in result.data} == {"title"}
    assert {record.unit for record in result.data} >= {"Million Acres", "Million Bushels", None}
    assert result.meta.request["xls_url"] == XLS
    assert result.meta.notes == []
    assert sent_urls(xls) == [XLS]


def test_a_sheet_the_xls_lacks_leaves_its_page_s_units_empty_and_says_so(
    replay_fixture: ReplayFixture,
) -> None:
    """The six-sheet sample holds no sheet ``Page 11``."""
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr11_sr24", "wasde1026_xls")
    result = tasks.get_data(2026, 10, table="U.S. Wheat Supply and Use")
    assert {record.unit for record in result.data} == {None}
    assert "xls_url" not in result.meta.request
    assert result.meta.notes == [
        "The units of page 11 are left empty: their XML states none, and wasde1026.xls does "
        "not print their values as their XML does."
    ]
    assert sent_urls(xls) == [XLS]


def test_get_data_reads_no_xls_where_its_filters_keep_no_us_page(
    replay_fixture: ReplayFixture,
) -> None:
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr11_sr24", "wasde1026_xls")
    result = tasks.get_data(2026, 10, region="World")
    assert result.data
    assert result.meta.notes == []
    assert sent_urls(xls) == []


@pytest.mark.parametrize(
    ("filters", "count", "xls_read"),
    [
        ({"table": RICE}, 148, True),
        ({"commodity": "LONG-GRAIN RICE"}, 40, True),
        ({"region": "U.S."}, 148, True),
        ({"table": "World Wheat Supply and Use"}, 0, False),
        ({"commodity": "Long-Grain Rice"}, 0, True),
        ({"attribute": "Ending Stocks"}, 12, True),
        ({"attribute": "  Ending Stocks"}, 0, False),
        ({"attribute": "Ending Stocks", "commodity": "TOTAL RICE"}, 4, True),
    ],
)
def test_get_data_s_filters_compare_the_labels(
    replay_fixture: ReplayFixture, filters: dict[str, Any], count: int, xls_read: bool
) -> None:
    """Equality with the record's ``_label``, after the fetch; a filter nothing matches is [].

    ``attribute`` compares ``attribute_label``, so page 14's printed ``"  Ending Stocks"``
    matches nothing, and, as ``table`` and ``region`` do, it spares the XLS where it keeps no
    record of pages 12 to 15 (https://github.com/xippios/sdk-usda-wasde/issues/32)."""
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls")
    result = tasks.get_data(2026, 10, **filters)
    assert len(result.data) == count
    assert result.meta.request == {
        "year": 2026,
        "month": 10,
        **filters,
        "release_id": 796099,
        "url": XML,
        **({"xls_url": XLS} if xls_read else {}),
    }
    assert sent_urls(xls) == ([XLS] if xls_read else [])


LARGEST_TABLE = "Reliability of October Projections"
"""The largest table of the samples by the bytes of its records, page 35 of October 2026."""


def sample_tables() -> dict[str, list[Any]]:
    """The records of October 2026's nine XML samples by ``table_label``, the XLS sample's block
    titles and the two XLS samples' units read, as ``get_data`` reads a month and its ``table``
    keeps one table."""
    titles = read_block_titles(XLS_SAMPLE)
    tables: dict[str, list[Any]] = {}
    for sample in sorted((FILES / "wasde_xml").glob("sr*.xml")):
        plain = parse_wasde_xml(sample)
        units = read_units(XLS_SAMPLE, plain) | read_units(US_SAMPLE, plain)
        for record in parse_wasde_xml(sample, block_titles=titles, units=units):
            tables.setdefault(record.table_label, []).append(record)
    return tables


def compact_bytes(records: list[Any]) -> int:
    """The bytes of the records' compact JSON text in UTF-8, as core's cap counts them."""
    text = json.dumps(to_jsonable_python(records), ensure_ascii=False, separators=(",", ":"))
    return len(text.encode("utf-8"))


WORLD_COTTON = "World Cotton Supply and Use"
"""The longest and the largest table of a whole month: page 27 repeats page 26's title, and
``table`` keeps both pages (``docs/upstream/OBSERVED.md``, "Pages, titles and the path to
each value"). No sample holds those pages."""

WHOLE_MONTHS = {
    "2020-10": (588, 537_067),
    "2022-09": (588, 537_886),
    "2024-12": (588, 535_972),
    "2025-05": (588, 532_334),
}
"""``World Cotton Supply and Use`` in four of the files that ``docs/upstream/OBSERVED.md``
records as read whole ("Older and revised files"), 2022-09's the largest of them all, by its
records and their bytes as ``compact_bytes`` counts them, measured offline on those files with
the XLS sample's block titles, as ``sample_tables`` reads the samples: the largest table of
each month, of 34, and until December 2018 of 560 records. Each record's ``unit_source``,
``null`` on these world pages, adds 19 bytes, 11,172 to the table: 2022-09's was measured
again with it, and the other three are their measure before it with those bytes added. The
files are not committed, so the measure stands here as it was read."""

REGION_ROWS = 28
"""The records of one region in ``World Cotton Supply and Use``: 21 regions of 28 each in the
file of 2024-12, as measured with ``WHOLE_MONTHS``."""

ENVELOPE = 2_048
"""Room for an answer's ``meta`` beside its records over MCP, about 500 bytes in the replays."""

OBSERVED = Path(__file__).parents[1] / "docs" / "upstream" / "OBSERVED.md"
PAGE_ROW = re.compile(r"^\| `sr\d+`, \d+ \| (?P<titles>[^|]+) \| [^|]+ \| (?P<values>\d+) \|$")
"""A row of ``OBSERVED.md``'s table of October 2026's pages whose values are counted, which
the reliability pages, counted by their rows, are not."""


def observed_values_by_title() -> dict[str, int]:
    """The values of October 2026 under each title that heads a page alone, as read, summed
    over its pages, as ``docs/upstream/OBSERVED.md`` counts them page by page."""
    totals: dict[str, int] = {}
    for line in OBSERVED.read_text(encoding="utf-8").splitlines():
        row = PAGE_ROW.match(line)
        if row is None or "<br>" in row["titles"]:
            continue
        title = label(row["titles"]) or ""
        totals[title] = totals.get(title, 0) + int(row["values"])
    return totals


def test_get_data_has_an_unpaged_cap_that_names_its_filters() -> None:
    """A cap of its own, unpaged, since a continuation would run the task again and download
    the month's file again (conventions §8; sdk-core ADR-0061, decision 9), and a note that
    names the filters and the tools that list their values (sdk-core ADR-0038, decisions 2
    and 3)."""
    cap = tasks.MCP_CAPS["get_data"]
    assert (cap.max_rows, cap.max_bytes) == (640, 655_360)
    assert (cap.paged, cap.keep) == (False, "first")
    assert cap.note is not None
    for named in (
        "table",
        "commodity",
        "region",
        "attribute",
        "_label",
        "usda_wasde_list_tables",
        "usda_wasde_list_commodities",
        "usda_wasde_list_regions",
        "usda_wasde_list_attributes",
    ):
        assert named in cap.note, named


def test_get_data_s_cap_holds_the_longest_title_of_october_2026() -> None:
    """The rows: ``World Cotton Supply and Use`` heads pages 26 and 27, 294 values each, the
    most values under one title of October 2026, and the cap holds them with room for one
    more region, where 400 rows cut them."""
    totals = observed_values_by_title()
    longest = max(totals, key=totals.__getitem__)
    assert (longest, totals[longest]) == (WORLD_COTTON, 588), "as OBSERVED.md counts them"
    assert totals[longest] + REGION_ROWS <= tasks.MCP_CAPS["get_data"].max_rows


@pytest.mark.parametrize("month", sorted(WHOLE_MONTHS))
def test_get_data_s_cap_holds_the_largest_table_of_a_whole_month(month: str) -> None:
    """The bytes: the measure the cap is held against, ``World Cotton Supply and Use`` in the
    months read whole, at most 537,886 bytes, which 655,360 bytes hold with its ``meta`` and
    more than a fifth to spare (sdk-core ADR-0038, decision 4)."""
    cap = tasks.MCP_CAPS["get_data"]
    records, size = WHOLE_MONTHS[month]
    assert records <= cap.max_rows
    assert size + ENVELOPE <= cap.max_bytes
    assert max(size for _, size in WHOLE_MONTHS.values()) * 6 // 5 <= cap.max_bytes


def test_get_data_s_cap_holds_every_table_of_the_samples_whole() -> None:
    """The samples' measure, beside the whole months': every table of the nine samples of
    October 2026, pages 8, 9, 11 to 17, 24, 31, 32 and 34 to 37, by its records and their
    bytes. The largest by bytes is page 35's, 252 records of 338,191 bytes, as in the whole
    months, and the longest ``U.S. Meats Supply and Use``, 280 records; each comes whole."""
    cap = tasks.MCP_CAPS["get_data"]
    tables = sample_tables()
    sizes = {table: (len(records), compact_bytes(records)) for table, records in tables.items()}
    largest = max(sizes, key=lambda table: sizes[table][1])
    longest = max(sizes, key=lambda table: sizes[table][0])
    assert (len(tables), sum(count for count, _ in sizes.values())) == (20, 2649)
    assert (largest, sizes[largest]) == (LARGEST_TABLE, (252, 338_191)), "as the docstring says"
    assert (longest, sizes[longest][0]) == ("U.S. Meats Supply and Use", 280)
    for table, records in tables.items():
        assert "note" not in json.loads(cap_result(records, cap)), f"{table} comes whole"


LONGEST_ROW_LABELS = (138, 21_936)
"""``list_attributes``' longest answer of the files that ``docs/upstream/OBSERVED.md`` records as
read whole ("Older and revised files"), April 2015's, by its rows and their bytes as
``compact_bytes`` counts them, measured offline on those files as the task builds its rows; the
files are not committed, so the measure stands here as it was read."""


def test_list_attributes_keeps_core_s_default_cap() -> None:
    """Its longest month, 138 rows of 21,936 bytes, comes whole under core's default of 200 rows
    or 64 KB, so the tool needs no cap of its own (conventions §8)."""
    assert "list_attributes" not in tasks.MCP_CAPS
    default = ResultCap()
    rows, size = LONGEST_ROW_LABELS
    assert rows <= default.max_rows
    assert size + ENVELOPE <= default.max_bytes


def observed_row_labels() -> tuple[int, int]:
    """The fewest and the most row labels as printed that a month's file holds, as the note
    "Row labels" of ``docs/upstream/OBSERVED.md`` counts them."""
    note = OBSERVED.read_text(encoding="utf-8").split("### Row labels\n", 1)[1].split("\n### ")[0]
    found = re.search(r"in (\d+) to (\d+) texts as printed", " ".join(note.split()))
    assert found is not None
    return int(found[1]), int(found[2])


def test_list_attributes_states_the_rows_that_observed_md_counts() -> None:
    """The range of rows that its description states is the one the files read whole hold, the
    longest of them the answer that the default cap is held against."""
    fewest, most = observed_row_labels()
    assert (fewest, most) == (110, LONGEST_ROW_LABELS[0])
    assert f"{fewest} to {most} a month" in described("list_attributes")


@pytest.mark.anyio
async def test_get_data_answers_the_largest_table_whole_over_mcp(
    replay_fixture: ReplayFixture,
) -> None:
    """Page 35's table, over core's default of 64 KB, comes whole through the server."""
    replay_october(replay_fixture, "wasde1026_xml")
    arguments = {"year": 2026, "month": 10, "table": LARGEST_TABLE}
    payload = await mcp_call(server, "usda_wasde_get_data", arguments)
    assert "note" not in payload, payload.get("note")
    assert len(payload["data"]) == 252
    assert {row["table_label"] for row in payload["data"]} == {LARGEST_TABLE}


@pytest.mark.anyio
async def test_page_14_s_records_say_their_basis_over_mcp(replay_fixture: ReplayFixture) -> None:
    """Page 14's subtitle, the basis of its U.S. rice figures, the last of each record's
    footnotes, a note without a mark (https://github.com/xippios/sdk-usda-wasde/issues/76),
    and its ``unit`` the XLS's, empty where the row prints its own."""
    replay_october(replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls")
    arguments = {"year": 2026, "month": 10, "table": RICE}
    payload = await mcp_call(server, "usda_wasde_get_data", arguments)
    assert "note" not in payload, payload.get("note")
    assert len(payload["data"]) == 148
    basis = {"on": "table", "mark": None, "text": "(Rough Equivalent of Rough and Milled Rice)"}
    assert [row["footnotes"][-1] for row in payload["data"]] == [basis] * 148
    assert {(row["unit"], row["unit_source"]) for row in payload["data"]} == {
        ("Million Acres", "xls"),
        ("Pounds", "xls"),
        ("Million Hundredweight", "xls"),
        (None, None),
    }


@pytest.mark.anyio
async def test_get_data_s_cut_answer_names_its_filters(replay_fixture: ReplayFixture) -> None:
    """A cut answer's note names the filters, with no offset to continue: ``MCP_CAPS``'s cap
    through a server built as ``mcp.py`` builds it, rows cut to 2, since the replayed sample's
    580 records of pages 8, 35 and 36 pass the cap's byte bound by about 3,000 bytes alone."""
    replay_october(replay_fixture, "wasde1026_xml")
    cap = dataclasses.replace(tasks.MCP_CAPS["get_data"], max_rows=2)
    narrow = build_server(ToolSet(SOURCE, [tasks.get_data], caps={"get_data": cap}))
    payload = await mcp_call(narrow, "usda_wasde_get_data", {"year": 2026, "month": 10})
    shown = len(payload["data"])
    assert shown == 2
    counts = f"showing {shown} of 580 rows (cap: {cap.max_rows} rows or {cap.max_bytes} bytes)"
    assert payload["note"] == f"{counts}; {cap.note}"
    assert "offset" not in payload["note"]


@pytest.mark.parametrize(
    "task",
    [
        tasks.get_data,
        tasks.list_tables,
        tasks.list_commodities,
        tasks.list_regions,
        tasks.list_attributes,
    ],
)
def test_a_month_before_july_2010_is_refused_before_anything_is_sent(
    respx_mock: respx.MockRouter, task: Callable[..., Any]
) -> None:
    """The maintainer's decision of 2026-11-27: the TXT tables are #31's."""
    with pytest.raises(InvalidRequestError) as caught:
        task(2010, 6)
    assert str(caught.value) == (
        "2010-06 is before July 2010, the first month whose WASDE has an XML file, from which "
        "this package reads the tables; the releases before it carry them as TXT files, which "
        "it does not read (https://github.com/xippios/sdk-usda-wasde/issues/31). Nothing was "
        "sent."
    )
    with pytest.raises(InvalidRequestError, match=r"^2010-06 is before July 2010"):
        task(2010, 6, release_id=95660, name="wasde-06-10-2010.txt")
    assert respx_mock.calls.call_count == 0


@pytest.mark.parametrize("month", [0, 13, -1])
def test_a_month_outside_1_to_12_is_refused_before_anything_is_sent(
    respx_mock: respx.MockRouter, month: int
) -> None:
    for task in (tasks.get_data, tasks.get_report_text):
        with pytest.raises(InvalidRequestError, match=r"month must be 1 to 12.*Nothing was sent"):
            task(2026, month)
    assert respx_mock.calls.call_count == 0


MONTH_TASKS = [
    tasks.get_data,
    tasks.list_tables,
    tasks.list_commodities,
    tasks.list_regions,
    tasks.list_attributes,
    tasks.get_report_text,
]
"""The six tasks that read one month's report."""


@pytest.mark.parametrize("task", MONTH_TASKS)
def test_a_past_month_without_a_wasde_answers_the_empty_list_with_a_note(
    replay_fixture: ReplayFixture, task: Callable[..., Any]
) -> None:
    """October 2025 has no WASDE (OBSERVED.md): the empty list, a note, no file read.

    One answer for no data for a list task (sdk-core ADR-0061, decision 6;
    https://github.com/xippios/sdk-usda-esr/issues/88). The walk reads pages 0 and 1, and
    esmis's cache answers page 0 again for the latest release, which is after the month.
    """
    listed, after_it = replay_pages(replay_fixture)
    result = task(2025, 10)
    assert result.data == []
    assert result.meta.notes == ["ESMIS lists no WASDE release in 2025-10, so no file was read."]
    assert result.meta.source == SOURCE
    assert result.meta.endpoint == RELEASES
    assert result.meta.request == {"year": 2025, "month": 10}
    assert (result.meta.vintage, result.meta.published_at) == (None, None)
    assert (sent_urls(listed), sent_urls(after_it)) == ([PAGE_0], [PAGE_1])


@pytest.mark.parametrize("task", MONTH_TASKS)
def test_a_month_after_the_latest_release_is_not_found_naming_it(
    replay_fixture: ReplayFixture, task: Callable[..., Any]
) -> None:
    """November 2026, after page 0's latest, October's: page 0 alone ends the walk.

    A task of one period that knows the latest release refuses a period after it
    (conventions §4 and §5; https://github.com/xippios/sdk-usda-esr/issues/88).
    """
    listed, after_it = replay_pages(replay_fixture)
    with pytest.raises(NotFoundError) as caught:
        task(2026, 11)
    assert str(caught.value) == (
        "ESMIS lists no WASDE release in 2026-11 yet: the latest is that of 2026-10 (release "
        "796099, 2026-10-09). ESMIS's list of WASDE releases was read, and no file was "
        "requested."
    )
    assert (sent_urls(listed), sent_urls(after_it)) == ([PAGE_0], [])


def walk_of_wasde(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    """esmis's ``list_releases`` refused by core's walk as it refuses WASDE's 29 pages.

    Each page that ``fetch`` answers, 25 placeholders and ESMIS's count of 703 releases on
    2026-10-28, is an input of the test, not an answer from ESMIS. Core's ``fetch_pages``
    walks them under esmis's bound of 24 pages, with a stop that never ends the walk where
    ``since`` is given, and raises its own refusal, which names ``page``. The list holds
    one ``True`` per page fetched.
    """
    fetched: list[bool] = []

    async def list_releases_async(
        publication_identifier: str, *, since: date | None = None, **_: object
    ) -> None:
        async def fetch(offset: int) -> tuple[list[int], int]:
            fetched.append(True)
            return [0] * 25, 703

        await fetch_pages(
            fetch,
            page_size=25,
            most=24,
            paging="page",
            stop=None if since is None else lambda page: False,
            source="usda-esmis",
        )

    monkeypatch.setattr(esmis, "list_releases_async", list_releases_async)
    return fetched


def test_a_month_older_than_one_walk_reaches_is_refused_saying_what_was_sent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In this package's words, which name no ``page``, a task here takes none.

    ``get_report_text`` reads a month before July 2010 from its XLS or PDF, and one call
    reads 24 pages of ESMIS's list, back to about 1982.
    """
    fetched = walk_of_wasde(monkeypatch)
    with pytest.raises(InvalidRequestError) as caught:
        tasks.get_report_text(1981, 6)
    assert str(caught.value) == (
        "1981-06 lies further back than one call reads ESMIS's list of WASDE releases: its "
        "24 pages from the newest were read, 24 requests, back to about 1982, and no file "
        "was requested."
    )
    assert "page" not in str(caught.value).replace("pages", "")
    assert len(fetched) == 24


def test_list_releases_without_since_is_refused_after_its_first_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WASDE's releases fill more pages than one call reads: the refusal names ``since``."""
    fetched = walk_of_wasde(monkeypatch)
    with pytest.raises(InvalidRequestError) as caught:
        tasks.list_releases(until=date(2026, 6, 30))
    assert str(caught.value) == (
        "WASDE's releases fill more pages of ESMIS's list than the 24 that one call reads: "
        "pass since, e.g. 2015-01-01, to read the releases from then on. The first page was "
        "read, 1 request."
    )
    assert len(fetched) == 1
    fetched.clear()
    with pytest.raises(InvalidRequestError) as caught:
        tasks.list_releases(since=date(1980, 1, 1))
    assert str(caught.value) == (
        "1980-01-01 lies further back than one call reads ESMIS's list of WASDE releases: its "
        "24 pages from the newest were read, 24 requests, back to about 1982."
    )
    assert len(fetched) == 24


def refused(path: Path, **_: object) -> list[Any]:
    """A reader's refusal of the file downloaded, as the XML reader words one.

    The refusal raised here is an input of the test, not an answer from ESMIS.
    """
    raise ValidationError("wasde.xml: page sr99 is not a page this reader knows", raw=None)


def test_a_file_the_reader_refuses_is_named_as_downloaded(
    replay_fixture: ReplayFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A refusal after a request says what was sent (conventions §5)."""
    monkeypatch.setattr(tasks, "parse_wasde_xml", refused)
    *_, download = replay_october(replay_fixture, "wasde1026_xml")
    with pytest.raises(ValidationError) as caught:
        tasks.get_data(2026, 10)
    assert str(caught.value) == (
        "wasde1026.xml of release 796099 was downloaded and could not be read: wasde.xml: page "
        "sr99 is not a page this reader knows"
    )
    assert sent_urls(download) == [XML]


def test_a_month_s_file_without_all_its_pages_is_refused_naming_it(
    replay_fixture: ReplayFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A month is read whole or refused: the body of the fixture, a sample of pages 8, 35 and
    36, lacks the others, as a file of a form not known that left a page out would."""
    monkeypatch.setattr(tasks, "PAGES", wasde_xml.PAGES)
    replay_october(replay_fixture, "wasde1026_xml")
    with pytest.raises(ValidationError) as caught:
        tasks.get_data(2026, 10)
    assert str(caught.value) == (
        "wasde1026.xml of release 796099 was downloaded and could not be read: wasde.xml: the "
        "file holds pages 8, 35, 36, where 8 to 37 were asked for: it lacks 9 to 34, 37"
    )


def test_list_tables_answers_the_month_s_titles(replay_fixture: ReplayFixture) -> None:
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr11_sr24", "wasde1026_xls")
    result = tasks.list_tables(2026, 10)
    assert result.data == [
        WasdeTable(table="U.S. Wheat Supply and Use  1/", table_label="U.S. Wheat Supply and Use"),
        WasdeTable(
            table="U.S. Wheat by Class: Supply and Use",
            table_label="U.S. Wheat by Class: Supply and Use",
        ),
        WasdeTable(
            table="World Rice Supply and Use  (Milled Basis)  1/",
            table_label="World Rice Supply and Use (Milled Basis)",
        ),
    ]
    assert result.meta.vintage == "796099"
    assert result.meta.request == {"year": 2026, "month": 10, "release_id": 796099, "url": XML}
    assert sent_urls(xls) == [], "no commodity is answered, so no XLS is read"
    assert [row.table for row in tasks.list_tables(2026, 10, search="class").data] == [
        "U.S. Wheat by Class: Supply and Use"
    ]


def test_list_commodities_answers_the_month_s_commodities(replay_fixture: ReplayFixture) -> None:
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls")
    result = tasks.list_commodities(2026, 10)
    assert result.data == [
        WasdeCommodity(commodity=name, commodity_label=name, commodity_source="xls", tables=[RICE])
        for name in ("TOTAL RICE", "LONG-GRAIN RICE", "MEDIUM & SHORT-GRAIN RICE")
    ]
    assert result.meta.request["xls_url"] == XLS
    assert sent_urls(xls) == [XLS]


def test_list_regions_answers_the_month_s_regions(replay_fixture: ReplayFixture) -> None:
    replay_october(replay_fixture, "wasde1026_xml_sr11_sr24")
    result = tasks.list_regions(2026, 10, search="china")
    rice = ["World Rice Supply and Use (Milled Basis)"]
    assert result.data == [
        WasdeRegion(region="    World Less China", region_label="World Less China", tables=rice),
        WasdeRegion(region="        China", region_label="China", tables=rice),
    ]
    assert result.meta.request["search"] == "china"


def test_list_attributes_answers_the_month_s_row_labels(replay_fixture: ReplayFixture) -> None:
    """One row per row label as printed, so a label printed with a line break has a row of its
    own, and ``get_data``'s ``attribute`` keeps the records of one label as read, whatever
    their table (https://github.com/xippios/sdk-usda-wasde/issues/23,
    https://github.com/xippios/sdk-usda-wasde/issues/32)."""
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr11_sr24", "wasde1026_xls")
    rice = "World Rice Supply and Use (Milled Basis)"
    result = tasks.list_attributes(2026, 10, search="ending stocks")
    assert result.data == [
        WasdeAttribute(
            attribute="Ending Stocks",
            attribute_label="Ending Stocks",
            tables=["U.S. Wheat Supply and Use"],
        ),
        WasdeAttribute(
            attribute="Ending Stocks, Total",
            attribute_label="Ending Stocks, Total",
            tables=["U.S. Wheat by Class: Supply and Use"],
        ),
        WasdeAttribute(
            attribute="Ending\r\nStocks", attribute_label="Ending Stocks", tables=[rice]
        ),
    ]
    assert result.meta.vintage == "796099"
    assert result.meta.request == {
        "year": 2026,
        "month": 10,
        "search": "ending stocks",
        "release_id": 796099,
        "url": XML,
    }
    printed = {record.attribute for record in parse_wasde_xml(SR11_SR24)} - {None}
    assert len(tasks.list_attributes(2026, 10).data) == len(printed) == 21
    kept = tasks.get_data(2026, 10, attribute="Ending Stocks")
    assert {record.attribute_label for record in kept.data} == {"Ending Stocks"}
    assert {record.table_label for record in kept.data} == {"U.S. Wheat Supply and Use", rice}
    assert len(kept.data) == 50
    assert sent_urls(xls) == [XLS], "page 11's records ask the XLS for their units"


def meats_of_october_2026(respx_mock: respx.MockRouter) -> respx.Route:
    """NOT RECORDED: the sample of pages 31 and 32 of October 2026's XML, cut from the file
    downloaded on 2026-10-28 (``tests/fixtures/files/README.md``), served in memory at that
    file's URL, as the recorded XML downloads serve the file's other samples (conventions §10,
    kind 3)."""
    return respx_mock.get(XML).mock(
        return_value=httpx.Response(200, content=SR31_SR32.read_bytes())
    )


def test_list_commodities_names_page_32_s_table_for_beef(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """The commodities that a page prints as its rows are the month's own, so ``search="beef"``
    names page 32's ``U.S. Meats Supply and Use`` beside page 31's quarterly table
    (https://github.com/xippios/sdk-usda-wasde/issues/23)."""
    listed, after_it = replay_pages(replay_fixture)
    release = replay_fixture("release_find_by_id", "796099")
    download = meats_of_october_2026(respx_mock)
    result = tasks.list_commodities(2026, 10, search="beef")
    assert result.data == [
        WasdeCommodity(
            commodity="Beef",
            commodity_label="Beef",
            commodity_source=None,
            tables=["U.S. Quarterly Animal Product Production", "U.S. Meats Supply and Use"],
        )
    ]
    assert "xls_url" not in result.meta.request, "no record of pages 12 to 15, so no XLS"
    assert (sent_urls(listed), sent_urls(after_it)) == ([PAGE_0], [PAGE_1])
    assert (sent_urls(release), sent_urls(download)) == ([RELEASE], [XML])
    assert respx_mock.calls.call_count == 4, "pages 0 and 1, the release and the XML"


def test_get_report_text_reads_the_xls_sheet(
    replay_fixture: ReplayFixture, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    listed, after_it, release, download = replay_october(replay_fixture, "wasde1026_xls")
    before = datetime.now(UTC)
    result = tasks.get_report_text(2026, 10)
    after = datetime.now(UTC)
    assert result.data == [row.text for row in parse_wasde_xls(XLS_SAMPLE)]
    assert result.data[0] == "WASDE - 676\r"
    assert result.meta.endpoint == "wasde1026.xls", "the file read"
    assert result.meta.vintage == "796099", "the ESMIS release id"
    assert (result.meta.published_at, result.meta.published_at_naive) == (OCTOBER_PRINTED, True)
    assert result.meta.request == {"year": 2026, "month": 10, "release_id": 796099, "url": XLS}
    assert_time_between(result.meta.retrieved_at, before, after)
    assert (sent_urls(listed), sent_urls(after_it), sent_urls(release), sent_urls(download)) == (
        [PAGE_0],
        [PAGE_1],
        [RELEASE],
        [XLS],
    )
    assert list(tmp_path.iterdir()) == []


def july_2010() -> EsmisRelease:
    """Release 95659, 2010-07, as recorded: TXT, XML, PDF and XLS.

    The release parsed here is an input of the test, not an answer from ESMIS.
    """
    fixture = load_fixture(FIXTURES / "release_find_by_id" / "95659.json")
    body = json.loads(fixture.response.content)
    (release,) = TypeAdapter(ReleaseResults).validate_python(body).results
    return release


def leaving_out(release: EsmisRelease, format: str) -> Release:
    """The recorded release with its files of ``format`` left out, projected.

    The release built here is an input of the test, not an answer from ESMIS.
    """
    files = [url for url in release.files if not url.endswith(f".{format}")]
    return tasks._release(release.model_copy(update={"files": files}))


@pytest.mark.anyio
async def test_a_release_without_an_xls_is_read_from_its_pdf(
    replay_fixture: ReplayFixture, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Release 95659 read as one without an XLS: its PDF's narrative, pages 1 to 5."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    release = replay_fixture("release_find_by_id", "95659")
    download = replay_fixture("download_release_file", "wasde-07-09-2010_pdf")
    july = leaving_out(july_2010(), "xls")
    assert tasks._carrying([july], ("xls", "pdf"), "no XLS or PDF").id == "95659"
    result = await tasks._narrative(july, {"year": 2010, "month": 7})
    assert result.data == [page.text for page in parse_wasde_pdf(PDF_SAMPLE)]
    assert len(result.data) == 5
    assert result.meta.endpoint == "wasde-07-09-2010.pdf"
    assert result.meta.vintage == "95659", "the ESMIS release id"
    assert (result.meta.published_at, result.meta.published_at_naive) == (JULY_2010_PRINTED, True)
    assert result.meta.request == {"year": 2010, "month": 7, "release_id": 95659, "url": PDF_2010}
    assert (sent_urls(release), sent_urls(download)) == ([RELEASE_2010], [PDF_2010])
    assert list(tmp_path.iterdir()) == []


def no_narrative(path: Path) -> list[Any]:
    """``parse_wasde_xls`` on a workbook without the sheet, as its own refusal reads.

    The refusal raised here is an input of the test, not an answer from ESMIS.
    """
    raise NotFoundError(
        "wasde.xls: the workbook has no sheet 'WASDE Text', which holds the narrative; its "
        "sheets: Revisions",
        source=SOURCE,
    )


@pytest.mark.anyio
async def test_an_xls_without_the_narrative_gives_way_to_the_pdf(
    replay_fixture: ReplayFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The recorded XLS answer served at 2010's URL (conventions §10, kind 3); the test
    asserts what was sent and what the PDF gives."""
    monkeypatch.setattr(tasks, "parse_wasde_xls", no_narrative)
    release = replay_fixture("release_find_by_id", "95659")
    xls = replay_fixture("download_release_file", "wasde1026_xls", url=XLS_2010)
    pdf = replay_fixture("download_release_file", "wasde-07-09-2010_pdf")
    result = await tasks._narrative(tasks._release(july_2010()), {})
    assert result.meta.endpoint == "wasde-07-09-2010.pdf"
    assert result.data == [page.text for page in parse_wasde_pdf(PDF_SAMPLE)]
    assert sent_urls(release) == [RELEASE_2010], "esmis's cache answers the PDF's lookup"
    assert (sent_urls(xls), sent_urls(pdf)) == ([XLS_2010], [PDF_2010])


@pytest.mark.anyio
async def test_an_xls_without_the_narrative_and_no_pdf_is_not_found(
    replay_fixture: ReplayFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The recorded XLS answer served at 2010's URL (conventions §10, kind 3)."""
    monkeypatch.setattr(tasks, "parse_wasde_xls", no_narrative)
    replay_fixture("release_find_by_id", "95659")
    replay_fixture("download_release_file", "wasde1026_xls", url=XLS_2010)
    pdf = replay_fixture("download_release_file", "wasde-07-09-2010_pdf")
    with pytest.raises(NotFoundError) as caught:
        await tasks._narrative(leaving_out(july_2010(), "pdf"), {})
    assert str(caught.value) == (
        "wasde-07-09-2010.xls of release 95659 was downloaded and holds no narrative, and the "
        "release has no PDF file (its formats: txt, xml, xls): wasde.xls: the workbook has no "
        "sheet 'WASDE Text', which holds the narrative; its sheets: Revisions"
    )
    assert sent_urls(pdf) == []


def test_a_month_without_an_xls_or_a_pdf_is_refused_naming_its_formats() -> None:
    """As 1995 to 1997 are, TXT only (OBSERVED.md).

    Page 0's first release, with its TXT file alone.
    The release built here is an input of the test, not an answer from ESMIS.
    """
    october = page_0()[0]
    txt = october.model_copy(
        update={"files": [url for url in october.files if url.endswith(".txt")]}
    )
    with pytest.raises(NotFoundError) as caught:
        tasks._carrying(
            [tasks._release(txt)],
            ("xls", "pdf"),
            "no WASDE release of 1996-05 has an XLS or PDF file",
        )
    assert str(caught.value) == (
        "no WASDE release of 1996-05 has an XLS or PDF file: release 796099 (2026-10-09) has "
        "txt. ESMIS's list of WASDE releases was read, and no file was requested."
    )


def replay_list(replay_fixture: ReplayFixture, pages: int) -> list[respx.Route]:
    """WASDE's release pages 0 to ``pages - 1``, each at its recorded URL.

    Pages 0 to 7 as xippios-usda-esmis recorded them on 2026-11-27, byte for byte, and page 8
    as recorded here on 2026-12-03, 704 releases on both days. A walk to 2019-11 reads pages
    0 to 4, page 4's newest release being of 2018; a walk to 2013-08 pages 0 to 8.
    """
    cases = [f"wasde_2026_11_27_page{page}" for page in range(8)] + ["wasde_page8"]
    return [
        replay_fixture("release_find_by_identifier", case, match_params=["page"])
        for case in cases[:pages]
    ]


def page_urls(pages: int) -> list[list[str]]:
    """The URL each of the first ``pages`` pages of the list was asked for at, once each."""
    return [[f"{ESMIS}/api/v1/release/findByIdentifier/wasde?page={page}"] for page in range(pages)]


def releases_of_page(page: int) -> dict[str, Release]:
    """The releases of the list's page of 2026-11-27, as esmis parses them and this package
    projects them, by id: page 3 holds November 2019's three, page 7 July 2013's, August
    2013's and January 2014's.

    Each release parsed here is an input of the test, not an answer from ESMIS.
    """
    case = f"wasde_2026_11_27_page{page}.json"
    fixture = load_fixture(FIXTURES / "release_find_by_identifier" / case)
    body = json.loads(fixture.response.content)
    listed = TypeAdapter(ReleaseResults).validate_python(body).results
    return {release.id: tasks._release(release) for release in listed}


def test_a_file_named_orig_or_r1_is_passed_over_where_a_plain_one_stands() -> None:
    """Of a release's files of a format, the plain ones come first in ESMIS's order, then those
    named ``ORIG…`` or ``R1…``: the first is the one a task reads without ``name``
    (https://github.com/xippios/sdk-usda-wasde/issues/20). July 2013's plain workbook is the
    last of its three (``docs/upstream/OBSERVED.md``, "The files of a month with several"), so
    the rule needs no exception for it."""
    releases = releases_of_page(7)

    def names(release: str, format: str) -> list[str]:
        return [file.name for file in tasks._files(releases[release], format)]

    assert names("95621", "xml") == ["wasde-08-12-2013.xml", "ORIGwasde-08-12-2013.xml"]
    assert names("95621", "xls") == ["wasde-08-12-2013.xls", "ORIGwasde-08-12-2013.xls"]
    assert names("95621", "pdf") == ["wasde-08-12-2013.pdf", "ORIGwasde-08-12-2013.pdf"]
    assert names("95622", "xml") == ["wasde-07-11-2013.xml"]
    assert names("95622", "xls") == [
        "wasde-07-11-2013.xls",
        "ORIGwasde-07-11-2013.xls",
        "R1wasde-07-11-2013.xls",
    ]
    assert names("95622", "pdf") == [
        "wasde-07-11-2013.pdf",
        "R1wasde-07-11-2013.pdf",
        "ORIGwasde-07-11-2013.pdf",
    ]
    assert names("95622", "txt") == []


def test_an_original_alone_is_read_where_no_plain_file_stands() -> None:
    """Release 95621 with its plain XML left out: its original is then the first.

    The release built here is an input of the test, not an answer from ESMIS.
    """
    august = releases_of_page(7)["95621"]
    files = [file for file in august.files if file.name != "wasde-08-12-2013.xml"]
    original = august.model_copy(update={"files": files})
    assert [file.name for file in tasks._files(original, "xml")] == ["ORIGwasde-08-12-2013.xml"]


LISTED_FIRST = {
    "95776": [
        "wasde-05-10-2001_wheat-revision.pdf",
        "wasde-05-10-2001.pdf",
        "wasde-05-10-2001_wheat-revision.xls",
        "wasde-05-10-2001.txt",
    ],
    "95763": [
        "wasde-05-10-2002_broilers_revision.pdf",
        "wasde-05-10-2002_EUgrains_revision.xls",
        "wasde-05-10-2002_world_grains_revision.pdf",
        "wasde-05-10-2002.pdf",
        "wasde-05-10-2002_EUgrains_revision.pdf",
        "wasde-05-10-2002_broilers_revision.xls",
        "wasde-05-10-2002_world_grains_revision.xls",
        "wasde-05-10-2002.txt",
    ],
    "95757": [
        "wasde-11-12-2002_China_wheat_revision.xls",
        "wasde-11-12-2002.txt",
        "wasde-11-12-2002_China_wheat_revision.pdf",
        "wasde-11-12-2002.pdf",
    ],
    "95733": [
        "wasde-11-12-2004_China_cotton_ending_stocks.pdf",
        "wasde-11-12-2004.txt",
        "wasde-11-12-2004.pdf",
    ],
    "95714": [
        "wasde-06-09-2006_revision.pdf",
        "wasde-06-09-2006_revision.txt",
        "wasde-06-09-2006.pdf",
        "wasde-06-09-2006.txt",
    ],
    "95713": [
        "wasde-07-12-2006_China_rice_revision.pdf",
        "wasde-07-12-2006.txt",
        "wasde-07-12-2006_China_rice_revision.doc",
        "wasde-07-12-2006.pdf",
    ],
    "95777": [
        "wasde-05-09-2001_rice-revision.xls",
        "wasde-05-09-2001_coursegrains-revision.pdf",
        "wasde-05-09-2001_coursegrains-revision.xls",
        "wasde-05-09-2001_rice-revision.pdf",
    ],
}
"""Six releases of 2001 to 2006 whose revision or special PDF ESMIS lists before the report's
own, and release 95777, which lists revision files alone: their file names in ESMIS's order
on 2026-11-27 (``docs/upstream/OBSERVED.md``, "File names")."""


def listing(release_id: str) -> Release:
    """A release that lists the files of ``LISTED_FIRST`` under its id, projected.

    The release built here, page 0's first with the id and the files replaced, is an input of
    the test, not an answer from ESMIS.
    """
    files = [
        f"{ESMIS}/sites/default/release-files/{release_id}/{name}"
        for name in LISTED_FIRST[release_id]
    ]
    return tasks._release(page_0()[0].model_copy(update={"id": release_id, "files": files}))


@pytest.mark.parametrize(
    ("release_id", "report"),
    [
        ("95776", "wasde-05-10-2001.pdf"),
        ("95763", "wasde-05-10-2002.pdf"),
        ("95757", "wasde-11-12-2002.pdf"),
        ("95733", "wasde-11-12-2004.pdf"),
        ("95714", "wasde-06-09-2006.pdf"),
        ("95713", "wasde-07-12-2006.pdf"),
        ("95777", "wasde-05-09-2001_coursegrains-revision.pdf"),
    ],
)
def test_a_file_named_on_past_the_report_s_date_is_passed_over(
    release_id: str, report: str
) -> None:
    """A name that runs on after ``wasde-MM-DD-YYYY`` before its extension, a revision table or
    a special report, is passed over where the report's own file of the format stands, and is
    the first where none stands, as in release 95777."""
    assert tasks._files(listing(release_id), "pdf")[0].name == report


def test_the_narrative_of_may_2001_is_read_from_the_report_s_pdf() -> None:
    """Release 95776's one workbook is a revision table, read first as 0.3.0 reads it, and the
    PDF after it is the report's, where 0.3.0 read the wheat revision listed before it."""
    assert [file.name for file in tasks._narrative_files(listing("95776"))] == [
        "wasde-05-10-2001_wheat-revision.xls",
        "wasde-05-10-2001.pdf",
    ]


JUNE_2006 = f"{ESMIS}/sites/default/release-files/95714"
REPORT_2006 = f"{JUNE_2006}/wasde-06-09-2006.pdf"
REVISION_2006 = f"{JUNE_2006}/wasde-06-09-2006_revision.pdf"


def june_2006(respx_mock: respx.MockRouter) -> respx.Route:
    """NOT RECORDED: release 95659's recorded answer by its id with the id, the date and the
    files of release 95714, 2006-06-09, as ``LISTED_FIRST`` gives them, for a release ESMIS was
    not recorded answering by its id (conventions §10, kind 4)."""
    fixture = load_fixture(FIXTURES / "release_find_by_id" / "95659.json")
    body = json.loads(fixture.response.content)
    files = [f"{JUNE_2006}/{name}" for name in LISTED_FIRST["95714"]]
    body["results"][0].update(id="95714", release_datetime="2006-06-09T12:00:00+0000", files=files)
    route = respx_mock.get(f"{ESMIS}/api/v1/release/findById/95714")
    return route.mock(return_value=httpx.Response(200, json=body))


def cut_pdf(respx_mock: respx.MockRouter, url: str) -> respx.Route:
    """NOT RECORDED: the July 2010 PDF's recorded download, its sample, cut in memory to its
    first 1024 bytes, which pypdf cannot read, served at ``url`` (conventions §10, kind 4)."""
    content = PDF_SAMPLE.read_bytes()[:1024]
    return respx_mock.get(url).mock(return_value=httpx.Response(200, content=content))


def test_a_refused_report_pdf_gives_way_to_the_pdf_listed_before_it(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """No call that 0.3.0 answered is refused: where the report's PDF cannot be read, the
    revision PDF that ESMIS lists before it, the file 0.3.0 read, answers, and the note says
    why (https://github.com/xippios/sdk-core/issues/657). Three requests: the release, the
    report's PDF and the revision's.

    NOT RECORDED: the July 2010 PDF's recorded download serves the revision's URL, a file that
    ESMIS was not recorded serving, so the test asserts only the requests it sent and what the
    task does with the body served there, the pages that ``parse_wasde_pdf`` reads of it, and
    never what ESMIS serves at that URL (conventions §10, kind 3).
    """
    release = june_2006(respx_mock)
    report = cut_pdf(respx_mock, REPORT_2006)
    revision = replay_fixture("download_release_file", "wasde-07-09-2010_pdf", url=REVISION_2006)
    result = tasks.get_report_text(2006, 6, release_id=95714)
    served = PDF_SAMPLE  # the body of the replayed download, the July 2010 PDF whole
    assert result.data == [page.text for page in parse_wasde_pdf(served)]
    assert (result.meta.endpoint, result.meta.vintage) == ("wasde-06-09-2006_revision.pdf", "95714")
    assert result.meta.request == {
        "year": 2006,
        "month": 6,
        "release_id": 95714,
        "url": REVISION_2006,
    }
    *found, why = result.meta.notes
    assert found == [
        "Release 95714 lists 2 PDF files: wasde-06-09-2006_revision.pdf was read, not "
        "wasde-06-09-2006.pdf; name reads another."
    ]
    assert why.startswith(
        "wasde-06-09-2006.pdf could not be read, so wasde-06-09-2006_revision.pdf, which ESMIS "
        "lists before it, answers: wasde-06-09-2006.pdf of release 95714 was downloaded and "
        "could not be read: wasde.pdf: not a PDF pypdf reads: "
    )
    assert sent_urls(release) == [f"{ESMIS}/api/v1/release/findById/95714"]
    assert (sent_urls(report), sent_urls(revision)) == ([REPORT_2006], [REVISION_2006])


def test_where_both_pdfs_are_refused_the_refusal_is_0_3_0_s(respx_mock: respx.MockRouter) -> None:
    """The refusal of the PDF that 0.3.0 read, its class and its message, as 0.3.0 raised it."""
    june_2006(respx_mock)
    cut_pdf(respx_mock, REPORT_2006)
    cut_pdf(respx_mock, REVISION_2006)
    with pytest.raises(ValidationError) as caught:
        tasks.get_report_text(2006, 6, release_id=95714)
    assert str(caught.value).startswith(
        "wasde-06-09-2006_revision.pdf of release 95714 was downloaded and could not be read: "
        "wasde.pdf: not a PDF pypdf reads: "
    )


def test_a_report_pdf_named_by_the_caller_gives_way_to_no_other(
    respx_mock: respx.MockRouter,
) -> None:
    """``name`` reaches the report's PDF, and its refusal stands: 0.3.0 took no ``name``."""
    june_2006(respx_mock)
    report = cut_pdf(respx_mock, REPORT_2006)
    revision = cut_pdf(respx_mock, REVISION_2006)
    with pytest.raises(ValidationError) as caught:
        tasks.get_report_text(2006, 6, release_id=95714, name="wasde-06-09-2006.pdf")
    assert str(caught.value).startswith(
        "wasde-06-09-2006.pdf of release 95714 was downloaded and could not be read: "
    )
    assert (sent_urls(report), sent_urls(revision)) == ([REPORT_2006], [])


def test_august_2013_answers_from_its_file_without_a_prefix(replay_fixture: ReplayFixture) -> None:
    """Release 95621 lists ``ORIGwasde-08-12-2013.xml`` before ``wasde-08-12-2013.xml``, and
    the task reads the second, where 0.3.0 read the first, the same bytes
    (``docs/upstream/OBSERVED.md``, "Older and revised files"): the records are those of the
    file 0.3.0 downloaded, and ``meta.endpoint`` names the file read. The walk reads pages 0
    to 8, then the release and the file."""
    pages = replay_list(replay_fixture, 9)
    release = replay_fixture("release_find_by_id", "95621")
    download = replay_fixture("download_release_file", "wasde-08-12-2013_xml")
    result = tasks.get_data(2013, 8)
    assert result.data == parse_wasde_xml(SAMPLE_2013), "the records of the replayed body"
    assert (result.meta.endpoint, result.meta.vintage) == ("wasde-08-12-2013.xml", "95621")
    assert result.meta.request == {"year": 2013, "month": 8, "release_id": 95621, "url": XML_2013}
    assert result.meta.notes == [
        "Release 95621 lists 2 XML files: wasde-08-12-2013.xml was read, not "
        "ORIGwasde-08-12-2013.xml; name reads another."
    ]
    assert [sent_urls(page) for page in pages] == page_urls(9)
    assert (sent_urls(release), sent_urls(download)) == ([RELEASE_2013], [XML_2013])


def original_of_august_2013(replay_fixture: ReplayFixture) -> respx.Route:
    """NOT RECORDED: the recorded download of ``wasde-08-12-2013.xml`` served at the URL of
    ``ORIGwasde-08-12-2013.xml``, which ESMIS answers alike, the two being one file, byte for
    byte (``docs/upstream/OBSERVED.md``, "The files of a month with several"; conventions
    §10, kind 3)."""
    return replay_fixture("download_release_file", "wasde-08-12-2013_xml", url=ORIGINAL_2013)


def test_august_2013_s_original_answers_by_its_name(replay_fixture: ReplayFixture) -> None:
    """``name`` reaches the file that the rule passes over, and the note names the other."""
    replay_list(replay_fixture, 9)
    release = replay_fixture("release_find_by_id", "95621")
    original = original_of_august_2013(replay_fixture)
    result = tasks.get_data(2013, 8, name="ORIGwasde-08-12-2013.xml")
    assert result.data == parse_wasde_xml(SAMPLE_2013)
    assert result.meta.endpoint == "ORIGwasde-08-12-2013.xml"
    assert result.meta.request == {
        "year": 2013,
        "month": 8,
        "release_id": 95621,
        "name": "ORIGwasde-08-12-2013.xml",
        "url": ORIGINAL_2013,
    }
    assert result.meta.notes == [
        "Release 95621 lists 2 XML files: ORIGwasde-08-12-2013.xml was read, not "
        "wasde-08-12-2013.xml; name reads another."
    ]
    assert (sent_urls(release), sent_urls(original)) == ([RELEASE_2013], [ORIGINAL_2013])


def test_a_release_named_by_its_id_is_read_without_the_list(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """Two requests here, the release by its id and its XML, and no page of the list: the
    release is read by ``esmis.get_release``, whose answer esmis's cache gives the download's
    lookup again."""
    release = replay_fixture("release_find_by_id", "95621")
    download = replay_fixture("download_release_file", "wasde-08-12-2013_xml")
    result = tasks.get_data(2013, 8, release_id=95621)
    assert result.data == parse_wasde_xml(SAMPLE_2013)
    assert (result.meta.endpoint, result.meta.vintage) == ("wasde-08-12-2013.xml", "95621")
    assert result.meta.request == {"year": 2013, "month": 8, "release_id": 95621, "url": XML_2013}
    assert (sent_urls(release), sent_urls(download)) == ([RELEASE_2013], [XML_2013])
    assert respx_mock.calls.call_count == 2


def latest_xml(release_id: str) -> str:
    """The URL of a release of 2019-11's ``latest.xml``, as its recording lists it."""
    fixture = load_fixture(FIXTURES / "release_find_by_id" / f"{release_id}.json")
    (release,) = json.loads(fixture.response.content)["results"]
    (url,) = [url for url in release["files"] if url.endswith("/latest.xml")]
    return str(url)


def test_november_2019_names_the_releases_not_taken(replay_fixture: ReplayFixture) -> None:
    """Page 3 lists 95545, 95546 and 95544, all of 2019-11-08 at noon: the task reads the
    first, as 0.3.0 does, and ``meta.notes`` names the two others. Their XML is one file, byte
    for byte (``docs/upstream/OBSERVED.md``), so the records are the same whichever answers.

    NOT RECORDED: October 2026's recorded XML download served at release 95545's
    ``latest.xml``; the test asserts what was sent and what the answer names (conventions
    §10, kind 3).
    """
    pages = replay_list(replay_fixture, 5)
    release = replay_fixture("release_find_by_id", "95545")
    download = replay_fixture("download_release_file", "wasde1026_xml", url=latest_xml("95545"))
    result = tasks.get_data(2019, 11)
    assert (result.meta.endpoint, result.meta.vintage) == ("latest.xml", "95545")
    assert result.meta.notes == [
        "ESMIS lists 3 WASDE releases with an XML file in 2019-11: release 95545 (2019-11-08) "
        "was read, not release 95546 (2019-11-08) or release 95544 (2019-11-08); release_id "
        "reads another."
    ]
    assert [sent_urls(page) for page in pages] == page_urls(5)
    assert sent_urls(release) == [f"{ESMIS}/api/v1/release/findById/95545"]
    assert sent_urls(download) == [latest_xml("95545")]


@pytest.mark.parametrize("release_id", NOVEMBER_2019)
def test_each_release_of_november_2019_answers_by_its_id(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter, release_id: str
) -> None:
    """The release ESMIS answers for the id, and no note on the others: the list is not read.

    NOT RECORDED: October 2026's recorded XML download served at the release's
    ``latest.xml``; the test asserts what was sent and what the answer names (conventions
    §10, kind 3).
    """
    release = replay_fixture("release_find_by_id", release_id)
    download = replay_fixture("download_release_file", "wasde1026_xml", url=latest_xml(release_id))
    result = tasks.get_data(2019, 11, release_id=int(release_id))
    assert (result.meta.endpoint, result.meta.vintage) == ("latest.xml", release_id)
    assert result.meta.request == {
        "year": 2019,
        "month": 11,
        "release_id": int(release_id),
        "url": latest_xml(release_id),
    }
    assert result.meta.notes == []
    assert sent_urls(release) == [f"{ESMIS}/api/v1/release/findById/{release_id}"]
    assert sent_urls(download) == [latest_xml(release_id)]
    assert respx_mock.calls.call_count == 2


def test_a_note_names_only_the_releases_with_a_file_the_task_reads() -> None:
    """In 2014-01 release 95616 holds an ASC file alone (``docs/upstream/OBSERVED.md``, "Files
    by year"), so neither ``get_data``'s note nor ``get_report_text``'s names it:
    ``release_id=95616`` would read no file of theirs. November 2019's three releases hold
    every kind, and the note names the kinds the task reads."""
    page_7, page_3 = releases_of_page(7), releases_of_page(3)
    january = [page_7["95616"], page_7["95617"]]
    for formats in [("xml",), ("xls", "pdf")]:
        assert tasks._others(january, page_7["95617"], "2014-01", formats) == []
    november = [page_3[release] for release in NOVEMBER_2019]
    assert tasks._others(november, page_3["95545"], "2019-11", ("xls", "pdf")) == [
        "ESMIS lists 3 WASDE releases with an XLS or PDF file in 2019-11: release 95545 "
        "(2019-11-08) was read, not release 95546 (2019-11-08) or release 95544 (2019-11-08); "
        "release_id reads another."
    ]


def workbook_of_july_2010(respx_mock: respx.MockRouter) -> respx.Route:
    """NOT RECORDED: the sample of July 2010's workbook, its sheet ``WASDE Text`` copied from
    the file downloaded on 2026-11-27 (``tests/fixtures/files/README.md``), served in memory
    at that file's URL, as the recorded XLS download serves October 2026's sample
    (conventions §10, kind 3)."""
    return respx_mock.get(XLS_2010).mock(
        return_value=httpx.Response(200, content=XLS_SAMPLE_2010.read_bytes())
    )


def test_july_2010_s_text_is_its_pdf_s(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """Release 95659's workbook holds only its placeholder in ``WASDE Text``, so the PDF
    answers, pages 1 to 5, where 0.3.0 answered the placeholder
    (https://github.com/xippios/sdk-usda-wasde/issues/62)."""
    release = replay_fixture("release_find_by_id", "95659")
    workbook = workbook_of_july_2010(respx_mock)
    pdf = replay_fixture("download_release_file", "wasde-07-09-2010_pdf")
    result = tasks.get_report_text(2010, 7, release_id=95659)
    assert result.data == [page.text for page in parse_wasde_pdf(PDF_SAMPLE)]
    assert len(result.data) == 5
    assert (result.meta.endpoint, result.meta.vintage) == ("wasde-07-09-2010.pdf", "95659")
    assert result.meta.request == {"year": 2010, "month": 7, "release_id": 95659, "url": PDF_2010}
    assert sent_urls(release) == [RELEASE_2010], "esmis's cache answers the files' lookups"
    assert (sent_urls(workbook), sent_urls(pdf)) == ([XLS_2010], [PDF_2010])


def refused_pdf(path: Path) -> list[Any]:
    """``parse_wasde_pdf`` on a PDF without the committees' heading, as its own refusal reads.

    The refusal raised here is an input of the test, not an answer from ESMIS.
    """
    raise ValidationError(
        "wasde.pdf: none of its 2 pages prints the heading 'Interagency Commodity Estimates "
        "Committees' on a line of its own, so where the narrative ends cannot be told",
        raw=str(path),
        source=SOURCE,
    )


def test_a_placeholder_whose_pdf_is_refused_is_answered_as_0_3_0_answered_it(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No call that 0.3.0 answered is refused: where the release's PDF cannot be read, the
    workbook's placeholder answers, as it did in 0.3.0, and the note says why."""
    monkeypatch.setattr(tasks, "parse_wasde_pdf", refused_pdf)
    release = replay_fixture("release_find_by_id", "95659")
    workbook = workbook_of_july_2010(respx_mock)
    pdf = replay_fixture("download_release_file", "wasde-07-09-2010_pdf")
    result = tasks.get_report_text(2010, 7, release_id=95659)
    assert result.data == [PLACEHOLDER]
    assert (result.meta.endpoint, result.meta.vintage) == ("wasde-07-09-2010.xls", "95659")
    assert result.meta.request == {"year": 2010, "month": 7, "release_id": 95659, "url": XLS_2010}
    assert result.meta.notes == [
        "wasde-07-09-2010.xls's sheet 'WASDE Text' holds only its placeholder, and the PDF "
        "could not be read, so the placeholder answers: wasde-07-09-2010.pdf of release 95659 "
        "was downloaded and could not be read: wasde.pdf: none of its 2 pages prints the "
        "heading 'Interagency Commodity Estimates Committees' on a line of its own, so where "
        "the narrative ends cannot be told"
    ]
    assert sent_urls(release) == [RELEASE_2010]
    assert (sent_urls(workbook), sent_urls(pdf)) == ([XLS_2010], [PDF_2010])


@pytest.mark.anyio
async def test_a_placeholder_without_a_pdf_is_answered_as_0_3_0_answered_it(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """Release 95659 read with its PDF left out: the placeholder answers, with a note."""
    replay_fixture("release_find_by_id", "95659")
    workbook = workbook_of_july_2010(respx_mock)
    result = await tasks._narrative(leaving_out(july_2010(), "pdf"), {})
    assert result.data == [PLACEHOLDER]
    assert result.meta.endpoint == "wasde-07-09-2010.xls"
    assert result.meta.notes == [
        "wasde-07-09-2010.xls's sheet 'WASDE Text' holds only its placeholder, and the release "
        "has no PDF file (its formats: txt, xml, xls), so the placeholder answers."
    ]
    assert sent_urls(workbook) == [XLS_2010]


READ_BY_ID = "ESMIS's release was read by its id, and no file was requested."


def test_a_release_of_another_month_is_refused_with_both_dates(
    replay_fixture: ReplayFixture,
) -> None:
    """A refusal after the release's lookup says what was sent (conventions §5)."""
    release = replay_fixture("release_find_by_id", "95621")
    with pytest.raises(InvalidRequestError) as caught:
        tasks.get_data(2013, 7, release_id=95621)
    assert str(caught.value) == (
        "release 95621 is the WASDE of 2013-08-12, not of 2013-07: pass year=2013 and month=8 "
        f"with it. {READ_BY_ID}"
    )
    assert sent_urls(release) == [RELEASE_2013]


def another_publication(respx_mock: respx.MockRouter) -> respx.Route:
    """NOT RECORDED: release 796099's recorded answer with its title, identifier and agency
    those of another publication, ``Dry Whey - Central U.S.`` of AMS as xippios-usda-esmis
    recorded that publication's releases on 2026-11-27, for a release ESMIS was not recorded
    answering by its id (conventions §10, kind 4)."""
    fixture = load_fixture(FIXTURES / "release_find_by_id" / "796099.json")
    body = json.loads(fixture.response.content)
    body["results"][0].update(
        title="Dry Whey - Central U.S.", identifier=["AMS_1045"], agency_acronym="AMS"
    )
    return respx_mock.get(RELEASE).mock(return_value=httpx.Response(200, json=body))


@pytest.mark.parametrize("task", MONTH_TASKS)
def test_a_release_of_another_publication_is_refused_with_both_dates(
    respx_mock: respx.MockRouter, task: Callable[..., Any]
) -> None:
    release = another_publication(respx_mock)
    with pytest.raises(InvalidRequestError) as caught:
        task(2026, 10, release_id=796099)
    assert str(caught.value) == (
        "release 796099 is no WASDE release: ESMIS lists it as 'Dry Whey - Central U.S.' "
        f"(AMS_1045) of 2026-10-09, where the WASDE of 2026-10 was asked for. {READ_BY_ID}"
    )
    assert sent_urls(release) == [RELEASE]
    assert respx_mock.calls.call_count == 1


@pytest.mark.parametrize(
    ("task", "name", "refusal"),
    [
        (
            tasks.get_data,
            "wasde-08-12-2013.txt",
            "no WASDE release of 2013-08 that was read has a file named "
            "'wasde-08-12-2013.txt': release 95621 (2013-08-12) has ORIGwasde-08-12-2013.xls, "
            "ORIGwasde-08-12-2013.pdf, wasde-08-12-2013.pdf, ORIGwasde-08-12-2013.xml, "
            "wasde-08-12-2013.xls, wasde-08-12-2013.xml.",
        ),
        (
            tasks.list_tables,
            "wasde-08-12-2013.pdf",
            "wasde-08-12-2013.pdf is release 95621's PDF file, and this task reads an XML "
            "file, of which the release has ORIGwasde-08-12-2013.xml, wasde-08-12-2013.xml.",
        ),
        (
            tasks.get_report_text,
            "wasde-08-12-2013.xml",
            "wasde-08-12-2013.xml is release 95621's XML file, and this task reads an XLS or "
            "PDF file, of which the release has ORIGwasde-08-12-2013.xls, "
            "ORIGwasde-08-12-2013.pdf, wasde-08-12-2013.pdf, wasde-08-12-2013.xls.",
        ),
    ],
    ids=["unknown", "a-pdf-for-the-xml", "an-xml-for-the-narrative"],
)
def test_a_name_the_task_cannot_read_is_refused_with_the_release_s_files(
    replay_fixture: ReplayFixture,
    respx_mock: respx.MockRouter,
    task: Callable[..., Any],
    name: str,
    refusal: str,
) -> None:
    """An unknown ``name`` is refused with the release's files, and one of a format the task
    does not read with those of the formats it reads, before any file is requested."""
    release = replay_fixture("release_find_by_id", "95621")
    with pytest.raises(InvalidRequestError) as caught:
        task(2013, 8, release_id=95621, name=name)
    assert str(caught.value) == f"{refusal} {READ_BY_ID}"
    assert sent_urls(release) == [RELEASE_2013]
    assert respx_mock.calls.call_count == 1


type McpCase = tuple[str, dict[str, Any], list[str], Callable[[Any], bool]]
"""A tool's task name, its arguments, the downloads it replays beside page 0 and release
796099, and a check of its answer."""

MCP_CASES: list[McpCase] = [
    (
        "list_releases",
        {"since": "2026-01-01"},
        [],
        lambda payload: (
            len(payload["data"]) == 10
            and payload["data"][0]["id"] == "796099"
            and payload["meta"]["total"] == 703
            and payload["meta"]["request"] == {"since": "2026-01-01"}
        ),
    ),
    (
        "get_data",
        {"year": 2026, "month": 10, "commodity": "TOTAL RICE"},
        ["wasde1026_xml_sr14", "wasde1026_xls"],
        lambda payload: (
            len(payload["data"]) == 60
            and payload["data"][0]["commodity_source"] == "xls"
            and payload["data"][0]["value_number"] == 2.92
            and payload["meta"]["vintage"] == "796099"
            and payload["meta"]["published_at"] == "2026-10-09T12:00:00"
        ),
    ),
    (
        "list_tables",
        {"year": 2026, "month": 10, "search": "wheat"},
        ["wasde1026_xml_sr11_sr24"],
        lambda payload: (
            [row["table_label"] for row in payload["data"]]
            == ["U.S. Wheat Supply and Use", "U.S. Wheat by Class: Supply and Use"]
        ),
    ),
    (
        "list_commodities",
        {"year": 2026, "month": 10},
        ["wasde1026_xml_sr14", "wasde1026_xls"],
        lambda payload: (
            [row["commodity"] for row in payload["data"]]
            == ["TOTAL RICE", "LONG-GRAIN RICE", "MEDIUM & SHORT-GRAIN RICE"]
        ),
    ),
    (
        "list_regions",
        {"year": 2026, "month": 10, "search": "thailand"},
        ["wasde1026_xml_sr11_sr24"],
        lambda payload: {row["region_label"] for row in payload["data"]} == {"Thailand"},
    ),
    (
        "list_attributes",
        {"year": 2026, "month": 10, "search": "ending stocks"},
        ["wasde1026_xml_sr11_sr24"],
        lambda payload: (
            [row["attribute_label"] for row in payload["data"]]
            == ["Ending Stocks", "Ending Stocks, Total", "Ending Stocks"]
            and payload["data"][2]["attribute"] == "Ending\r\nStocks"
        ),
    ),
    (
        "get_report_text",
        {"year": 2026, "month": 10},
        ["wasde1026_xls"],
        lambda payload: (
            payload["data"] == [row.text for row in parse_wasde_xls(XLS_SAMPLE)]
            and payload["meta"]["endpoint"] == "wasde1026.xls"
            and payload["meta"]["vintage"] == "796099"
        ),
    ),
]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("task", "arguments", "downloads", "check"), MCP_CASES, ids=[case[0] for case in MCP_CASES]
)
async def test_every_tool_end_to_end(
    replay_fixture: ReplayFixture,
    task: str,
    arguments: dict[str, Any],
    downloads: list[str],
    check: Callable[[Any], bool],
) -> None:
    route, after_it, *_ = replay_october(replay_fixture, *downloads)
    payload = await mcp_call(server, f"usda_wasde_{task}", arguments)
    assert payload["meta"]["source"] == SOURCE
    assert check(payload), payload["meta"]
    assert (sent_urls(route), sent_urls(after_it)) == ([PAGE_0], [PAGE_1])


def test_every_task_is_tested_through_the_mcp_server() -> None:
    assert {case[0] for case in MCP_CASES} == set(tasks.__all__)


@pytest.mark.anyio
async def test_a_release_and_a_file_are_named_through_the_mcp_server(
    replay_fixture: ReplayFixture, respx_mock: respx.MockRouter
) -> None:
    """``release_id`` and ``name`` reach the tool: the original of August 2013, no page read."""
    replay_fixture("release_find_by_id", "95621")
    original_of_august_2013(replay_fixture)
    arguments = {"year": 2013, "month": 8, "release_id": 95621, "name": "ORIGwasde-08-12-2013.xml"}
    payload = await mcp_call(server, "usda_wasde_get_data", arguments)
    assert payload["meta"]["endpoint"] == "ORIGwasde-08-12-2013.xml"
    assert payload["meta"]["request"]["url"] == ORIGINAL_2013
    assert respx_mock.calls.call_count == 2


@pytest.mark.anyio
async def test_a_refusal_reaches_the_agent_as_text(respx_mock: respx.MockRouter) -> None:
    text = await mcp_call_text(server, "usda_wasde_get_data", {"year": 2009, "month": 5})
    assert text.startswith("error: InvalidRequestError: 2009-05 is before July 2010")
    assert respx_mock.calls.call_count == 0


def test_the_package_reads_no_variable() -> None:
    """``ENV_VARS``, the list a host reads beside ``SOURCE``, is empty: the API is keyless,
    and the package declares no key's variable (``API_KEY_ENV``) beside it."""
    assert _client.ENV_VARS == ()
    assert not hasattr(_client, "API_KEY_ENV")


def test_the_package_holds_no_client() -> None:
    """``_client.py`` holds what the package contract reads, ``SOURCE`` and ``ENV_VARS``, and no
    client: every request of the tasks and of the scripts goes through xippios-usda-esmis's
    tasks, whose limiter alone paces ESMIS (conventions §6; sdk-core ADR-0033, decision 1)."""
    assert _client.__all__ == ["ENV_VARS", "SOURCE"]
    assert not {"client", "config", "BASE_URL", "RATE_LIMIT"} & set(vars(_client))


def test_the_server_s_instructions_stand_in_the_tasks_module() -> None:
    """``mcp.py`` holds no line of the source: core reads ``MCP_INSTRUCTIONS`` from here."""
    assert wasde_mcp.build().instructions == tasks.MCP_INSTRUCTIONS
    assert tasks.MCP_INSTRUCTIONS.startswith("USDA WAOB World Agricultural Supply and Demand")
    assert not hasattr(wasde_mcp, "INSTRUCTIONS")


def test_the_package_holds_no_empty_errors_module() -> None:
    """The package refuses with core's errors, so the scaffold's stub leaves."""
    assert importlib.util.find_spec("xippios.usda.wasde.errors") is None


SAMPLED = [
    ("wasde1026_xml", SAMPLE),
    ("wasde1026_xml_sr11_sr24", SR11_SR24),
    ("wasde1026_xml_sr14", SR14),
    ("wasde1026_xls", XLS_SAMPLE),
    ("wasde1026_xls_us_pages", US_SAMPLE),
]
"""The download fixtures whose body is a sample of the file, with that sample."""


@pytest.mark.parametrize(("case", "sample"), SAMPLED, ids=[case for case, _ in SAMPLED])
def test_a_download_fixture_carries_its_sample_marked_sample(case: str, sample: Path) -> None:
    """The body is the sample the parser tests read, marked ``sample``, never ``truncated``."""
    response = load_fixture(FIXTURES / "download_release_file" / f"{case}.json").response
    assert (response.sample, response.truncated) == (True, False)
    assert response.content == sample.read_bytes()
    assert response.original_bytes is not None
    assert response.original_bytes > len(response.content)


def test_the_pdf_download_fixture_is_the_whole_file() -> None:
    response = load_fixture(
        FIXTURES / "download_release_file" / "wasde-07-09-2010_pdf.json"
    ).response
    assert (response.sample, response.truncated) == (False, False)
    assert response.content == PDF_SAMPLE.read_bytes()
