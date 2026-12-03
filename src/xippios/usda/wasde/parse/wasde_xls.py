r"""Parse the narrative of a WASDE release's XLS into one record per paragraph (sdk-core ADR-0020).

The workbook is Excel 97-2003 (BIFF8), read with xlrd (``docs/upstream/OBSERVED.md``). Its
sheet ``WASDE Text`` holds the report's narrative in one column, one paragraph a row, as
the PDF prints it on its first pages: in October 2026 26 rows, row 0 ``WASDE - 676``
followed by a carriage return, row 1 empty, rows 2 to 25 the paragraphs from ``WHEAT:``
to the cotton paragraphs, 16,004 characters. Sheets ``Page 8`` to ``Page 37`` hold the
tables, of which ``parse_wasde_xls`` reads one cell, the report month, ``read_block_titles``
the titles of four pages and ``read_units`` the units of the U.S. pages.

- **The rows.** One ``WasdeXlsText`` per row of ``WASDE Text`` whose cell holds text
  other than spaces and line breaks, in sheet order, the text verbatim (the carriage
  return after ``WASDE - 676`` kept); a row without text gives none (25 records in
  October 2026). A text cell holding no character counts as empty, as an empty cell does.
- **The report month.** ``report_month``, on every record, is the text of cell (0, 0) of
  the workbook's first sheet named ``Page N`` where it reads ``<Month> <year>``, as
  printed: ``Page 8`` prints ``October 2026`` there; ``None`` where it holds other text or
  none (``Page 9`` prints the month a row lower, so the rule reads the first page sheet
  only).

- **The block titles** (``read_block_titles``). Sheets ``Page 12`` to ``Page 15`` print a
  title over each of the page's tables (``FEED GRAINS``, ``CORN``), which the XML does not
  hold: the text of a block's header row, the row whose later cells hold the market years
  (``2024/25``, ``2025/26 Est.``), in the first of columns 0 to 4 that holds text, since
  the oldest workbooks print it in columns 1 to 4 and those since 2015 in column 0
  (``docs/upstream/OBSERVED.md``). A title is that cell's text verbatim.

- **The units of the U.S. pages** (``read_units``). Sheets ``Page 11`` to ``Page 17`` and
  ``Page 31`` to ``Page 34``, the pages whose XML states no unit for a row, print each unit
  once, in its place (``docs/upstream/OBSERVED.md``, "Units of the U.S. pages"): in a row of
  its own between the figures, ``Million Acres`` over ``Area Planted``, or over the columns,
  ``Dol./cwt`` over the steers of page 31. The values of a page are read from the sheet in
  the order of the XML's, row by row, and laid beside the page's records, one cell each,
  which holds the record's value: a number, compared with ``value_number``, or the text
  ``value`` prints, a mark, a range or ``NA``. A record without a value, ``""``, has no cell.
  Two kinds of number are no value: those of a row whose first cell with text reads
  ``filler``, and the years that head a row or a column, a row or a column with no other
  number. A page whose cells and records differ, in their count or in one value, gives no
  unit.

  A unit cell is a text cell in a row that holds no value, in a column that holds values,
  which is no label of the page's records (a market year, a month, a row label, a class, a
  commodity or a region as printed) and does not read ``filler``. Its row's unit cells are
  one unit where the one before ends with a space or a comma, the next starts with a space,
  or the one before is a word of a size alone, ``Million`` beside page 11's ``Bushels``; the
  unit is their texts joined by a space, the spaces around each left out (``Million
  Hundredweight``). A value takes a unit of the nearest row above it that holds one, on the
  same page: the row's unit where it holds one, else the unit over the value's column, else
  the one unit printed across columns, of several cells, where the row has one, and else
  none. A size alone is no unit. A row whose label says that it is in a unit of its own
  takes none: a label with a unit in parentheses, one that holds a currency, a percent or a
  slash (``($/bu)``, ``(c/lb)``, ``(%)``, ``(bushels/acre)``), millions (``(mil. acres)``,
  ``(mil.)``) or ``(number)``, a price, a ratio or a per-capita figure; and nor does a row
  directly below such a row, indented further, as page 14's ``California`` below its price:
  an empty unit, never a wrong one. Page 14's ``Milled (rough equiv.)`` names a basis in its
  parentheses, no unit, and takes its block's.

A file xlrd cannot open as an XLS raises ``ValidationError``, as does a cell of
``WASDE Text`` that holds anything but text, or text in a column after the first: a
layout the parser does not know. A workbook without the sheet, or whose sheet holds no
text, raises ``NotFoundError`` naming its sheets: it holds no narrative, which the
release's PDF may hold. July 2010's sheet holds one row, a placeholder sentence in place of
the narrative, ``PLACEHOLDER``, which the parser answers as it answers any text and
``get_report_text`` reads as no narrative
(https://github.com/xippios/sdk-usda-wasde/issues/62). ESMIS lists other workbooks as the
XLS of some releases, revision tables in 2001 to 2008 (``OBSERVED.md``), and the parser
does not know which older report workbooks carry the sheet.
"""

