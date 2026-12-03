"""``docs/upstream/OBSERVED.md`` as committed: what WASDE's files hold that no page documents.

sdk-core's conventions §3 keep these notes in one file written by hand and give each its
evidence. Core's family check holds what every source's notes follow: ``FETCHED.md`` lists
the file in a row of its own, every note ends with ``Observed: <date>``, and every file it
cites from the repository's root exists. What stays here is this source's own: a file
layout names the release files it was written from, with their URLs, bytes and sha256, and
the last paragraph of each note, a ``###`` section, names what it was observed in, a file
of the release by its name, as the table ``What it was written from`` lists it, a sample or
a recording by its path under ``tests/fixtures/``, a folder of samples, or a file of the
snapshot by its path under ``docs/upstream/``, which the family check does not read. The note
on the older months lists the files whose forms the reader knows.
"""

import re
from itertools import pairwise
from pathlib import Path

from xippios.core.testing import load_fixture

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "docs" / "upstream"
OBSERVED = UPSTREAM / "OBSERVED.md"
CITED = re.compile(r"`([\w./-]+(?:\.(?:json|md|pdf|xls|xml|txt)|/))`")
SOURCE = re.compile(
    r"^\| (?P<name>\S+) \| (?P<url>https://esmis\.nal\.usda\.gov/\S+/(?P=name)) "
    r"\| (?P<bytes>\d+) \| (?P<sha256>[0-9a-f]{64}) \|$",
    re.MULTILINE,
)

READ = re.compile(
    r"^\| (?P<month>\d{4}-\d{2}) \| (?P<release>\d+) \| (?P<name>\S+\.xml) \| (?P<bytes>\d+) "
    r"\| (?P<sha256>[0-9a-f]{64}) \| (?P<form>\w+ \d{4}) \| (?P<records>\d+) \|$",
    re.MULTILINE,
)
"""A row of the note "Older and revised files": an XML read whole, its form and its records."""

WORKBOOK = re.compile(
    r"^\| (?P<month>\d{4}-\d{2}) \| (?P<release>\d+) \| (?P<name>\S+\.xls) \| (?P<bytes>\d+) "
    r"\| (?P<sha256>[0-9a-f]{64}) \|$",
    re.MULTILINE,
)
"""A row of the note "Older and revised files": a workbook read, its bytes and sha256."""


def text() -> str:
    return OBSERVED.read_text(encoding="utf-8")


def sections() -> list[tuple[str, str, str]]:
    """Each ``##`` and ``###`` section: its level, its heading and its text."""
    parts = re.split(r"^(##|###) (.+)$", text(), flags=re.MULTILINE)
    return list(zip(parts[1::3], parts[2::3], parts[3::3], strict=True))


def notes() -> dict[str, list[str]]:
    """Each note's heading and its paragraphs, each paragraph's lines joined by a space.

    A ``##`` heading groups notes and is none itself.
    """
    return {
        heading: [" ".join(block.split()) for block in body.split("\n\n") if block.strip()]
        for level, heading, body in sections()
        if level == "###"
    }


def written_from() -> dict[str, str]:
    """The release files of the table ``What it was written from``, each name its URL."""
    (body,) = [body for _, heading, body in sections() if heading == "What it was written from"]
    return {match["name"]: match["url"] for match in SOURCE.finditer(body)}


def test_the_notes_are_observed_md_and_no_layout_md_remains() -> None:
    assert OBSERVED.is_file()
    assert not (UPSTREAM / "layout.md").exists()


def test_the_layouts_name_the_release_files_they_were_written_from() -> None:
    """The four files of release 796099, each with its URL, bytes and sha256."""
    files = written_from()
    assert sorted(files) == [f"wasde1026.{kind}" for kind in ("pdf", "txt", "xls", "xml")]
    assert all("/release-files/796099/" in url for url in files.values())


