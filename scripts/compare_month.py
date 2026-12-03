r"""Lay a month's XML beside its workbook, cell by cell, and print what agrees and what differs.

A WASDE release carries its tables twice, in the XML that ``get_data`` reads and in the XLS,
whose sheets ``Page 8`` to ``Page 37`` print the same pages. This script reads two files that
were downloaded before, lays what the reader makes of the XML beside the cells of the sheets,
page by page, and prints the counts and the texts of the note "November 2026, cell by cell" in
``docs/upstream/OBSERVED.md`` (https://github.com/xippios/sdk-usda-wasde/issues/60). It sends
nothing and writes no file. Run from the repository root::

    uv run python scripts/compare_month.py wasde1126.xml wasde1126.xls

On each page it compares

- **the values**: the Nth record with the Nth value cell of the sheet, read row by row. A value
  cell holds a number, a number with its mark (``10.45 *``) or a mark in place of a value
  (``3/``). Two kinds of number are none: those of a row whose first cell reads ``filler``, and
  the years that head a row or a column (``2025``), a row or a column with no other number. A
  number is compared with the record's ``value_number``, a text with its ``value``. Where the
  counts differ, nothing of the page is compared, and the line says so;
- **the labels**, which show that the Nth record stands at the Nth cell: each text of the record
  with the cell that heads the value. Of the cells that print one of the page's texts of that
  kind, it is the nearest one above in the value's column, else the nearest one further left, in
  the value's row or above. An empty label, such as the month of a year that is not projected,
  asks for no such cell in the value's column and row, and no text stands left of the value in
  its row that is none of the record's;
- **the notes**: the record's footnotes with the notes that the marks of the sheet's cells call,
  read from the footer nearest below the value, or above it as on page 35. A footer is a cell that
  prints one of the XML's.

It lists the texts that one of the files prints alone, fillers left out, and counts the values
whose printed digits the cell's number does not keep (``824.20`` is ``824.2`` there). A value
that is no number, the ``NA`` or the range of an older month, is no value cell here, so the
script names the page and compares nothing of it.
"""

import argparse
import dataclasses
import hashlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal
from itertools import zip_longest
from pathlib import Path

import xlrd
from xippios.core import parse_decimal

from xippios.usda.wasde.models import WasdeRecord
from xippios.usda.wasde.parse.wasde_xls import read_block_titles
from xippios.usda.wasde.parse.wasde_xml import label, marks, parse_wasde_xml

KINDS = ("value", "label", "note")
"""What is compared, in the order of the printed columns."""
LABELS = (
    "page_title",
    "report_month",
    "table",
    "commodity",
    "region",
    "market_year",
    "forecast_month",
    "attribute",
    "attribute_group",
    "unit",
    "statistic",
)
"""The record's texts that head its value, in the record's order, in which its notes stand."""
FOOTER = re.compile(r"sub_report_footer\d*")
STARS = re.compile(r"(?<!\S)\*+")
PAGE = re.compile(r"\d+$")

type Place = tuple[int, int]
"""A cell's row and column, from 0."""
type Note = tuple[str | None, str | None]
"""A note's mark, ``None`` for a table's note without one, and its text."""


@dataclasses.dataclass
class Page:
    """One page's comparison.

    Attributes:
        number: The printed page's number, e.g. ``12``.
        compared: How many values, labels and notes were compared, by kind.
        different: How many of them differ, by kind.
        differences: Each difference, with its row, its column and both texts.
        only_xls: The texts that the sheet prints more often than the XML's page holds them.
        only_xml: The texts of the XML's page that the sheet does not print.
        digits: How many values end in a zero that the cell's number does not keep.
    """

    number: int
    compared: Counter[str] = dataclasses.field(default_factory=Counter)
    different: Counter[str] = dataclasses.field(default_factory=Counter)
    differences: list[str] = dataclasses.field(default_factory=list)
    only_xls: list[str] = dataclasses.field(default_factory=list)
    only_xml: list[str] = dataclasses.field(default_factory=list)
    digits: int = 0

    def compare(self, kind: str, equal: bool, place: Place, xml: object, xls: object) -> None:
        """Count one comparison, and name it where the two differ."""
        self.compared[kind] += 1
        if not equal:
            self.different[kind] += 1
            self.differences.append(
                f"page {self.number}, row {place[0]}, column {place[1]}, {kind}: "
                f"the XML {xml!r}, the workbook {xls!r}"
            )


def _text(text: str) -> str:
    """A text as both files print it: the XML breaks a line with CR LF, a cell with LF."""
    return text.replace("\r\n", "\n")


def _printed(cell: xlrd.sheet.Cell) -> str:
    """A cell's text, a number's digits (``2025`` for ``2025.0``), or ``""``."""
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        return repr(cell.value).removesuffix(".0")
    return _text(str(cell.value)) if cell.ctype == xlrd.XL_CELL_TEXT else ""