import io
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from os import PathLike
from pathlib import Path
from typing import NoReturn

import xlrd
from xippios.core import NotFoundError, ValidationError, XippiosError

from xippios.usda.wasde._client import SOURCE
from xippios.usda.wasde.models import WasdeRecord, WasdeXlsText

__all__ = [
    "BLOCK_PAGES",
    "MONTH_NAMES",
    "PLACEHOLDER",
    "TEXT_SHEET",
    "UNIT_PAGES",
    "parse_wasde_xls",
    "read_block_titles",
    "read_units",
    "unit_pages",
]

FILE_KIND = "wasde.xls"
"""The file kind, as messages name it."""
TEXT_SHEET = "WASDE Text"
"""The sheet that holds the narrative, as the workbook names it."""
PLACEHOLDER = "This is worksheet is a placeholder for the textual portion of the WASDE Report"
"""The text of the one row of July 2010's sheet ``WASDE Text``, as printed, in place of the
narrative, which the parser answers as a row's text."""
_PAGE_SHEET = re.compile(r"Page \d+")
MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
"""The month names WASDE prints, in English, written out so that no locale changes them."""
_MONTH = re.compile(rf"(?:{'|'.join(MONTH_NAMES)}) \d{{4}}")
_EMPTY = (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK)
BLOCK_PAGES = (12, 13, 14, 15)
"""The printed pages whose sheets print a block title over each table, which the XML lacks."""
_TITLE_COLUMNS = 5
"""Columns 0 to 4, where a block's header row prints its title."""
_MARKET_YEAR = re.compile(r"\d{4}/\d{2}")
UNIT_PAGES = (11, 12, 13, 14, 15, 16, 17, 31, 32, 33, 34)
"""The printed U.S. pages, whose XML states no unit for a row and whose sheets print each."""
_PAGE_NUMBER = re.compile(r"WASDE\s*-\s*\d+\s*-\s*(\d+)")
"""The page's number in a record's ``page_title``, the second it prints."""
_SIZES = frozenset({"Thousand", "Million", "Billion"})
"""The words of a unit's size, which a cell may print alone before its measure."""
_OTHER_UNIT = re.compile(
    r"\((?:[^)]*[$%/]|mil\.|number\))|\bprices?\b|\bratio\b|\bper capita\b", re.IGNORECASE
)
"""A row label that says its row is in a unit of its own: a unit in parentheses, a price, a
ratio or a per-capita figure (``docs/upstream/OBSERVED.md``, "Units of the U.S. pages")."""

type _Place = tuple[int, int]
"""A cell's row and column, from 0."""
type _Unit = tuple[frozenset[int], str | None]
"""A unit of a row: the columns of its cells and its text, ``None`` for a size alone."""


def _refuse(message: str, raw: object) -> NoReturn:
    """Raise the family's ``ValidationError`` for the file, without a chained cause."""
    raise ValidationError(f"{FILE_KIND}: {message}", raw=raw, source=SOURCE) from None


def _report_month(book: xlrd.book.Book) -> str | None:
    """Cell (0, 0) of the first sheet named ``Page N`` where it reads ``<Month> <year>``."""
    name = next((name for name in book.sheet_names() if _PAGE_SHEET.fullmatch(name)), None)
    if name is None:
        return None
    sheet = book.sheet_by_name(name)
    if sheet.nrows == 0 or sheet.ncols == 0:
        return None
    cell = sheet.cell(0, 0)
    text = str(cell.value)
    return text if cell.ctype == xlrd.XL_CELL_TEXT and _MONTH.fullmatch(text) else None


