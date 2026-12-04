"""``scripts/probe_releases.py`` offline: its limit, its bisection, its run and its reading.

The script reads the WASDE files that tell in which month the XML's form changed
(https://github.com/xippios/sdk-usda-wasde/issues/19); these tests send nothing upstream: the
run is answered from memory, from a list of releases invented in the test and the samples of
the four forms.
"""

import ast
import asyncio
import hashlib
import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path
from types import ModuleType

import httpx
import pytest
import respx
from xippios.core import RetryPolicy
from xippios.core.testing import load_fixture
from xippios.usda.esmis import __version__ as esmis_version
from xippios.usda.esmis.models import Release, ReleaseResults

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "probe_releases.py"
FIXTURES = ROOT / "tests" / "fixtures"
SAMPLES = FIXTURES / "files" / "wasde_xml"
FIRST = SAMPLES / "2010_07_sr18_sr35_sr36_sr37.xml"
SECOND = SAMPLES / "2011_04_sr35_sr36_sr37.xml"
THIRD = SAMPLES / "2014_10_sr18_sr35_sr36_sr37.xml"
ESMIS = "https://esmis.nal.usda.gov"
ESMIS_CLIENT = f"xippios-usda-esmis/{esmis_version} (+https://github.com/xippios)"
"""The User-Agent of xippios-usda-esmis's client, in core's one format (conventions §6)."""


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("probe_releases", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["probe_releases"] = module
    spec.loader.exec_module(module)
    return module


probe = load_script()


def test_a_run_sends_at_most_thirty_eight_requests() -> None:
    """One page of the list, nine files and at most four for each of the two changes, 2 a
    file, and once more each release of November 2019, read by esmis's ``get_release`` before
    esmis's download reads it again: 38, each through xippios-usda-esmis's tasks, with at most
    152 attempts, the 4 of esmis's client each. The run of 2026-12-03 sent 30 requests: its
    code counted 33 of the 35 of the maintainer's count, and esmis's cache answered three
    lookups of July 2013's release."""
    assert len(probe.PROBES) == 9
    requests = 2 * len(probe.PROBES) + len(probe.NOVEMBER_2019) + 2 * 2 * probe.FILES_A_CHANGE
    assert probe.LIMIT == 1 + requests == 38
    assert not hasattr(probe, "SENT_ONCE"), "no request goes by core's recorder"
    assert probe.ATTEMPTS == 38 * 4 == 152
    assert [item.month for item in probe.SPAN_2014] == [
        f"{year}-{month:02d}"
        for year, month in [(2014, 10), (2014, 11), (2014, 12), *((2015, m) for m in range(1, 11))]
    ]


# The bisection, on a list of months invented here.

OLD, BETWEEN, NEW = frozenset({"old"}), frozenset({"between"}), frozenset({"new"})


def bisected(forms: list[frozenset[str]]) -> tuple[list[int], list[tuple[int, int]]]:
    """The positions read between the ends of ``forms``, and the changes found.

    The forms are inputs of the test, not answers from ESMIS.
    """
    asked: list[int] = []

    async def read(position: int) -> frozenset[str]:
        asked.append(position)
        return forms[position]

    found = asyncio.run(probe.bisect(len(forms), (forms[0], forms[-1]), read))
    return asked, probe.changes(found)


@pytest.mark.parametrize("old", range(1, 13))
def test_the_bisection_finds_the_change_among_eleven_months_in_four_files(old: int) -> None:
    """Thirteen months, the ends known: wherever the form changes, at most four files tell the
    last month of the old form and the first of the new one."""
    asked, changes = bisected([OLD] * old + [NEW] * (13 - old))
    assert len(asked) <= probe.FILES_A_CHANGE == 4
    assert changes == [(old - 1, old)]


def test_the_bisection_names_a_third_form_and_the_months_it_left_open() -> None:
    """Two changes need more than four files in the worst case: each is reported as the two
    months read around it, however far apart they are."""
    asked, changes = bisected([OLD] * 5 + [BETWEEN] * 3 + [NEW] * 5)
    assert len(asked) == 4
    assert changes == [(4, 6), (6, 9)], "months 5, 7 and 8 were not read"
    asked, changes = bisected([OLD, NEW])
    assert (asked, changes) == ([], [(0, 1)]), "neighbours: nothing to read"


# The forms of the files, which the samples hold.


def test_the_samples_hold_four_forms() -> None:
    """Each sample of pages 35 to 37 has the form of its month; a file that names one
    attribute otherwise has a form not known, which the line spells out."""
    known = probe.known_forms()
    assert list(known) == ["July 2010", "April 2011", "October 2014", "October 2026"]
    assert [probe.form_of(path) for path in (FIRST, SECOND, THIRD)] == list(known.values())[:3]
    assert len(set(known.values())) == 4
    changed = (known["October 2014"] - {"sr35 item page1_notes"}) | {"sr35 item remarks"}
    assert probe.named(changed, known) == (
        "a form not known, nearest to October 2014's: it has ['sr35 item remarks'] and lacks "
        "['sr35 item page1_notes']"
    )
    assert probe.named(known["July 2010"], known) == "the form of July 2010"


# The run, answered from memory.

LAST_OF_THE_FIRST_FORM = (2010, 11)
LAST_OF_THE_SECOND_FORM = (2011, 4)
LAST_OF_THE_THIRD_FORM = (2015, 2)


def month_of(release: int) -> tuple[int, int]:
    """The year and month of a release of the invented list, 95659 being 2010-07."""
    if release <= 95607:
        months = 2014 * 12 + 9 + (95607 - release)
    else:
        months = 2010 * 12 + 6 + (95659 - release)
    return months // 12, months % 12 + 1


def latest_form() -> bytes:
    """October 2026's pages 35 to 37 in one file: page 37's sample added to that of the others."""
    first = (SAMPLES / "sr08_sr35_sr36.xml").read_bytes()
    page = re.search(rb"<sr37>.*</sr37>", (SAMPLES / "sr12_sr37.xml").read_bytes(), re.DOTALL)
    assert page is not None
    end = first.rindex(b"</Report>")
    return first[:end] + page.group(0) + first[end:]


def content_of(release: int, name: str) -> bytes:
    """The sample of the form that the release's month has in the invented list."""
    if name.endswith(".xls"):
        return next((FIXTURES / "files" / "wasde_xls").glob("*.xls")).read_bytes()
    if release in {item.release for item in probe.PROBES}:
        return THIRD.read_bytes()
    month = month_of(release)
    if month <= LAST_OF_THE_FIRST_FORM:
        return FIRST.read_bytes()
    if month <= LAST_OF_THE_SECOND_FORM:
        return SECOND.read_bytes()
    if month <= LAST_OF_THE_THIRD_FORM:
        return THIRD.read_bytes()
    return latest_form()


def release_row(release: int, names: list[str], day: date) -> dict[str, object]:
    """A release as ESMIS lists it: its id, its time and its files' URLs."""
    files = [f"{ESMIS}/sites/default/release-files/{release}/{name}" for name in names]
    return {"id": str(release), "files": files, "release_datetime": f"{day}T12:00:00+0000"}


def release_url(release: int) -> str:
    """The URL of ESMIS's answer for one release."""
    return f"{ESMIS}/api/v1/release/findById/{release}"


class Upstream:
    """ESMIS answered from memory, every request it received in order.

    NOT RECORDED: the list's page 8 and each release's answer are the recorded answers of
    ``release_find_by_identifier/wasde_page1.json`` and ``release_find_by_id/95659.json`` with
    their releases changed, and each file's body is a sample (conventions §10, kind 4).
    """

    def __init__(self, router: respx.MockRouter) -> None:
        self.sent: list[str] = []
        self.fails: str | None = None
        self.status = 404
        self.listed = list(range(95640, 95660))
        router.get(url__startswith=ESMIS).mock(side_effect=self.answer)

    def answer(self, request: httpx.Request) -> httpx.Response:
        """The answer to ``request``: the list, a release or a file (conventions §10, kind 4)."""
        url = str(request.url)
        self.sent.append(url)
        if self.fails and self.fails in url:
            return httpx.Response(self.status, json={"message": ""})
        if "/findByIdentifier/" in url:
            rows = []
            for release in self.listed:
                year, month = month_of(release)
                names = [f"wasde-{month:02d}-09-{year}.{kind}" for kind in ("pdf", "xml")]
                rows.append(release_row(release, names, date(year, month, 9)))
            # A later release of December 2010 that carries a TXT only, as ESMIS lists one.
            rows.append(release_row(99999, ["wasde-12-12-2010.txt"], date(2010, 12, 12)))
            return self.changed("release_find_by_identifier", "wasde_page1", rows)
        if "/findById/" in url:
            release = int(url.rsplit("/", 1)[-1])
            fixed = [item.name for item in probe.PROBES if item.release == release]
            year, month = month_of(release)
            span = [item.name for item in probe.SPAN_2014 if item.release == release]
            names = fixed or span or [f"wasde-{month:02d}-09-{year}.xml"]
            return self.changed(
                "release_find_by_id", "95659", [release_row(release, names, date(year, month, 9))]
            )
        folder, name = url.rsplit("/", 2)[-2:]
        return httpx.Response(200, content=content_of(int(folder), name))

    def changed(self, wrapper: str, case: str, rows: list[dict[str, object]]) -> httpx.Response:
        """The recorded answer with its releases replaced (conventions §10, kind 4)."""
        recorded = load_fixture(FIXTURES / wrapper / f"{case}.json").response
        body = json.loads(recorded.body or "")
        body["results"] = [{**body["results"][0], **row} for row in rows]
        return httpx.Response(200, json=body)


@pytest.fixture
def upstream(respx_mock: respx.MockRouter) -> Upstream:
    return Upstream(respx_mock)


def test_a_run_finds_the_changes_and_keeps_every_answer(
    upstream: Upstream, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The whole run on an invented list: 38 requests at most, each file on disk with its line
    of the manifest, and no fixture. Where a form stands between the two ends, as the run of
    2026-12-03 found one, each change is named with the months that four files left unread."""
    assert probe.main(["--keep", str(tmp_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == (
        "sending at most 38 requests without a key to esmis.nal.usda.gov through "
        "xippios-usda-esmis's tasks, 152 attempts at most with its retries"
    )
    assert len(upstream.sent) <= probe.LIMIT
    assert upstream.sent[0] == f"{ESMIS}/api/v1/release/findByIdentifier/wasde?page=8"
    again = sorted(url for url in set(upstream.sent) if upstream.sent.count(url) > 1)
    assert again == [], "esmis's cache answers each release read again, within 300 seconds"
    assert lines[-3:] == [
        "the form changes between 2010-11 and 2011-01, unread between them: 2010-12",
        "the form changes between 2011-04 and 2011-07, unread between them: 2011-05, 2011-06",
        "the form changes between 2015-02 and 2015-03",
    ]

    manifest = (tmp_path / "manifest.tsv").read_text(encoding="utf-8").splitlines()
    assert len(manifest) == sum("/release-files/" in url for url in upstream.sent)
    for line in manifest:
        month, release, name, url, size, digest, fetched = line.split("\t")
        content = (tmp_path / f"{release}_{name}").read_bytes()
        assert url == f"{ESMIS}/sites/default/release-files/{release}/{name}"
        assert (str(len(content)), hashlib.sha256(content).hexdigest()) == (size, digest)
        assert fetched.endswith("Z")
        assert len(month) == 7
    assert not (tmp_path / "fixtures").exists(), "the run records nothing"


def test_every_request_goes_through_xippios_usda_esmis_s_tasks(
    upstream: Upstream, respx_mock: respx.MockRouter, tmp_path: Path
) -> None:
    """The list's page, each release and each file go through xippios-usda-esmis's tasks and
    its client, whose limiter alone paces ESMIS, and none through a client of this package
    (conventions §2 and §6; sdk-core ADR-0033, decision 1)."""
    assert probe.main(["--keep", str(tmp_path)]) == 0
    agents = {call.request.headers["user-agent"] for call in respx_mock.calls}
    assert agents == {ESMIS_CLIENT}
    assert str(respx_mock.calls[0].request.url).endswith("/findByIdentifier/wasde?page=8")
    assert {release_url(item.release) for item in probe.NOVEMBER_2019} <= set(upstream.sent)


def test_a_run_never_passes_its_limit(
    upstream: Upstream,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The limit is checked before a file's two requests are sent, so the run stops before it
    would pass it, and what came before stays on disk. A release read again, which the limit
    counts, is answered by esmis's cache."""
    monkeypatch.setattr(probe, "LIMIT", 10)
    assert probe.main(["--keep", str(tmp_path)]) == 1
    assert len(upstream.sent) == 7, "one page and three releases of November 2019 with their files"
    assert len((tmp_path / "manifest.tsv").read_text(encoding="utf-8").splitlines()) == 3
    assert "stopped: the limit of 10 requests" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("fails", "sent", "kept"),
    [("findByIdentifier", 1, 0), ("findById/95546", 4, 1), ("95622/ORIG", 11, 5)],
    ids=["the list", "a release read first", "a file of esmis's download"],
)
def test_a_run_stops_at_the_first_request_that_fails(
    upstream: Upstream,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    fails: str,
    sent: int,
    kept: int,
) -> None:
    """Nothing is sent after it, and what came before it is kept (conventions §10, kind 4)."""
    upstream.fails = fails
    assert probe.main(["--keep", str(tmp_path)]) == 1
    assert fails in upstream.sent[-1]
    lines = (tmp_path / "manifest.tsv").read_text(encoding="utf-8").splitlines()
    assert (len(upstream.sent), len(lines)) == (sent, kept)
    assert "stopped: " in capsys.readouterr().out.splitlines()[-1]
    with pytest.raises(SystemExit, match="holds a run already; nothing was sent"):
        probe.main(["--keep", str(tmp_path)])
    assert len(upstream.sent) == sent, "a run that stopped is not sent again"


@pytest.mark.parametrize("fails", ["findById/95545", "95622/R1"], ids=["a release", "a file"])
def test_each_request_is_tried_again_by_esmis_s_client(
    upstream: Upstream, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fails: str
) -> None:
    """A 503 ends the run after the fourth attempt of esmis's client, which ``ATTEMPTS``
    counts for every request (conventions §10, kind 4)."""

    def at_once(policy: RetryPolicy, attempt: int, *, retry_after: float | None = None) -> object:
        return None if attempt >= policy.max_attempts else 0.0

    monkeypatch.setattr(RetryPolicy, "delay", at_once)
    upstream.fails, upstream.status = fails, 503
    assert probe.main(["--keep", str(tmp_path)]) == 1
    assert sum(fails in url for url in upstream.sent) == 4
    assert fails in upstream.sent[-1]


def test_a_fault_of_the_reader_does_not_end_the_run(
    upstream: Upstream,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A run is sent once, so an error that the readers never mean to raise is a line too."""

    def faulty(path: Path) -> list[str]:
        raise IndexError("a fault of the reader")

    monkeypatch.setattr(probe, "read_block_titles", faulty)
    assert probe.main(["--keep", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "ORIGwasde-07-11-2013.xls: failed: IndexError('a fault of the reader')" in out
    assert "the form changes between 2015-02 and 2015-03" in out


def test_a_page_without_both_ends_leaves_that_change_open(
    upstream: Upstream, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The list moves with each release: where page 8 does not hold July 2010 and July 2011,
    the run reads no file between them, says so and reads all the others."""
    upstream.listed = list(range(95640, 95655))
    assert probe.main(["--keep", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "page 8 of the list does not hold 2010-07 and 2011-07" in out
    assert "the form changes between 2015-02 and 2015-03" in out


# What the run of 2026-12-03 recorded.


def recorded_releases(wrapper: str, case: str) -> list[Release]:
    """The releases of a recorded answer of ESMIS."""
    answer = load_fixture(FIXTURES / wrapper / f"{case}.json").response
    return list(ReleaseResults.model_validate_json(answer.body or "").results)


def test_page_8_holds_each_month_of_the_first_span() -> None:
    """Thirteen months from July 2010 on: December 2010 is its release of the 10th, since that
    of the 15th carries a TXT alone."""
    listed = recorded_releases("release_find_by_identifier", "wasde_page8")
    span = probe.months_listed(listed, "2010-07", "2011-07")
    assert [item.month for item in span] == [
        *(f"2010-{month:02d}" for month in range(7, 13)),
        *(f"2011-{month:02d}" for month in range(1, 8)),
    ]
    assert span[5] == probe.Probe(95654, "2010-12", "wasde-12-10-2010.xml")


def test_the_three_releases_of_november_2019_differ_in_their_id_alone() -> None:
    """One time and one set of names: only an id tells one of them."""
    releases = [
        release
        for item in probe.NOVEMBER_2019
        for release in recorded_releases("release_find_by_id", str(item.release))
    ]
    assert [release.id for release in releases] == ["95545", "95546", "95544"]
    assert {str(release.release_datetime) for release in releases} == {"2019-11-08 12:00:00+00:00"}
    for release in releases:
        assert sorted(file.name for file in release.release_files()) == [
            "latest.pdf",
            "latest.txt",
            "latest.xls",
            "latest.xml",
        ]


def test_kept_files_are_read_again_without_a_request(
    upstream: Upstream, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--from`` reads the files of the manifest as the run read them.

    The bytes written here are an input of the test, not an answer from ESMIS.
    """
    rows = {
        ("2010-07", "95659", "wasde-07-09-2010.xml"): FIRST.read_bytes(),
        ("2010-07", "95659", "wasde-07-09-2010.xls"): b"not a workbook",
        ("2010-08", "95658", "wasde-08-12-2010.xml"): b"<Report/>",
    }
    for (_, release, name), content in rows.items():
        (tmp_path / f"{release}_{name}").write_bytes(content)
    lines = ["\t".join((*row, "url", "1", "sha256", "2026-12-03T10:00:00Z")) for row in rows]
    (tmp_path / "manifest.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert probe.main(["--from", str(tmp_path)]) == 0
    first, second, third = capsys.readouterr().out.splitlines()
    assert first == (
        "2010-07 95659 wasde-07-09-2010.xml: 834 records of 4 pages; the form of July 2010"
    )
    assert second.startswith("2010-07 95659 wasde-07-09-2010.xls: refused: ValidationError: ")
    assert "refused: ValidationError: wasde.xml: the root is <Report>" in third
    assert "a form not known" in third
    assert upstream.sent == []


def test_the_probe_sends_through_esmis_s_tasks_and_nothing_of_this_package() -> None:
    """The tasks and the models of xippios-usda-esmis, never its ``_client`` or ``api``
    (sdk-core ADR-0021, decision 1), and no client of this package or of its own, nor core's
    recorder (conventions §6; sdk-core ADR-0033, decision 1)."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = {
        node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module
    } | {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    names = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }
    esmis = {name for name in imported if name.startswith("xippios.usda.esmis")}
    assert esmis == {"xippios.usda.esmis", "xippios.usda.esmis.models"}
    assert not {"xippios.usda.wasde._client", "xippios.core.testing", "httpx"} & imported
    assert not {"AsyncClient", "ClientConfig", "client"} & names
