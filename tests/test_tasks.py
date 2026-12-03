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
pages a task asks for of a month's file left to one test and to the live suite, and one of
the XLS (``wasde1026_xls.json``), whose body is the six-sheet sample
``files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls``. The PDF path of
``get_report_text`` replays release 95659 of 2010-07 (``release_find_by_id/95659.json``)
and the download of its PDF, whole (``download_release_file/wasde-07-09-2010_pdf.json``).
Every tool is called end to end through the MCP server.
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
from xippios.core import InvalidRequestError, NotFoundError, RetryPolicy, ValidationError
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

from xippios.usda.wasde import _client, tasks
from xippios.usda.wasde import mcp as wasde_mcp
from xippios.usda.wasde._client import SOURCE
from xippios.usda.wasde.mcp import server
from xippios.usda.wasde.models import Release, WasdeCommodity, WasdeRegion, WasdeTable
from xippios.usda.wasde.parse import (
    parse_wasde_pdf,
    parse_wasde_xls,
    parse_wasde_xml,
    read_block_titles,
    wasde_xml,
)
from xippios.usda.wasde.parse.wasde_xml import label

FIXTURES = Path(__file__).parent / "fixtures"
FILES = FIXTURES / "files"
SAMPLE = FILES / "wasde_xml" / "sr08_sr35_sr36.xml"
SR11_SR24 = FILES / "wasde_xml" / "sr11_sr24.xml"
SR14 = FILES / "wasde_xml" / "sr14.xml"
XLS_SAMPLE = FILES / "wasde_xls" / "wasde_text_page_8_page_12_page_13_page_14_page_15.xls"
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


def test_the_package_answers_six_tasks_and_no_bulk_one() -> None:
    assert tasks.__all__ == [
        "get_data",
        "get_report_text",
        "list_commodities",
        "list_regions",
        "list_releases",
        "list_tables",
    ]
    assert not tasks.BULK_TASKS
    assert set(tasks.MCP_CAPS) == {"get_data"}, "get_data's cap alone; the rest keep core's"


def test_the_tasks_take_year_and_month_first_and_the_rest_by_keyword() -> None:
    """https://github.com/xippios/sdk-usda-esr/issues/60, part 1."""

    def arguments(name: str) -> str:
        signature = inspect.signature(getattr(tasks, name))
        return str(signature.replace(return_annotation=inspect.Signature.empty))

    lists = "(year: int, month: int, *, search: str | None = None)"
    assert {name: arguments(name) for name in tasks.__all__} == {
        "get_data": "(year: int, month: int, *, commodity: str | None = None, "
        "region: str | None = None, table: str | None = None)",
        "get_report_text": "(year: int, month: int)",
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
    "get_report_text": 3,
}
"""The requests a month's task sends beside its walk: the release and each file it can read."""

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
    most = esmis.WALK_PAGES + MOST_BESIDE_THE_WALK[name]
    assert f"at most {esmis.WALK_PAGES}," in description
    assert f": {most} at most, {most * ATTEMPTS} with {ATTEMPTS} attempts each." in description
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
    """Page 14's record says ``xls`` where the replay serves the XLS sample."""
    *_, release, download, xls = replay_october(
        replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls"
    )
    result = tasks.get_data(2026, 10)
    titles = read_block_titles(XLS_SAMPLE)
    assert result.data == parse_wasde_xml(SR14, block_titles=titles)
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
    assert "xls_url" not in result.meta.request
    assert sent_urls(release) == [RELEASE], "the XML's; esmis's cache answers the XLS's"
    assert sent_urls(download) == [XML]


@pytest.mark.parametrize("titles", [{14: ["ONE", "TWO"]}, {}], ids=["another-count", "none"])
def test_an_xls_whose_titles_are_not_read_names_no_xls_url(
    replay_fixture: ReplayFixture, monkeypatch: pytest.MonkeyPatch, titles: dict[int, list[str]]
) -> None:
    """Every record says ``layout``, and the answer names no ``xls_url``: no record read it.

    Each answer of ``read_block_titles`` here is an input of the test, not an answer from ESMIS.
    """
    monkeypatch.setattr(tasks, "read_block_titles", lambda path: titles)
    *_, xls = replay_october(replay_fixture, "wasde1026_xml_sr14", "wasde1026_xls")
    result = tasks.get_data(2026, 10)
    assert {record.commodity_source for record in result.data} == {"layout"}
    assert "xls_url" not in result.meta.request
    assert sent_urls(xls) == [XLS], "the XLS was downloaded and could not be read"