def _rows(path: Path) -> list[WasdeXlsText]:
    """The narrative's records of the workbook at ``path``; ``parse_wasde_xls`` is its door."""
    with xlrd.open_workbook(str(path), logfile=io.StringIO(), on_demand=True) as book:
        sheets = book.sheet_names()
        if TEXT_SHEET not in sheets:
            raise NotFoundError(
                f"{FILE_KIND}: the workbook has no sheet {TEXT_SHEET!r}, which holds the "
                f"narrative; its sheets: {', '.join(sheets) or 'none'}",
                source=SOURCE,
            )
        month = _report_month(book)
        sheet = book.sheet_by_name(TEXT_SHEET)
        records: list[WasdeXlsText] = []
        for row in range(sheet.nrows):
            for column, cell in enumerate(sheet.row(row)):
                if cell.ctype in _EMPTY or cell.value == "":
                    continue
                if cell.ctype != xlrd.XL_CELL_TEXT or column != 0:
                    kind = xlrd.sheet.ctype_text.get(cell.ctype, str(cell.ctype))
                    _refuse(
                        f"sheet {TEXT_SHEET!r}, row {row}, column {column} holds a {kind} "
                        "cell; the narrative is text in the first column "
                        "(docs/upstream/OBSERVED.md)",
                        {"sheet": TEXT_SHEET, "row": row, "column": column},
                    )
                text = str(cell.value)
                if text.strip():
                    records.append(
                        WasdeXlsText(sheet=TEXT_SHEET, row=row, text=text, report_month=month)
                    )
        if not records:
            raise NotFoundError(
                f"{FILE_KIND}: the workbook's sheet {TEXT_SHEET!r} holds no text; its "
                f"sheets: {', '.join(sheets)}",
                source=SOURCE,
            )
    return records


def parse_wasde_xls(path: str | PathLike[str]) -> list[WasdeXlsText]:
    """The narrative of a WASDE release's XLS file, one record per paragraph, in sheet order.

    The rows of sheet ``WASDE Text`` that hold text, verbatim, each with the report month
    the first table sheet prints; the rules are this module's docstring.

    Args:
        path: The XLS file as ESMIS serves it, e.g. ``"wasde1026.xls"``.

    Raises:
        NotFoundError: The workbook has no sheet ``WASDE Text``, or the sheet holds no
            text: the file holds no narrative; the message names its sheets.
        ValidationError: The file is no workbook xlrd reads (any error xlrd raises on it,
            its class and text named), or a cell of the sheet holds something other than
            text, or text after the first column; the message names the row and the
            column. An ``OSError``, a file that cannot be opened, passes as raised.
    """
    try:
        return _rows(Path(path))
    except (XippiosError, OSError):
        raise
    except Exception as error:  # xlrd raises more than its own errors on a corrupt file
        _refuse(f"not a workbook xlrd reads: {type(error).__name__}: {error}", str(path))


def _titles(sheet: xlrd.sheet.Sheet) -> list[str]:
    """The block titles of one page sheet, in sheet order."""
    found: list[str] = []
    for row in range(sheet.nrows):
        cells = sheet.row(row)
        texts = [
            (column, str(cell.value))
            for column, cell in enumerate(cells[:_TITLE_COLUMNS])
            if cell.ctype == xlrd.XL_CELL_TEXT and str(cell.value).strip()
        ]
        if not texts:
            continue
        column, text = texts[0]
        if _MARKET_YEAR.search(text):
            continue
        if any(
            cell.ctype == xlrd.XL_CELL_TEXT and _MARKET_YEAR.search(str(cell.value))
            for cell in cells[column + 1 :]
        ):
            found.append(text)
    return found


def _block_titles(path: Path) -> dict[int, list[str]]:
    """The block titles of the workbook at ``path``; ``read_block_titles`` is its door."""
    with xlrd.open_workbook(str(path), logfile=io.StringIO(), on_demand=True) as book:
        sheets = book.sheet_names()
        return {
            page: _titles(book.sheet_by_name(f"Page {page}"))
            for page in BLOCK_PAGES
            if f"Page {page}" in sheets
        }


