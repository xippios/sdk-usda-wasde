"""``scripts/cut_sample.py``'s download and its fixture, offline.

Nothing here reaches upstream: the download replays release 796099's recorded entry and
the recorded download of its XML, and the script's fixture step takes the response a run
downloaded, here one made in the test, and writes under ``tmp_path``, never under
``tests/fixtures/``. A sample that is not the whole file becomes the body, marked
``sample`` with the whole file's size and sha256, and core's ``write_fixture`` writes it
(sdk-core ADR-0020, amendment 2026-11-18, point a; sdk-core ADR-0042, decision 4). A cut
of each table's first groups is tested on small files written in the test and on October
2026's sample of pages 8, 35 and 36.
"""

import ast
import base64
import hashlib
import importlib.util
from pathlib import Path
from types import ModuleType

import httpx
import pytest
import respx
from xippios.core import sync
from xippios.core.testing import ReplayFixture, fixture_text, load_fixture, sent_urls

from xippios.usda.wasde import _client
from xippios.usda.wasde.parse import parse_wasde_xml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "cut_sample.py"
URL = "https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml"
RELEASE = "https://esmis.nal.usda.gov/api/v1/release/findById/796099"
SAMPLE = ROOT / "tests" / "fixtures" / "files" / "wasde_xml" / "sr08_sr35_sr36.xml"
HEAD = b'<?xml version="1.0"?>\n<Report Name="wasde">\n'
WHOLE = HEAD + b"  <sr08></sr08>\n  <sr09></sr09>\n</Report>\n"
CUT = HEAD + b"  <sr08></sr08>\n</Report>\n"
KEPT_URL = "https://esmis.nal.usda.gov/sites/default/release-files/1/wasde-10-10-2014.xml"
FETCHED = "2026-11-27T07:53:28Z"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("cut_sample", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


script = load_script()


def downloaded(content: bytes, url: str = URL) -> httpx.Response:
    """The response of a download, as the script's one GET receives it.

    The response built here is an input of the test, not an answer from ESMIS: the fixture
    step takes it alone, and no route serves it.
    """
    return httpx.Response(
        200,
        content=content,
        headers={"content-type": "application/xml"},
        request=httpx.Request("GET", url),
    )


def test_a_sample_body_is_marked_sample(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(script, "FIXTURES", tmp_path)
    path = script.write_download_fixture(downloaded(WHOLE), CUT, "wasde1026_xml", binary=False)
    assert path == tmp_path / "download_release_file" / "wasde1026_xml.json"
    fixture = load_fixture(path)
    response = fixture.response
    assert (response.sample, response.truncated) == (True, False)
    assert response.content == CUT
    assert response.original_bytes == len(WHOLE)
    assert response.sha256 == hashlib.sha256(WHOLE).hexdigest()
    assert fixture.request.url == URL
    assert path.read_text(encoding="utf-8") == fixture_text(fixture), "written as core writes"


def test_a_binary_sample_is_stored_base64(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(script, "FIXTURES", tmp_path)
    whole, cut = b"\xd0\xcf\x11\xe0 whole workbook", b"\xd0\xcf\x11\xe0 copy"
    path = script.write_download_fixture(downloaded(whole), cut, "wasde1026_xls", binary=True)
    response = load_fixture(path).response
    assert (response.sample, response.body_base64) == (True, True)
    assert response.body == base64.b64encode(cut).decode("ascii")
    assert (response.original_bytes, response.sha256) == (
        len(whole),
        hashlib.sha256(whole).hexdigest(),
    )


def test_the_whole_file_is_the_exchange_as_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(script, "FIXTURES", tmp_path)
    path = script.write_download_fixture(downloaded(WHOLE), WHOLE, "whole", binary=False)
    response = load_fixture(path).response
    assert (response.sample, response.truncated) == (False, False)
    assert (response.original_bytes, response.sha256) == (None, None)
    assert response.content == WHOLE


def test_a_fixture_over_the_cap_is_refused_and_nothing_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(script, "FIXTURES", tmp_path)
    monkeypatch.setattr(script, "CAP", 512)
    with pytest.raises(SystemExit, match="over 256 KiB"):
        script.write_download_fixture(downloaded(WHOLE * 20), WHOLE * 10, "big", binary=False)
    assert list(tmp_path.iterdir()) == []


def test_a_cut_downloads_through_esmis_s_download_task(replay_fixture: ReplayFixture) -> None:
    """A run that records no fixture reads the release and its file by xippios-usda-esmis's
    ``download_release_file``, through esmis's client, never this package's (conventions
    §2; sdk-core ADR-0021), and keeps no exchange."""
    release = replay_fixture("release_find_by_id", "796099")
    download = replay_fixture("download_release_file", "wasde1026_xml")
    fetched = sync(script.fetch)(796099, "xml", None, record=False)
    assert fetched.url == URL
    assert fetched.content == SAMPLE.read_bytes(), "the recorded body, here the sample"
    assert fetched.response is None
    assert fetched.fetched.microsecond == 0
    assert download.calls.last.request.headers["user-agent"] != _client.config.user_agent
    assert (sent_urls(release), sent_urls(download)) == ([RELEASE], [URL])


def test_a_recording_reads_the_release_and_sends_its_file_once(
    replay_fixture: ReplayFixture,
) -> None:
    """A run that records the fixture: esmis's ``get_release`` finds the file, and core's
    ``send_once`` sends its GET once through this package's client, whose exchange the
    fixture records (https://github.com/xippios/sdk-usda-wasde/issues/29)."""
    release = replay_fixture("release_find_by_id", "796099")
    download = replay_fixture("download_release_file", "wasde1026_xml")
    fetched = sync(script.fetch)(796099, "xml", "wasde1026.xml", record=True)
    assert fetched.url == URL
    assert fetched.response is not None
    assert fetched.content == fetched.response.content == SAMPLE.read_bytes()
    assert fetched.response.request.headers["user-agent"] == _client.config.user_agent
    assert (sent_urls(release), sent_urls(download)) == ([RELEASE], [URL])


@pytest.mark.parametrize("record", [False, True])
def test_a_file_is_chosen_by_its_name_and_never_by_its_format_alone(
    replay_fixture: ReplayFixture, *, record: bool
) -> None:
    """A release may list several files of a format, as August 2013's does, so a run names
    the one it reads, and a name that the release lacks is refused with the files it has,
    after the release was read and before a file is requested."""
    release = replay_fixture("release_find_by_id", "796099")
    with pytest.raises(SystemExit, match=r"ORIGwasde1026\.xml.*wasde1026\.xml"):
        sync(script.fetch)(796099, "xml", "ORIGwasde1026.xml", record=record)
    assert sent_urls(release) == [RELEASE]


def kept_file(directory: Path, content: bytes = WHOLE) -> list[str]:
    """The arguments that name a file downloaded before: its path, URL, time and sha256.

    The file written here is an input of the test, not an answer from ESMIS.
    """
    path = directory / "kept.xml"
    path.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    return ["--file", str(path), "--url", KEPT_URL, "--fetched", FETCHED, "--sha256", digest]


def test_a_file_on_disk_is_cut_without_a_request(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    respx_mock: respx.MockRouter,
) -> None:
    """The sample is named after its month and its pages, and its row gives the URL, the
    sha256 and the time that were recorded when the file was downloaded."""
    monkeypatch.setattr(script, "FILES", tmp_path / "files")
    kept = kept_file(tmp_path)
    argv = ["--release", "95607", *kept, "--keep", "sr08", "--prefix", "2014_10"]
    assert script.main(argv) == 0
    assert (tmp_path / "files" / "wasde_xml" / "2014_10_sr08.xml").read_bytes() == CUT
    digest = hashlib.sha256(WHOLE).hexdigest()
    assert capsys.readouterr().out == (
        f"| `wasde_xml/2014_10_sr08.xml` | 95607 | {KEPT_URL} | {len(WHOLE)} | {digest} | sr08 "
        f"| {FETCHED} |\n"
    )
    assert respx_mock.calls.call_count == 0


def test_a_file_on_disk_that_is_not_the_recorded_one_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(script, "FILES", tmp_path / "files")
    kept = kept_file(tmp_path)
    (tmp_path / "kept.xml").write_bytes(CUT)
    with pytest.raises(SystemExit, match="nothing written"):
        script.main(["--release", "95607", *kept, "--keep", "sr08"])
    assert not (tmp_path / "files").exists()


@pytest.mark.parametrize(
    ("leave_out", "add"),
    [
        (["--url", KEPT_URL], []),
        (["--fetched", FETCHED], []),
        (["--sha256"], []),
        ([], ["--fixture", "sr08"]),
        ([], ["--name", "wasde-10-10-2014.xml"]),
    ],
    ids=["no url", "no time", "no sha256", "a fixture", "a name"],
)
def test_a_file_on_disk_needs_its_provenance_and_records_no_exchange(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    leave_out: list[str],
    add: list[str],
) -> None:
    monkeypatch.setattr(script, "FILES", tmp_path / "files")
    kept = kept_file(tmp_path)
    if leave_out:
        position = kept.index(leave_out[0])
        del kept[position : position + 2]
    with pytest.raises(SystemExit) as caught:
        script.main(["--release", "95607", *kept, "--keep", "sr08", *add])
    assert caught.value.code == 2, "argparse refuses the arguments"
    assert "--file" in capsys.readouterr().err
    assert not (tmp_path / "files").exists()


def test_a_cut_of_the_first_form_keeps_its_root_as_printed() -> None:
    """July 2010's file writes its root in a namespace and its name as ``name``.

    The text cut here is an input of the test, not an answer from ESMIS.
    """
    head = b'<?xml version="1.0"?>\n<Report xsi:schemaLocation="u" name="wasde" xmlns:xsi="x">'
    content = head + b'\n  <sr08><Report name="sr08" /></sr08>\n  <sr09></sr09>\n</Report>'
    sample = script.cut(content, ["sr09"])
    assert sample.content == head + b"\n  <sr09></sr09>\n</Report>"


def test_a_downloaded_file_is_saved_whole_before_it_is_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replay_fixture: ReplayFixture
) -> None:
    """A run sends its file's request once, so the file is on disk before a cut can fail."""
    monkeypatch.setattr(script, "FILES", tmp_path / "files")
    replay_fixture("release_find_by_id", "796099")
    replay_fixture("download_release_file", "wasde1026_xml")
    saved = tmp_path / "saved" / "wasde1026.xml"
    argv = ["--release", "796099", "--keep", "sr99", "--save", str(saved)]
    with pytest.raises(SystemExit, match="the file holds no page"):
        script.main(argv)
    assert saved.read_bytes() == SAMPLE.read_bytes()
    assert not (tmp_path / "files").exists()


def test_the_script_imports_nothing_private_of_its_dependency() -> None:
    """The tasks and models of xippios-usda-esmis, never its ``_client`` or ``api``."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = {
        node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module
    } | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    esmis = {name for name in imported if name.startswith("xippios.usda.esmis")}
    assert esmis == {"xippios.usda.esmis"}, esmis


def region(name: str, values: tuple[str, ...]) -> bytes:
    """One region's group of a world table, as the indented files write it, with the row
    labels it nests in a collection of its own.

    The text built here is an input of the test, not an answer from ESMIS.
    """
    rows = b"".join(
        b'\n              <m1_attribute_group attribute1="Row %d"><Cell cell_value1="%s" />'
        b"</m1_attribute_group>" % (row, value.encode())
        for row, value in enumerate(values, 1)
    )
    return (
        b'\n          <m1_region_group region1="%s">\n            <m1_attribute_group_Collection>'
        b"%s\n            </m1_attribute_group_Collection>\n          </m1_region_group>"
        % (name.encode(), rows)
    )


def grouped(*regions: bytes) -> bytes:
    """A file of one world page whose one table holds ``regions``, as the indented files write
    it.

    The text built here is an input of the test, not an answer from ESMIS.
    """
    return (
        HEAD + b'  <sr18>\n    <Report Name="sr18" Report_Month="December 2024" '
        b'page_title=" WASDE - 655 - 18" sub_report_title="World Wheat Supply and Use" '
        b'sub_report_subtitle="(Million Metric Tons)">\n      <matrix1 region_header1="2022/23">\n'
        b"        <m1_region_group_Collection>"
        + b"".join(regions)
        + b"\n        </m1_region_group_Collection>\n      </matrix1>\n    </Report>\n  </sr18>\n"
        b"</Report>\n"
    )


WORLD = region("World", ("1", "2", "3"))
CHINA = region("World Less China", ("4", "5", "6"))
INDIA = region("India", ("7", "8", "9"))
"""Three regions of three rows each: a table's groups, each holding a collection of its own."""


def test_a_table_keeps_its_first_groups_as_the_file_writes_them() -> None:
    """Each report item's collection keeps its first groups, byte for byte, each with what it
    nests, and loses the others with the bytes before each; a collection inside a group stays
    whole, and one with no more groups than asked for stays as it is."""
    assert script.first_groups(grouped(WORLD, CHINA, INDIA), 2) == grouped(WORLD, CHINA)
    assert script.first_groups(grouped(WORLD, CHINA, INDIA), 1) == grouped(WORLD)
    assert script.first_groups(grouped(WORLD, CHINA), 2) == grouped(WORLD, CHINA)


def test_a_file_on_one_line_keeps_its_first_groups() -> None:
    """Most files stand on one line, with no byte between two elements
    (``docs/upstream/OBSERVED.md``, "Line layout").

    The text built here is an input of the test, not an answer from ESMIS.
    """

    def one_line(text: bytes) -> bytes:
        return b"".join(line.strip() for line in text.splitlines())

    whole, kept = one_line(grouped(WORLD, CHINA, INDIA)), one_line(grouped(WORLD))
    assert script.first_groups(whole, 1) == kept


def test_a_sample_cut_to_its_first_group_reads_as_its_own_first_records(tmp_path: Path) -> None:
    """October 2026's sample of pages 8, 35 and 36, indented, cut to each table's first group:
    every record it gives is the sample's own, in the sample's order, and every page stays.

    The file written here is an input of the test, not an answer from ESMIS.
    """
    path = tmp_path / "cut.xml"
    path.write_bytes(script.first_groups(SAMPLE.read_bytes(), 1))
    whole, cut = parse_wasde_xml(SAMPLE), parse_wasde_xml(path)
    assert 0 < len(cut) < len(whole)
    rest = iter(whole)
    assert all(any(record == other for other in rest) for record in cut), "the sample's own"
    assert {r.page_title for r in cut} == {r.page_title for r in whole}


def test_a_file_on_disk_is_cut_to_its_tables_first_groups(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    respx_mock: respx.MockRouter,
) -> None:
    """``--groups`` cuts each table of the pages kept to its first groups, and the sample's
    name and its row say how many."""
    monkeypatch.setattr(script, "FILES", tmp_path / "files")
    whole = grouped(WORLD, CHINA, INDIA)
    kept = kept_file(tmp_path, whole)
    argv = ["--release", "95483", *kept, "--keep", "sr18", "--groups", "2", "--prefix", "2024_12"]
    assert script.main(argv) == 0
    written = tmp_path / "files" / "wasde_xml" / "2024_12_sr18_first2.xml"
    assert written.read_bytes() == grouped(WORLD, CHINA)
    digest = hashlib.sha256(whole).hexdigest()
    assert capsys.readouterr().out == (
        f"| `wasde_xml/2024_12_sr18_first2.xml` | 95483 | {KEPT_URL} | {len(whole)} | {digest} "
        f"| sr18, each table's first 2 groups | {FETCHED} |\n"
    )
    assert respx_mock.calls.call_count == 0


@pytest.mark.parametrize(
    "regions",
    [(CHINA, INDIA), (CHINA, WORLD)],
    ids=["the later regions", "the first two reordered"],
)
def test_a_cut_that_is_not_each_table_s_first_groups_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, regions: tuple[bytes, ...]
) -> None:
    """The script reads the cut and the pages it was cut from, and writes nothing where the
    cut's records are not those of each table's first groups, in their order: here a cut that
    keeps the second and third regions of three, each record one of the pages' own in their
    order, and one that keeps the first two regions, the second before the first."""
    monkeypatch.setattr(script, "FILES", tmp_path / "files")
    monkeypatch.setattr(script, "first_groups", lambda content, groups: grouped(*regions))
    kept = kept_file(tmp_path, grouped(WORLD, CHINA, INDIA))
    with pytest.raises(SystemExit, match="nothing written"):
        script.main(["--release", "95483", *kept, "--keep", "sr18", "--groups", "2"])
    assert not (tmp_path / "files").exists()


def test_a_cut_whose_records_are_not_the_pages_own_in_their_order_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Where the tree's cut gives the cut's records too, the script still writes nothing unless
    each of them is one of the pages' own in their order: here both cuts keep the first two
    regions, the second before the first."""
    monkeypatch.setattr(script, "FILES", tmp_path / "files")
    reordered = grouped(CHINA, WORLD)
    monkeypatch.setattr(script, "first_groups", lambda content, groups: reordered)
    monkeypatch.setattr(script, "tables_first_groups", lambda content, groups: reordered)
    kept = kept_file(tmp_path, grouped(WORLD, CHINA, INDIA))
    with pytest.raises(SystemExit, match="nothing written"):
        script.main(["--release", "95483", *kept, "--keep", "sr18", "--groups", "2"])
    assert not (tmp_path / "files").exists()


@pytest.mark.parametrize(
    ("arguments", "refused"),
    [
        (["--format", "xls", "--sheet", "Page 8", "--groups", "2"], "goes with --format xml"),
        (["--keep", "sr18", "--groups", "0"], "keeps 1 group at least"),
    ],
    ids=["an XLS", "no group"],
)
def test_groups_go_with_an_xml_cut_and_keep_one_at_least(
    capsys: pytest.CaptureFixture[str], arguments: list[str], refused: str
) -> None:
    with pytest.raises(SystemExit) as caught:
        script.main(["--release", "95483", *arguments])
    assert caught.value.code == 2, "argparse refuses the arguments"
    assert f"--groups {refused}" in capsys.readouterr().err