@pytest.mark.parametrize(
    ("filters", "count", "xls_read"),
    [
        ({"table": RICE}, 148, True),
        ({"commodity": "LONG-GRAIN RICE"}, 40, True),
        ({"region": "U.S."}, 148, True),
        ({"table": "World Wheat Supply and Use"}, 0, False),
        ({"commodity": "Long-Grain Rice"}, 0, True),
    ],
)
def test_get_data_s_filters_compare_the_labels(
    replay_fixture: ReplayFixture, filters: dict[str, str], count: int, xls_read: bool
) -> None:
    """Equality with the record's ``_label``, after the fetch; a filter nothing matches is []."""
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
    titles read, as ``get_data`` reads a month and its ``table`` keeps one table."""
    titles = read_block_titles(XLS_SAMPLE)
    tables: dict[str, list[Any]] = {}
    for sample in sorted((FILES / "wasde_xml").glob("sr*.xml")):
        for record in parse_wasde_xml(sample, block_titles=titles):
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
    "2020-10": (588, 525_895),
    "2022-09": (588, 526_714),
    "2024-12": (588, 524_800),
    "2025-05": (588, 521_162),
}
"""``World Cotton Supply and Use`` in four of the files that ``docs/upstream/OBSERVED.md``
records as read whole ("Older and revised files"), 2022-09's the largest of them all, by its
records and their bytes as ``compact_bytes`` counts them, measured offline on those files with
the XLS sample's block titles, as ``sample_tables`` reads the samples: the largest table of
each month, of 34, and until December 2018 of 560 records. The files are not committed, so the
measure stands here as it was read."""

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
        "_label",
        "usda_wasde_list_tables",
        "usda_wasde_list_commodities",
        "usda_wasde_list_regions",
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
    months read whole, at most 526,714 bytes, which 655,360 bytes hold with its ``meta`` and
    more than a fifth to spare (sdk-core ADR-0038, decision 4)."""
    cap = tasks.MCP_CAPS["get_data"]
    records, size = WHOLE_MONTHS[month]
    assert records <= cap.max_rows
    assert size + ENVELOPE <= cap.max_bytes
    assert max(size for _, size in WHOLE_MONTHS.values()) * 6 // 5 <= cap.max_bytes


def test_get_data_s_cap_holds_every_table_of_the_samples_whole() -> None:
    """The samples' measure, beside the whole months': every table of the nine samples of
    October 2026, pages 8, 9, 11 to 17, 24, 31, 32 and 34 to 37, by its records and their
    bytes. The largest by bytes is page 35's, 252 records of 333,403 bytes, as in the whole
    months, and the longest ``U.S. Meats Supply and Use``, 280 records; each comes whole."""
    cap = tasks.MCP_CAPS["get_data"]
    tables = sample_tables()
    sizes = {table: (len(records), compact_bytes(records)) for table, records in tables.items()}
    largest = max(sizes, key=lambda table: sizes[table][1])
    longest = max(sizes, key=lambda table: sizes[table][0])
    assert (len(tables), sum(count for count, _ in sizes.values())) == (20, 2649)
    assert (largest, sizes[largest]) == (LARGEST_TABLE, (252, 333_403)), "as the docstring says"
    assert (longest, sizes[longest][0]) == ("U.S. Meats Supply and Use", 280)
    for table, records in tables.items():
        assert "note" not in json.loads(cap_result(records, cap)), f"{table} comes whole"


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
    "task", [tasks.get_data, tasks.list_tables, tasks.list_commodities, tasks.list_regions]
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
    tasks.get_report_text,
]
"""The five tasks that read one month's report."""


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
async def test_a_refusal_reaches_the_agent_as_text(respx_mock: respx.MockRouter) -> None:
    text = await mcp_call_text(server, "usda_wasde_get_data", {"year": 2009, "month": 5})
    assert text.startswith("error: InvalidRequestError: 2009-05 is before July 2010")
    assert respx_mock.calls.call_count == 0


def test_the_package_reads_no_variable() -> None:
    """``ENV_VARS``, the list a host reads beside ``SOURCE``, is empty: the API is keyless,
    and the package declares no key's variable (``API_KEY_ENV``) beside it."""
    assert _client.ENV_VARS == ()
    assert not hasattr(_client, "API_KEY_ENV")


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