def read_block_titles(path: str | PathLike[str]) -> dict[int, list[str]]:
    """The block titles of pages 12 to 15 in a WASDE release's XLS, by printed page number.

    The text of each block's header row in the first of its columns 0 to 4 that holds
    text, verbatim, in sheet order, e.g. ``{12: ["FEED GRAINS", "CORN"], 13: ["SORGHUM",
    "BARLEY", "OATS"], ...}``; a page whose sheet the workbook lacks has no entry. The
    rules are this module's docstring; ``parse.wasde_xml.parse_wasde_xml`` takes the
    answer as its ``block_titles``.

    Args:
        path: The XLS file as ESMIS serves it, e.g. ``"wasde1026.xls"``.

    Raises:
        ValidationError: The file is no workbook xlrd reads (any error xlrd raises on it,
            its class and text named). An ``OSError``, a file that cannot be opened,
            passes as raised.
    """
    try:
        return _block_titles(Path(path))
    except (XippiosError, OSError):
        raise
    except Exception as error:  # xlrd raises more than its own errors on a corrupt file
        _refuse(f"not a workbook xlrd reads: {type(error).__name__}: {error}", str(path))


def _page(record: WasdeRecord) -> int | None:
    """The printed page of a record, from its ``page_title``: 12 for ``" WASDE - 676 - 12"``."""
    number = _PAGE_NUMBER.search(record.page_title)
    return int(number.group(1)) if number else None


def unit_pages(records: Iterable[WasdeRecord]) -> list[int]:
    """The pages of ``UNIT_PAGES`` that hold one of ``records``, in order: ``read_units``'s."""
    held = {_page(record) for record in records}
    return [page for page in UNIT_PAGES if page in held]


def _text(text: str) -> str:
    """A text as both files print it: the XML breaks a line with CR LF, a cell with LF."""
    return text.replace("\r\n", "\n")


def _printed(cell: xlrd.sheet.Cell) -> str:
    """A cell's text, a number's digits (``2025`` for ``2025.0``), or ``""``."""
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        return repr(cell.value).removesuffix(".0")
    return _text(str(cell.value)) if cell.ctype == xlrd.XL_CELL_TEXT else ""


def _value_cells(sheet: xlrd.sheet.Sheet, records: Sequence[WasdeRecord]) -> list[_Place]:
    """The cells that hold a value, row by row; the module's docstring gives the rule."""
    years = {record.market_year_label for record in records if record.market_year_label}
    texts = {_text(record.value) for record in records if record.value}

    def only_years(cells: Sequence[xlrd.sheet.Cell]) -> bool:
        return all(_printed(c) in years for c in cells if c.ctype == xlrd.XL_CELL_NUMBER)

    year_columns = {column for column in range(sheet.ncols) if only_years(sheet.col(column))}
    found: list[_Place] = []
    for row in range(sheet.nrows):
        cells = sheet.row(row)
        first = next((_printed(cell) for cell in cells if _printed(cell).strip()), "")
        if first.strip().lower() == "filler":
            continue
        year_row = only_years(cells)
        for column, cell in enumerate(cells):
            if cell.ctype == xlrd.XL_CELL_NUMBER:
                if not (year_row or column in year_columns):
                    found.append((row, column))
            elif cell.ctype == xlrd.XL_CELL_TEXT and _printed(cell) in texts:
                found.append((row, column))
    return found


def _holds(cell: xlrd.sheet.Cell, record: WasdeRecord) -> bool:
    """Whether the cell prints the record's value: its number, or its text."""
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        return record.value_number == Decimal(repr(cell.value))
    return _printed(cell) == _text(record.value)


def _joins(before: str, text: str) -> bool:
    """Whether ``text`` goes on with the unit of the cell ``before`` it in a unit row."""
    return before.endswith((" ", ",")) or text.startswith(" ") or before.strip() in _SIZES


def _unit_rows(
    sheet: xlrd.sheet.Sheet, records: Sequence[WasdeRecord], places: Sequence[_Place]
) -> dict[int, list[_Unit]]:
    """The rows that hold a unit, each with its units, left to right."""
    value_rows = {row for row, _ in places}
    columns = sorted({column for _, column in places})
    labels = {
        _text(text)
        for record in records
        for text in (
            record.market_year,
            record.forecast_month,
            record.attribute,
            record.attribute_group,
            record.commodity,
            record.region,
        )
        if text
    }
    rows: dict[int, list[_Unit]] = {}
    for row in range(sheet.nrows):
        if row in value_rows:
            continue
        cells = [
            (column, text)
            for column in columns
            if column < sheet.ncols
            and sheet.cell(row, column).ctype == xlrd.XL_CELL_TEXT
            and (text := _printed(sheet.cell(row, column))).strip()
            and text.strip().lower() != "filler"
            and text not in labels
        ]
        units: list[list[tuple[int, str]]] = []
        for column, text in cells:
            if units and _joins(units[-1][-1][1], text):
                units[-1].append((column, text))
            else:
                units.append([(column, text)])
        if units:
            rows[row] = [
                (
                    frozenset(column for column, _ in unit),
                    None
                    if len(unit) == 1 and unit[0][1].strip() in _SIZES
                    else " ".join(text.strip() for _, text in unit),
                )
                for unit in units
            ]
    return rows


