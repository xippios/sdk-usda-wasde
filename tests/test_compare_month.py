"""``scripts/compare_month.py`` offline: a month's XML beside its workbook, on the samples.

The samples hold pages 8 and 12 to 15 of October 2026 in both forms, cuts of one release's
two files (``tests/fixtures/files/README.md``). The month that the script was written for,
November 2026, is not committed, so ``docs/upstream/OBSERVED.md`` holds what it printed
(https://github.com/xippios/sdk-usda-wasde/issues/60).
"""

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "compare_month.py"
OBSERVED = ROOT / "docs" / "upstream" / "OBSERVED.md"
FILES = ROOT / "tests" / "fixtures" / "files"
XLS = FILES / "wasde_xls" / "wasde_text_page_8_page_12_page_13_page_14_page_15.xls"
SAMPLE_OF = {
    8: ("sr08_sr35_sr36", 160),
    12: ("sr12_sr37", 112),
    13: ("sr13_sr34", 168),
    14: ("sr14", 148),
    15: ("sr15", 136),
}
"""Each page that both samples hold: the XML's sample and the page's count of values."""


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("compare_month", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["compare_month"] = module
    spec.loader.exec_module(module)
    return module


def sample(case: str) -> Path:
    return FILES / "wasde_xml" / f"{case}.xml"


def changed(tmp_path: Path, old: bytes, new: bytes) -> Path:
    """The sample of page 12 with one text replaced, where it stands first."""
    content = sample("sr12_sr37").read_bytes()
    assert old in content
    path = tmp_path / "changed.xml"
    path.write_bytes(content.replace(old, new, 1))
    return path


@pytest.mark.parametrize("number", SAMPLE_OF)
def test_a_page_agrees_with_its_sheet(number: int) -> None:
    """Every value, every label and every note, page 14's note with the years among them."""
    case, values = SAMPLE_OF[number]
    (page,) = [p for p in load_script().compare(sample(case), XLS) if p.number == number]
    assert page.differences == []
    assert page.compared["value"] == values
    assert page.compared["label"] > 6 * values
    assert page.compared["note"] >= values
    assert sum(page.different.values()) == 0


def test_the_workbook_alone_prints_the_block_titles() -> None:
    (page,) = load_script().compare(sample("sr14"), XLS)
    assert page.only_xls == ["TOTAL RICE", "Total", "LONG-GRAIN RICE", "MEDIUM & SHORT-GRAIN RICE"]
    assert page.only_xml == []


@pytest.mark.parametrize(
    ("old", "new", "kind", "difference"),
    [
        (
            b'cell_value1="',
            b'cell_value1="1',
            "value",
            r"page 12, row 11, column 1, value: the XML '1(\S+)', the workbook \1",
        ),
        (
            b'attribute1="Area Harvested "',
            b'attribute1="Area Planted"',
            "label",
            r"page 12, row 12, column 1, label: the XML None, the workbook 'Area Harvested '",
        ),
    ],
)
def test_a_difference_is_named_with_its_cell_and_both_texts(
    tmp_path: Path, old: bytes, new: bytes, kind: str, difference: str
) -> None:
    """The changed sample is an input of the test, not an answer from ESMIS."""
    page = load_script().compare(changed(tmp_path, old, new), XLS)[0]
    assert page.different[kind] > 0
    assert re.fullmatch(difference, next(d for d in page.differences if f", {kind}: " in d))


def test_a_footer_that_differs_is_printed_by_each_file_alone(tmp_path: Path) -> None:
    """The changed sample is an input of the test, not an answer from ESMIS."""
    path = changed(tmp_path, b"1/ Marketing year beginning", b"1/ Year beginning")
    page = load_script().compare(path, XLS)[0]
    assert page.different["note"] == page.compared["note"]
    assert "1/ Marketing year beginning" in page.only_xls[-1]
    assert [text.count("1/ Year beginning") for text in page.only_xml] == [1]


def test_a_page_with_another_count_is_not_compared(tmp_path: Path) -> None:
    """The sample without a value is an input of the test, not an answer from ESMIS."""
    page = load_script().compare(changed(tmp_path, b"cell_value1=", b"Textbox1="), XLS)[0]
    assert page.differences == [
        "page 12: 111 values in the XML and 112 value cells in the sheet, so none is compared"
    ]
    assert not page.compared


def test_the_notes_are_read_by_the_order_of_their_numbers() -> None:
    """The footer is an input of the test, not an answer from ESMIS."""
    footer = "Note: Rounded. * Projection. 1/ By year: 22/23- 2.3; 3/4. 2/Includes 1/ 10. 3/ Last. "
    assert load_script().read_notes(footer) == {
        None: "Note: Rounded.",
        "*": "Projection.",
        "1": "By year: 22/23- 2.3; 3/4.",
        "2": "Includes 1/ 10.",
        "3": "Last.",
    }


def test_a_run_prints_the_files_and_the_counts(capsys: pytest.CaptureFixture[str]) -> None:
    """It ends with 1 where a page differs or has no sheet, as page 37 in the sample."""
    script = load_script()
    assert script.main([str(sample("sr14")), str(XLS)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert re.fullmatch(r"sr14\.xml: \d+ bytes, [0-9a-f]{64}", lines[0])
    assert lines[4].startswith("| 14 | 148 | 148 | 0 | ")
    assert lines[5] == lines[4].replace("| 14 |", "| All |")
    assert script.main([str(sample("sr12_sr37")), str(XLS)]) == 1
    assert "- page 37: the workbook has no sheet Page 37" in capsys.readouterr().out


def test_observed_md_holds_a_row_for_each_page_and_their_sum() -> None:
    """The table of November 2026, as the script printed it: pages 8 to 37 and all of them."""
    note = OBSERVED.read_text(encoding="utf-8").split("### November 2026, cell by cell\n")[1]
    rows = re.findall(r"^\| (\d+|All) \| (\d+(?: \| \d+){8}) \|$", note, re.MULTILINE)
    counts = {name: [int(count) for count in row.split(" | ")] for name, row in rows}
    total = counts.pop("All")
    assert list(counts) == [str(number) for number in range(8, 38)]
    assert [sum(column) for column in zip(*counts.values(), strict=True)] == total
    for compared, equal, different in (total[at : at + 3] for at in (0, 3, 6)):
        assert compared == equal + different