def test_an_xml_of_every_year_from_2010_on_was_read_whole() -> None:
    """The evidence that the reader knows the months since the first XML
    (https://github.com/xippios/sdk-usda-wasde/issues/19): a file of each year, in the order
    of the months, and between which two months read each form ends."""
    rows = list(READ.finditer(text()))
    months = [row["month"] for row in rows]
    assert months == sorted(months)
    assert {int(month[:4]) for month in months} == set(range(2010, 2027))
    changes = [
        (a["form"], a["month"], b["month"]) for a, b in pairwise(rows) if a["form"] != b["form"]
    ]
    assert changes == [
        ("July 2010", "2010-07", "2010-08"),
        ("April 2011", "2011-04", "2011-07"),
        ("October 2014", "2015-07", "2015-08"),
    ]
    assert rows[-1]["form"] == "October 2026"


def test_the_samples_of_older_months_are_cut_from_files_the_note_lists() -> None:
    """By release, bytes and sha256, as the samples' own table gives them: the three older
    forms', August 2013's and December 2024's."""
    listed = {(row["release"], row["bytes"], row["sha256"]) for row in READ.finditer(text())}
    table = (ROOT / "tests" / "fixtures" / "files" / "README.md").read_text(encoding="utf-8")
    cells = [[cell.strip() for cell in line.split("|")] for line in table.splitlines()]
    samples = [
        tuple(row[i] for i in (2, 4, 5)) for row in cells if row[1:2] and "wasde_xml/20" in row[1]
    ]
    assert len(samples) == 5
    assert set(samples) <= listed


def test_the_workbook_sample_of_july_2010_is_cut_from_the_workbook_the_note_lists() -> None:
    """``wasde_xls/2010_07_wasde_text.xls``, by release, bytes and sha256, as the samples'
    own table gives them."""
    listed = {(row["release"], row["bytes"], row["sha256"]) for row in WORKBOOK.finditer(text())}
    table = (ROOT / "tests" / "fixtures" / "files" / "README.md").read_text(encoding="utf-8")
    cells = [[cell.strip() for cell in line.split("|")] for line in table.splitlines()]
    (sample,) = [
        tuple(row[i] for i in (2, 4, 5)) for row in cells if row[1:2] and "wasde_xls/20" in row[1]
    ]
    assert sample in listed


def test_november_2019_s_three_releases_hold_one_xml_file() -> None:
    """One name, one sha256 and one count of records: whichever release a call reads, the
    records are those that 0.3.0 answered for the month."""
    rows = [row for row in READ.finditer(text()) if row["month"] == "2019-11"]
    assert sorted(row["release"] for row in rows) == ["95544", "95545", "95546"]
    assert len({(row["name"], row["sha256"], row["records"]) for row in rows}) == 1


def test_august_2013_s_two_xml_files_are_one_file() -> None:
    """The original and the file without a prefix, recorded on 2026-12-03, byte for byte."""
    (original, plain) = [row for row in READ.finditer(text()) if row["month"] == "2013-08"]
    assert (original["name"], plain["name"]) == (
        "ORIGwasde-08-12-2013.xml",
        "wasde-08-12-2013.xml",
    )
    fixtures = ROOT / "tests" / "fixtures" / "download_release_file"
    recorded = load_fixture(fixtures / "wasde-08-12-2013_xml.json")
    assert recorded.request.url.endswith("/wasde-08-12-2013.xml")
    assert original["sha256"] == plain["sha256"] == recorded.response.sha256


def test_every_note_ends_naming_what_it_was_observed_in() -> None:
    """The last paragraph cites a file, a folder or a recording; its date is the family's."""
    found = notes()
    assert found
    for heading, paragraphs in found.items():
        assert CITED.search(paragraphs[-1]), heading


def test_every_file_a_note_was_observed_in_exists() -> None:
    """A release file is a row of the table above; a folder of samples and a file of the
    snapshot are here. A file cited from the repository's root, under ``tests/``, is the
    family check's."""
    release = written_from()
    missing = []
    for heading, paragraphs in notes().items():
        for cited in CITED.findall(paragraphs[-1]):
            if cited in release or (cited.startswith("tests/") and not cited.endswith("/")):
                continue
            path = ROOT / cited if cited.startswith("tests/") else UPSTREAM / cited
            if not path.exists():
                missing.append(f"{heading}: {cited}")
    assert missing == []