def _over(rows: Mapping[int, Sequence[_Unit]], place: _Place) -> str | None:
    """The unit printed over the value at ``place``: the module's docstring gives the rule."""
    row, column = place
    above = [unit_row for unit_row in rows if unit_row < row]
    if not above:
        return None
    units = rows[max(above)]
    if len(units) == 1:
        return units[0][1]
    own = [text for columns, text in units if column in columns]
    if own:
        return own[0]
    across = [text for columns, text in units if len(columns) > 1]
    return across[0] if len(across) == 1 else None


def _indent(text: str | None) -> int:
    """The spaces that a label prints before its first word."""
    return 0 if text is None else len(text) - len(text.lstrip(" "))


def _units(sheet: xlrd.sheet.Sheet, records: Sequence[WasdeRecord]) -> list[str | None] | None:
    """The unit of each of a page's records, in order; ``None`` where its values are not theirs."""
    shown = [index for index, record in enumerate(records) if record.value]
    places = _value_cells(sheet, records)
    if len(places) != len(shown) or not all(
        _holds(sheet.cell(*place), records[index])
        for index, place in zip(shown, places, strict=True)
    ):
        return None
    rows = _unit_rows(sheet, records, places)
    found: list[str | None] = [None] * len(records)
    others: dict[_Place, int] = {}  # a cell of a row in a unit of its own: that row's indent
    for index, (row, column) in zip(shown, places, strict=True):
        record = records[index]
        indent = _indent(record.attribute)
        below = others.get((row - 1, column))
        if record.attribute_label and _OTHER_UNIT.search(record.attribute_label):
            others[row, column] = indent
        elif below is not None and indent > below:
            others[row, column] = below
        else:
            found[index] = _over(rows, (row, column))
    return found


def _read_units(path: Path, records: Iterable[WasdeRecord]) -> dict[int, list[str | None]]:
    """The units of the workbook at ``path``; ``read_units`` is its door."""
    by_page: dict[int, list[WasdeRecord]] = defaultdict(list)
    for record in records:
        page = _page(record)
        if page in UNIT_PAGES:
            by_page[page].append(record)
    found: dict[int, list[str | None]] = {}
    with xlrd.open_workbook(str(path), logfile=io.StringIO(), on_demand=True) as book:
        sheets = book.sheet_names()
        for page in sorted(by_page):
            if f"Page {page}" in sheets:
                units = _units(book.sheet_by_name(f"Page {page}"), by_page[page])
                if units is not None:
                    found[page] = units
    return found


def read_units(
    path: str | PathLike[str], records: Iterable[WasdeRecord]
) -> dict[int, list[str | None]]:
    """The unit the workbook prints over each value of the U.S. pages, by printed page.

    For each page of ``UNIT_PAGES`` that ``records`` hold and the workbook has a sheet of,
    the unit of each of the page's records in their order, ``None`` where it prints none for
    it, e.g. ``{12: ["Million Acres", ..., None], ...}``; a page whose sheet does not print
    its records' values, in their order, has no entry. The rules are this module's docstring;
    ``parse.wasde_xml.parse_wasde_xml`` takes the answer as its ``units``.

    Args:
        path: The XLS file as ESMIS serves it, e.g. ``"wasde1026.xls"``.
        records: The records of the same release's XML, as ``parse_wasde_xml`` reads them.

    Raises:
        ValidationError: The file is no workbook xlrd reads (any error xlrd raises on it,
            its class and text named). An ``OSError``, a file that cannot be opened,
            passes as raised.
    """
    try:
        return _read_units(Path(path), records)
    except (XippiosError, OSError):
        raise
    except Exception as error:  # xlrd raises more than its own errors on a corrupt file
        _refuse(f"not a workbook xlrd reads: {type(error).__name__}: {error}", str(path))
