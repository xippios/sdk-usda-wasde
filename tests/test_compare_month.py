"""``scripts/compare_month.py`` offline: a month's XML beside its workbook, on the samples.

The samples hold pages 8 and 12 to 15 of October 2026 in both forms, cuts of one release's
two files (``tests/fixtures/files/README.md``). The month that the script was written for,
November 2026, is not committed, so ``docs/upstream/OBSERVED.md`` holds what it printed
(https://github.com/xippios/sdk-usda-wasde/issues/60).
"""

import importlib.util
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest
import xlrd

from xippios.usda.wasde.parse.wasde_xls import read_block_titles
from xippios.usda.wasde.parse.wasde_xml import parse_wasde_xml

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


def month(tmp_path: Path) -> Path:
    """Pages 8 and 12 to 15 in one XML, the pages that the XLS sample holds."""
    root = ET.Element("Report", Name="wasde")
    for case in ("sr08_sr35_sr36", "sr12_sr37", "sr13_sr34", "sr14", "sr15"):
        root.append(ET.parse(sample(case)).getroot()[0])
    path = tmp_path / "month.xml"
    ET.ElementTree(root).write(path, encoding="utf-8")
    return path


class OneCellChanged:
    """A sheet of the XLS sample with one cell's text changed or emptied."""

    def __init__(self, sheet: xlrd.sheet.Sheet, place: tuple[int, int], text: str) -> None:
        self.sheet, self.place, self.text = sheet, place, text
        self.nrows, self.ncols = sheet.nrows, sheet.ncols

    def cell(self, row: int, column: int) -> xlrd.sheet.Cell:
        if (row, column) != self.place:
            return self.sheet.cell(row, column)
        if self.text:
            return xlrd.sheet.Cell(1, self.text)  # xlrd.XL_CELL_TEXT, which its stubs type int
        return xlrd.sheet.Cell(0, "")  # xlrd.XL_CELL_EMPTY

    def row(self, row: int) -> list[xlrd.sheet.Cell]:
        return [self.cell(row, column) for column in range(self.ncols)]

    def col(self, column: int) -> list[xlrd.sheet.Cell]:
        return [self.cell(row, column) for row in range(self.nrows)]


def page_12(path: Path) -> Any:
    """Page 12's comparison, of the pages that ``path`` and the XLS sample hold."""
    (page,) = [page for page in load_script().compare(path, XLS) if page.number == 12]
    return page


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


NOTES_OF_PAGE_14 = 364
"""Page 14's notes compared in the samples before its subtitle stood among them: the table's
note, its title's mark and the marks of its row labels, 2.5 a value."""


@pytest.mark.parametrize("text", [" (Milled Basis)", ""])
def test_page_14_s_subtitle_is_compared_with_the_one_the_sheet_prints(text: str) -> None:
    """Each record's subtitle among its notes, beside the one that the sheet prints over the
    table, a note more for each of the 148 values. A subtitle is a cell that prints one of the
    XML's, as a footer is, so the sheet's subtitle changed or emptied stands beside none, on
    each value, and each file prints its own alone
    (https://github.com/xippios/sdk-usda-wasde/issues/76).

    The changed sheet is an input of the test, not an answer from ESMIS.
    """
    subtitle = " (Rough Equivalent of Rough and Milled Rice)"
    (page,) = [p for p in load_script().compare(sample("sr14"), XLS) if p.number == 14]
    assert page.compared["note"] == NOTES_OF_PAGE_14 + 148
    assert page.different["note"] == 0
    changed = compare_changed("sr14", 14, (6, 0), text)
    assert changed.compared["note"] == NOTES_OF_PAGE_14 + 148
    assert changed.different["note"] == 148
    first = next(d for d in changed.differences if ", note: " in d)
    assert first.endswith(f"note: the XML (None, {subtitle.strip()!r}), the workbook None")
    assert subtitle in changed.only_xml
    assert (text in changed.only_xls) is bool(text)


def test_the_workbook_alone_prints_the_block_titles() -> None:
    (page,) = [p for p in load_script().compare(sample("sr14"), XLS) if p.number == 14]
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
    page = page_12(changed(tmp_path, old, new))
    assert page.different[kind] > 0
    assert re.fullmatch(difference, next(d for d in page.differences if f", {kind}: " in d))


@pytest.mark.parametrize("text", ["2023/24", ""])
def test_a_year_over_a_later_table_is_its_own(text: str) -> None:
    """Page 12's second table, CORN, under a changed or emptied heading of its first column.

    The changed sheet is an input of the test, not an answer from ESMIS.
    """
    page = compare_changed("sr12_sr37", 12, (29, 1), text)
    assert page.different["label"] == 15
    assert (
        "page 12, row 32, column 1, label: the XML 'market_year: 2024/25', the workbook ''"
        in page.differences
    )


