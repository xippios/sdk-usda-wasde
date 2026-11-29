"""``scripts/probe_releases.py`` offline: its count of requests, its download and its reading.

The script reads older and revised WASDE files once
(https://github.com/xippios/sdk-usda-wasde/issues/18); these tests send nothing upstream:
the download replays release 796099's recorded entry and the recorded download of its XML.
"""

import ast
import hashlib
import importlib.util
import shutil
import sys
from pathlib import Path
from types import ModuleType

import pytest
import respx
from xippios.core import sync
from xippios.core.testing import ReplayFixture, sent_urls

from xippios.usda.wasde import _client

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "probe_releases.py"
SAMPLE = ROOT / "tests" / "fixtures" / "files" / "wasde_xml" / "sr14.xml"
BODY = ROOT / "tests" / "fixtures" / "files" / "wasde_xml" / "sr08_sr35_sr36.xml"
RELEASE = "https://esmis.nal.usda.gov/api/v1/release/findById/796099"
URL = "https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml"


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("probe_releases", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["probe_releases"] = module
    spec.loader.exec_module(module)
    return module


def test_a_run_sends_sixteen_requests() -> None:
    """Eight files, the release and the file each, the count the maintainer gave."""
    probe = load_script()
    assert len(probe.PROBES) == 8
    assert probe.REQUESTS == 16


def test_a_run_says_its_requests_and_their_attempts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The line a run prints first counts as the docstring does: 16 requests, at most 64
    attempts with the 4 that esmis's client gives each.

    The stop built here is an input of the test, not an answer from ESMIS: the run stops
    before its first request, and nothing is sent.
    """
    probe = load_script()

    async def stopped(directory: Path) -> tuple[list[str], str | None]:
        return [], "stopped at release 95659: TransportError: the test's stop"

    monkeypatch.setattr(probe, "_fetch_all", stopped)
    assert probe.main(["--keep", str(tmp_path)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "sending 16 requests, at most 64 attempts with esmis's retries"
    assert lines[1].startswith("stopped at release 95659")


def test_a_file_is_fetched_through_esmis_s_download_task(
    replay_fixture: ReplayFixture, tmp_path: Path
) -> None:
    """xippios-usda-esmis's ``download_release_file`` reads the release and sends the file
    through esmis's client, never this package's (conventions §2; sdk-core ADR-0021).

    The probe of release 796099 built here is an input of the test, not an answer from ESMIS.
    The download replays the recorded exchange, whose body is the sample ``sr08_sr35_sr36.xml``.
    """
    probe = load_script()
    release = replay_fixture("release_find_by_id", "796099")
    download = replay_fixture("download_release_file", "wasde1026_xml")
    item = probe.Probe(796099, "2026-10", "xml", "wasde1026.xml", "the October 2026 XML")
    line = sync(probe._fetch)(item, tmp_path)
    content = (tmp_path / probe._file(item)).read_bytes()
    assert content == BODY.read_bytes()
    assert line.split("\t")[:5] == [
        "796099",
        "wasde1026.xml",
        URL,
        str(len(content)),
        hashlib.sha256(content).hexdigest(),
    ]
    assert (sent_urls(release), sent_urls(download)) == ([RELEASE], [URL])
    assert download.calls.last.request.headers["user-agent"] != _client.config.user_agent


def test_the_probe_imports_no_client() -> None:
    """The tasks of xippios-usda-esmis, never its ``_client`` or ``api``, nor this
    package's ``_client``: the probe sends nothing of its own."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported = {
        node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module
    }
    assert {name for name in imported if name.startswith("xippios.usda.esmis")} == {
        "xippios.usda.esmis"
    }
    assert "xippios.usda.wasde._client" not in imported


def test_kept_files_are_read_again_without_a_request(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], respx_mock: respx.MockRouter
) -> None:
    """Each kept file, the XML sample under a probe's name or the bytes ``not a workbook``,
    is an input of the test, not an answer from ESMIS.
    """
    probe = load_script()
    for item in probe.PROBES:
        if item.format == "xml":
            shutil.copyfile(SAMPLE, tmp_path / probe._file(item))
        else:
            (tmp_path / probe._file(item)).write_bytes(b"not a workbook")
    assert probe.main(["--from", str(tmp_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 8
    assert lines[0].startswith("2010-07 95659 xml (the first XML): 148 records")
    assert "refused: ValidationError: wasde.xls: not a workbook xlrd reads" in lines[1]
    assert respx_mock.calls.call_count == 0