def _is_value(text: str) -> bool:
    """Whether a text is a number, a number with its mark, or a mark in place of one."""
    read = label(text)
    return bool(text.strip()) and (not read or parse_decimal(read) is not None)


def _value_cells(sheet: xlrd.sheet.Sheet, years: set[str]) -> list[Place]:
    """The cells that hold a value, row by row; the module's docstring gives the rule."""

    def only_years(cells: Sequence[xlrd.sheet.Cell]) -> bool:
        return all(_printed(c) in years for c in cells if c.ctype == xlrd.XL_CELL_NUMBER)

    year_columns = {column for column in range(sheet.ncols) if only_years(sheet.col(column))}
    found: list[Place] = []
    for row in range(sheet.nrows):
        cells = sheet.row(row)
        if _printed(cells[0]).lower() == "filler":
            continue
        year_row = only_years(cells)
        for column, cell in enumerate(cells):
            year = cell.ctype == xlrd.XL_CELL_NUMBER and (year_row or column in year_columns)
            if _is_value(_printed(cell)) and not year:
                found.append((row, column))
    return found


def _labels(record: WasdeRecord) -> dict[str, str]:
    """The record's texts that the sheet prints in a cell of their own, by field.

    A commodity or a region read from the table's title stands in no cell of its own. A
    statistic is the words of its heading, ``root mean square error``.
    """
    texts: dict[str, str | None] = {name: getattr(record, name) for name in LABELS}
    if record.commodity_source in {"title", "layout"}:
        texts["commodity"] = None
    if record.region_source is not None:
        texts["region"] = None
    if record.statistic is not None:
        texts["statistic"] = record.statistic.replace("_", " ")
    return {name: _text(text) for name, text in texts.items() if text is not None}


def _head(cells: Mapping[Place, str], place: Place, known: set[str]) -> Place | None:
    """The cell that heads the value at ``place`` with one of ``known``, if one does."""
    row, column = place
    for above in range(row - 1, -1, -1):
        if cells.get((above, column)) in known:
            return above, column
    for above in range(row, -1, -1):
        for left in range(column - 1, -1, -1):
            if cells.get((above, left)) in known:
                return above, left
    return None


def read_notes(footer: str) -> dict[str | None, str]:
    """A footer's notes by their marks, the text before the first mark under ``None``.

    Read by the order of the numbers, not by the form of a mark as the reader does: after
    ``2/`` comes ``3/``, whatever else the note prints that looks like a mark.
    """
    starts: list[tuple[int, int, str | None]] = [(0, 0, None)]
    starts += [(star.start(), star.end(), star[0]) for star in STARS.finditer(footer)]
    after = 0
    for number in range(1, 20):
        if mark := re.compile(rf"(?<!\S){number}/").search(footer, after):
            after = mark.end()
            starts.append((mark.start(), after, str(number)))
    starts.sort(key=lambda start: start[:2])
    ends = [start for start, _, _ in starts[1:]] + [len(footer)]
    notes = {
        mark: footer[start:end].strip() for (_, start, mark), end in zip(starts, ends, strict=True)
    }
    return {mark: text for mark, text in notes.items() if mark or text}


def _alone(page: Page, element: ET.Element, cells: Mapping[Place, str]) -> None:
    """List the texts that the sheet or the XML's page prints alone."""
    held = Counter(_text(text) for node in element.iter() for text in node.attrib.values())
    printed = Counter(cells.values())
    for text, count in printed.items():
        if count > held[text] and text.lower() != "filler" and not text.isdigit():
            page.only_xls.append(text)
    layout = {"", "filler", element.tag}
    for text in sorted(held.keys() - printed.keys()):
        if (label(text) or "").lower() not in layout and not _is_value(text):
            page.only_xml.append(text)


def _compare_labels(
    page: Page,
    labels: Mapping[str, str],
    place: Place,
    cells: Mapping[Place, str],
    known: Mapping[str, set[str]],
) -> list[str]:
    """Compare a record's labels with the cells that head its value; the marks of those cells."""
    called: list[str] = []
    unread = {(place[0], column) for column in range(place[1])} & cells.keys()
    for name, text in labels.items():
        heads = cells
        if name == "statistic":  # its heading, in the letters of the record's name
            heads = {at: (label(heading) or "").lower() for at, heading in cells.items()}
        head = _head(heads, place, known[name])
        if head and not text.strip() and head[0] != place[0] and head[1] != place[1]:
            head = None  # another row's label, which an empty one does not repeat
        found = heads[head] if head else ""
        page.compare("label", text == found, place, f"{name}: {text}", found)
        called += marks(found)
        unread -= {head}
    for other in sorted(unread):
        page.compare("label", False, place, None, cells[other])
    return called