@pytest.mark.parametrize("text", ["December", ""])
def test_a_month_over_a_later_table_is_its_own(text: str) -> None:
    """Page 13's third table, OATS, under a changed or emptied heading of its last column.

    The changed sheet is an input of the test, not an answer from ESMIS.
    """
    page = compare_changed("sr13_sr34", 13, (47, 4), text)
    assert page.different["label"] == 14
    assert (
        "page 13, row 49, column 4, label: the XML 'forecast_month: October', "
        "the workbook 'September'" in page.differences
    )


def compare_changed(case: str, number: int, place: tuple[int, int], text: str) -> Any:
    """Compare one page of a sample with its sheet, one cell of which is changed."""
    script = load_script()
    records = parse_wasde_xml(sample(case), block_titles=read_block_titles(XLS))
    records = [r for r in records if r.page_title.endswith(f" {number}")]
    (element,) = [e for e in ET.parse(sample(case)).getroot() if e.tag == f"sr{number}"]
    with xlrd.open_workbook(str(XLS)) as book:
        sheet = OneCellChanged(book.sheet_by_name(f"Page {number}"), place, text)
        return script.compare_page(number, records, element, cast(xlrd.sheet.Sheet, sheet))


def test_a_page_that_one_file_lacks_is_a_difference(capsys: pytest.CaptureFixture[str]) -> None:
    """The XML sample holds page 14 alone, the XLS sample pages 8 and 12 to 15."""
    script = load_script()
    pages = script.compare(sample("sr14"), XLS)
    assert [page.number for page in pages] == [8, 12, 13, 14, 15]
    assert [page.differences for page in pages if page.number != 14] == [
        [f"page {number}: the XML has no page {number}"] for number in (8, 12, 13, 15)
    ]
    assert script.main([str(sample("sr14")), str(XLS)]) == 1
    assert "- page 8: the XML has no page 8" in capsys.readouterr().out


@pytest.mark.parametrize("form", ["pages 35 to 37 on their first table", "a namespace"])
def test_an_xml_of_an_older_form_is_refused_in_one_sentence(
    tmp_path: Path, form: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Page 35 of the sample without its month and title, or every element in a namespace.

    The changed sample is an input of the test, not an answer from ESMIS.
    """
    tree = ET.parse(sample("sr08_sr35_sr36"))
    if form == "a namespace":
        for element in tree.getroot().iter():
            element.tag = f"{{wasde}}{element.tag}"
    else:
        holder = tree.getroot().find("sr35")
        assert holder is not None
        (report,) = holder
        del report.attrib["Report_Month"], report.attrib["page_title"]
    path = tmp_path / "older.xml"
    tree.write(path, encoding="utf-8")
    assert load_script().main([str(path), str(XLS)]) == 2
    error = capsys.readouterr().err.splitlines()
    assert error == [
        "older.xml: refused, since this XML has a form older than August 2015's, whose pages 35 "
        "to 37 state their month and title on their first table or whose elements stand in a "
        "namespace; the script compares the form of every month since."
    ]


def test_a_footer_that_differs_is_printed_by_each_file_alone(tmp_path: Path) -> None:
    """The changed sample is an input of the test, not an answer from ESMIS."""
    path = changed(tmp_path, b"1/ Marketing year beginning", b"1/ Year beginning")
    page = page_12(path)
    assert page.different["note"] == page.compared["note"]
    assert "1/ Marketing year beginning" in page.only_xls[-1]
    assert [text.count("1/ Year beginning") for text in page.only_xml] == [1]


def test_a_page_with_another_count_is_not_compared(tmp_path: Path) -> None:
    """The sample without a value is an input of the test, not an answer from ESMIS."""
    page = page_12(changed(tmp_path, b"cell_value1=", b"Textbox1="))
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


def test_a_run_prints_the_files_and_the_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """It ends with 0 where every page agrees, with 1 where a page has no sheet, as page 37.

    The XML of the five pages is an input of the test, not an answer from ESMIS.
    """
    script = load_script()
    assert script.main([str(month(tmp_path)), str(XLS)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert re.fullmatch(r"month\.xml: \d+ bytes, [0-9a-f]{64}", lines[0])
    assert [line.split(" | ")[:4] for line in lines[4:10]] == [
        [f"| {name}", str(values), str(values), "0"]
        for name, values in [*((str(n), SAMPLE_OF[n][1]) for n in SAMPLE_OF), ("All", 724)]
    ]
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