def compare_page(
    number: int, records: Sequence[WasdeRecord], element: ET.Element, sheet: xlrd.sheet.Sheet
) -> Page:
    """Compare one page's records, and its element of the XML, with its sheet."""
    page = Page(number)
    places = _value_cells(sheet, {r.market_year_label for r in records if r.market_year_label})
    every = {(row, column) for row in range(sheet.nrows) for column in range(sheet.ncols)}
    cells = {place: _printed(sheet.cell(*place)) for place in sorted(every - set(places))}
    cells = {place: text for place, text in cells.items() if text.strip()}
    _alone(page, element, cells)
    if len(places) != len(records):
        page.differences.append(
            f"page {number}: {len(records)} values in the XML and {len(places)} value cells in "
            "the sheet, so none is compared"
        )
        return page
    footers = {
        _text(text)
        for node in element.iter()
        for name, text in node.attrib.items()
        if FOOTER.fullmatch(name)
    }
    footed = [row for (row, column), text in cells.items() if column == 0 and text in footers]
    texts = [_labels(record) for record in records]
    known: dict[str, set[str]] = defaultdict(set)
    for labels in texts:
        for name, text in labels.items():
            known[name].add(text)
    for record, labels, place in zip(records, texts, places, strict=True):
        cell = sheet.cell(*place)
        if cell.ctype == xlrd.XL_CELL_NUMBER:
            equal = record.value_number == Decimal(repr(cell.value))
            page.digits += "." in record.value and record.value.endswith("0")
        else:
            equal = record.value == cell.value
        page.compare("value", equal, place, record.value, cell.value)
        called = _compare_labels(page, labels, place, cells, known) + marks(_printed(cell))
        below = [row for row in footed if row > place[0]] or footed[-1:]
        notes = read_notes(cells[below[0], 0]) if below else {}
        ours: list[Note] = [(note.mark, note.text) for note in record.footnotes]
        theirs: list[Note] = [(None, notes[None])] if None in notes else []
        theirs += [(mark, notes.get(mark.strip("/"))) for mark in called]
        for mine, other in zip_longest(ours, theirs):
            page.compare("note", mine == other, place, mine, other)
    return page


def compare(xml: Path, xls: Path) -> list[Page]:
    """Compare each page of the XML with the sheet that is named after it."""
    by_page: dict[int, list[WasdeRecord]] = defaultdict(list)
    for record in parse_wasde_xml(xml, block_titles=read_block_titles(xls)):
        by_page[int(PAGE.findall(record.page_title)[0])].append(record)
    elements = {int(element.tag[2:]): element for element in ET.parse(xml).getroot()}
    pages = []
    with xlrd.open_workbook(str(xls)) as book:
        for number, records in by_page.items():
            if f"Page {number}" in book.sheet_names():
                sheet = book.sheet_by_name(f"Page {number}")
                pages.append(compare_page(number, records, elements[number], sheet))
            else:
                missing = f"page {number}: the workbook has no sheet Page {number}"
                pages.append(Page(number, differences=[missing]))
    return pages


def report(pages: Sequence[Page]) -> list[str]:
    """The lines to print: a row for each page, their sum, the differences and the rest."""
    total = Page(0)
    for page in pages:
        total.compared += page.compared
        total.different += page.different
    heads = " | ".join(f"{kind.capitalize()}s | Equal | Different" for kind in KINDS)
    lines = [f"| Page | {heads} |", f"| --- |{' --- |' * 3 * len(KINDS)}"]
    for name, page in [*((str(page.number), page) for page in pages), ("All", total)]:
        counts = [(page.compared[kind], page.different[kind]) for kind in KINDS]
        row = " | ".join(f"{every} | {every - other} | {other}" for every, other in counts)
        lines.append(f"| {name} | {row} |")
    lines += ["", "Differences:", *(f"- {text}" for page in pages for text in page.differences)]
    lines += ["", "In the workbook alone:"]
    lines += [f"- page {page.number}: {page.only_xls}" for page in pages if page.only_xls]
    lines += ["", "In the XML alone:"]
    lines += [f"- page {page.number}: {page.only_xml}" for page in pages if page.only_xml]
    digits = sum(page.digits for page in pages)
    return [*lines, "", f"Values that end in a zero that the cell does not keep: {digits}"]


def main(argv: Sequence[str] | None = None) -> int:
    """Print both files' bytes and sha256 and the comparison; 1 where a page differs."""
    parser = argparse.ArgumentParser(description="Compare a month's XML with its workbook.")
    parser.add_argument("xml", type=Path, help="the month's XML, downloaded before")
    parser.add_argument("xls", type=Path, help="the same release's XLS, downloaded before")
    args = parser.parse_args(argv)
    for path in (args.xml, args.xls):
        content = path.read_bytes()
        print(f"{path.name}: {len(content)} bytes, {hashlib.sha256(content).hexdigest()}")  # noqa: T201
    pages = compare(args.xml, args.xls)
    print("\n".join(report(pages)))  # noqa: T201
    return 1 if any(page.differences for page in pages) else 0


if __name__ == "__main__":
    sys.exit(main())
