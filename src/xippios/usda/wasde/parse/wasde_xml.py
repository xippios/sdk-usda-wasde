"""Parse a WASDE release's XML into one record per value, complete in itself (sdk-core ADR-0020).

The file is the tables of printed pages 8 to 37 as an XML export of a reporting tool
(``docs/upstream/OBSERVED.md``): a root ``<Report Name="wasde">`` holds one ``<srNN>`` per
page, each one ``<Report>`` whose attributes are the page's (``Name``, ``Report_Month``,
``page_title``, ``sub_report_title``, ``sub_report_subtitle``, ``sub_report_footer`` and
their numbered twins), whose children are the page's report items (``matrix1`` to
``matrix6``, ``table1`` to ``table4``). Inside an item, group elements carry the labels
of the rows and columns as attributes, and the values sit at the end of each path.

One generic walker reads every page: it never looks at an element's name, only at the
names of its attributes, which it sorts into five kinds. The vocabulary is the one the
October 2026 file uses, its counts in ``OBSERVED.md``, with the names of the three older
forms (below):

- **dimensions**, the labels a value carries: ``commodity_headerN``; ``region_headerN``;
  ``commodityN``, ``mN_commodityN``, ``commodity``; ``regionN``, ``region``;
  ``market_yearN``, ``mN_market_yearN``; ``forecast_monthN``, ``mN_forecast_monthN``,
  ``wb_forecast_month_desc``; ``attributeN``, ``mN_attributeN``, ``attr_desc``,
  ``attribute``; ``attribute_groupN`` (the class columns of page 11's wheat-by-class
  table). Each is set by the attribute wherever it sits on the value's path, whatever
  the element is called: page 11's second matrix carries ``attribute2`` on
  ``m2_month_group`` and ``forecast_month2`` on ``m2_attribute_group``;
- **values**: ``cell_valueN``, ``mN_cell_valueN`` and ``wb_value`` on a ``<Cell>``, one
  record each; on the reliability pages 35 to 37 the seven statistics
  ``root_mean_square_error``, ``confidence_interval``, ``average``, ``smallest``,
  ``largest``, ``below_final`` and ``above_final`` (with the table index on page 37),
  one record each, ``statistic`` naming it, and in the two oldest forms
  ``average_percent``, ``average_difference``, ``max_below`` and ``max_above`` in place of
  the first five;
- **units**: ``mN_unit_descrN``, ``mN_unit_descriptionN`` and ``mN_Unit_DescriptionN``,
  and the reliability tables' ``commodity_label``;
- **layout**, attributes that hold no label of a value: ``TextboxN``, ``textboxN``,
  ``FormatFillerN``, ``ReportFillerN``, ``mN_fillerN``, ``mN_formatfillerN``,
  ``commodity_attributeN`` and ``mN_attribute_titleN``;
- **the page's attributes** on the page's ``<Report>``, and ``sub_report_footer`` on a
  reliability table.

Any other attribute of a page's ``<Report>`` or of an element inside it raises
``ValidationError`` naming the page, the element and the attribute, as does a dimension
met twice on one path: a layout change upstream breaks the parser loudly, never
silently (sdk-core ADR-0020, consequences). So does a file that is not well-formed XML, whose
root is neither ``<Report Name="wasde">`` with no other attribute nor July 2010's, or that has
a page whose ``<srNN>`` does not hold exactly one ``<Report>`` or whose ``page_title`` names
no report and page number.

**Read whole.** Asked for ``pages``, as the tasks ask a month's file for ``PAGES``, the parser
reads the file whole or refuses it, never a part of its pages. It then refuses, beside the
above, a file that does not hold exactly those pages, naming those it lacks, that holds no
page, a page twice or out of order, or a text outside an attribute, and a page whose
``<srNN>`` has an attribute or is another page's than its ``page_title`` names, whose
``<Report>`` holds no report item, or that has a report item that gives no value or a row of
pages 35 to 37 whose statistics are not all of today's seven or all of the older six
(``_ROWS``). Every file read holds all this (``OBSERVED.md``). Without ``pages`` the parser
reads what the file holds, a sample cut to some pages among them, as 0.3.0 read it, so a file
that it answered is answered alike (https://github.com/xippios/sdk-core/issues/657). What
it cannot notice either way is a value or a label under a name of the layout, which reads as
one of the layout's own texts and empty cells that every file holds, and a row or a row group
left out, which leaves its table shorter.

**The three older forms** (``OBSERVED.md``, "Older and revised files"). Each difference is
read where it stands, whatever else the file has:

- the first file, July 2010's, writes every element in the namespace ``wasde``, which is left
  out, with an ``xsi:schemaLocation`` on its root, and names the root and each page with
  ``name`` for ``Name``;
- until April 2011 at least pages 35 to 37 have the four other statistics above;
- until July 2015 the ``<Report>`` of pages 35 to 37 holds the page's name alone, and its
  first report item states the rest (``_ON_FIRST_ITEM``): the month as ``ReportDate``,
  ``m1_ReportDate`` or ``Textbox1``, the page's title as ``sub_report_header``, the table's
  title and subtitle under their own names, and the notes as ``page1_notes`` or ``footnote``.
  They are read as the page's, so the page's other tables take them too.

**The record** (``WasdeRecord``; sdk-core ADR-0060, decision 7). A field holds the text as
printed under upstream's name, a dimension that the pages spell several ways folded into
one field as https://github.com/xippios/sdk-usda-wasde/pull/3 decided (``attr_desc`` into
``attribute``, ``wb_forecast_month_desc`` into ``forecast_month``, every value into
``value``). Where the value's path states no region, ``commodity_headerN``, which heads
the matrices of pages 8 to 10 with their region (``World``, ``United States``), gives it;
where it states no market year, ``region_headerN``, which heads the matrices of the world
pages 18 to 30 with their year (``2025/26 Est.``), gives it. Beside each label stands its
``_label`` (``label``): line breaks and runs of spaces collapsed to one space, outer
spaces dropped, and every mark left out, a mark being a word of ``N/``, ``/N`` or
asterisks, or the asterisks that end a word; a market year's ``_label`` leaves its status,
``Est.`` or ``Proj.``, out with its parentheses, which ``market_year`` keeps.
``page_title`` stands as printed, and ``page_title_number`` beside it is the report's number,
the first that it prints (``676`` for ``" WASDE - 676 - 12"``).

**Titles, subtitles and footers.** A page's titles are its ``sub_report_title``,
``sub_report_title2`` and ``sub_report_title3``, those present, in that order; its
subtitles likewise; its footers its ``sub_report_footer``, ``sub_report_footer2`` and
``sub_report_footer3``, then the ``sub_report_footer`` of its items, those present.
Each kind is given to the page's report items in document order: one text goes to every
item, N texts to N items one each, none leaves the field ``None``; any other count
raises ``ValidationError``. Pages 9, 11, 16, 31 and 33 of October 2026 have two titles
for two items, and page 37's one footer, on ``table4``, goes to its four tables.

**A commodity or a region that the path does not state** (sdk-core ADR-0060, decision 7, its
one exception, amendment 2026-11-29). Where the value's path states no region, the region
that starts the table's title, ``U.S.``, ``Mexico`` or ``World`` (not ``World and U.S.``), is
the record's region, ``region_source`` ``"title"``. Where it states no commodity:

- on the four pages whose title names several commodities, the keys of ``LAYOUT``
  (pages 12 to 15), the Nth table's commodity is the Nth block title that the same
  release's XLS prints on the page's sheet (``block_titles``, read by
  ``parse.wasde_xls.read_block_titles``), ``commodity_source`` ``"xls"``, where the sheet
  prints as many as the page has tables; else the Nth commodity of the page's title in
  ``LAYOUT``, ``"layout"``, where the page has as many tables as ``LAYOUT`` names; a page
  with another count raises ``ValidationError``;
- elsewhere, the commodity the title names, ``"title"``: the words between its region and
  ``Supply and Use`` (``by Class:`` left out), as in ``"U.S. Wheat Supply and Use  1/"``,
  or after ``World and U.S. Supply and Use for``, as in ``"... for Cotton  1/"``;
- else none, as on page 34, ``"U.S. Dairy Prices"``.

**Units.** ``unit`` carries only what the file states for the row or the page
(https://github.com/xippios/sdk-usda-wasde/pull/3): on the reliability pages ``average``,
``smallest`` and ``largest``, and the oldest forms' ``average_difference``, ``max_below``
and ``max_above``, take the nearest ``commodity_label`` of their table at or before them; on a
page whose XML holds no unit attribute a table value takes its table's
``sub_report_subtitle`` as printed (pages 8 to 10 and 18 to 30). A page whose XML holds
unit attributes, the U.S. pages, states none for a row, since the XML repeats every unit
row in every row group of a matrix and keeps no trace of which the page prints before which
rows (``OBSERVED.md``): there a table value takes the unit that the same release's XLS
prints over it (``units``, read by ``parse.wasde_xls.read_units``), ``unit_source``
``"xls"``, where that page's sheet gives one unit or ``None`` for each of the page's values,
in their order, and else it stays ``None``. A unit keeps its mark, page 32's ``"Million
Pounds /4"``, which gives the record a footnote ``on`` ``"unit"``. A subtitle that a value
does not take as its unit stands among its footnotes (below).

**Values.** ``value`` is the attribute's text as printed; ``value_number`` its number
(core's ``parse_decimal``), its thousands separators and its marks left out, ``None``
where the rest holds no finite number. October 2026 prints 6543 values: 6513 numbers,
six with the asterisks page 17 explains (``"10.45 *"``, ``"776 **"``), whose number is
read (https://github.com/xippios/sdk-usda-wasde/issues/22), and 24 footnote marks on
pages 26 and 27 in place of a value (``"3/"``).

**Footnotes.** A table's footer is read into its notes: the text before its first mark,
the table's note (``"Note: Totals may not add due to rounding."``), and for each mark,
``N/`` or asterisks where a word starts, the text up to the next mark; a year in a note,
``22/23- 2.3``, is no mark. A record carries the table's note, then a ``WasdeFootnote``
for each mark of its table, commodity, region, market year, forecast month, row label,
class, unit and value, in that order, with the note of the same mark, ``N/`` and ``/N``
alike, or ``None`` where the footer has none. After them a record carries its table's
subtitle where its value does not take the subtitle as its unit, as a note without a mark,
``on`` ``"table"``, as printed but for the spaces around it, then a ``WasdeFootnote`` for each
mark the subtitle carries, with its note as above, ``on`` ``"table"`` too. So page 14's
records say their basis, ``(Rough Equivalent of Rough and Milled Rice)``, which their page,
one with unit rows, never reads as a unit (https://github.com/xippios/sdk-usda-wasde/issues/76),
and the statistics of pages 35 to 37 until April 2011 at least the years that they cover,
``Differences between projected & final estimate, 1981/82-2009/10 1/``, ``2/`` on page 37,
with the note of its mark, which page 35 leaves to page 36
(https://github.com/xippios/sdk-usda-wasde/issues/85).
The footnotes before the subtitle's are those that 0.3.0 gave, in its order.
"""

import re
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Collection, Container, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from functools import cache
from os import PathLike
from pathlib import Path
from typing import NoReturn, get_args

from xippios.core import ValidationError, parse_decimal

from xippios.usda.wasde._client import SOURCE
from xippios.usda.wasde.models import (
    CommoditySource,
    FootnoteOn,
    RegionSource,
    UnitSource,
    WasdeFootnote,
    WasdeRecord,
)

__all__ = ["LAYOUT", "PAGES", "label", "marks", "parse_wasde_xml"]

FILE_KIND = "wasde.xml"
"""The file kind, as messages name it."""

PAGES = range(8, 38)
"""The printed pages of a month's XML, 8 to 37, each one ``<srNN>``, in this order: every file
read holds all 30 (``OBSERVED.md``), and the tasks ask a month's file for them."""

LAYOUT: Mapping[str, tuple[str, ...]] = {
    "U.S. Feed Grain and Corn Supply and Use": ("FEED GRAINS", "CORN"),
    "U.S. Sorghum, Barley, and Oats Supply and Use": ("SORGHUM", "BARLEY", "OATS"),
    "U.S. Rice Supply and Use": ("TOTAL RICE", "LONG-GRAIN RICE", "MEDIUM & SHORT-GRAIN RICE"),
    "U.S. Soybeans and Products Supply and Use (Domestic Measure)": (
        "SOYBEANS",
        "SOYBEAN OIL",
        "SOYBEAN MEAL",
    ),
}
"""The fixed table of the report's layout: the commodity of each table of pages 12 to 15.

Keyed by the page's title as read (``label``), each the commodities of the page's tables
in their order, as the XLS's block titles print them; the count of each, two, three,
three and three, is the guard: a page of one of these titles with another count of tables
is refused. A record reads it only where the release's XLS does not give the page as many
block titles as it has tables (sdk-core ADR-0060, decision 7, amendment 2026-11-29; the
maintainer's decisions of 2026-11-23 and 2026-11-27); the offline tests hold it against the
block titles that ``docs/upstream/OBSERVED.md`` lists and against the XLS sample, and the
live suite against the latest XLS (sdk-core ADR-0061, decision 12)."""

_DIMENSIONS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("commodity_header", re.compile(r"commodity_header\d+")),
    ("region_header", re.compile(r"region_header\d+")),
    ("commodity", re.compile(r"(?:m\d+_)?commodity\d*")),
    ("region", re.compile(r"region\d*")),
    ("market_year", re.compile(r"(?:m\d+_)?market_year\d+")),
    ("forecast_month", re.compile(r"(?:m\d+_)?forecast_month\d+|wb_forecast_month_desc")),
    ("attribute", re.compile(r"(?:m\d+_)?attribute\d*|attr_desc")),
    ("attribute_group", re.compile(r"attribute_group\d+")),
)
_CELL_VALUE = re.compile(r"(?:m\d+_)?cell_value\d+|wb_value")
_STATISTIC = re.compile(
    r"(root_mean_square_error|confidence_interval|average|smallest|largest|below_final"
    r"|above_final|average_percent|average_difference|max_below|max_above)\d*"
)
_ROWS: Mapping[str, tuple[str, ...]] = {
    "today's seven": (
        "root_mean_square_error",
        "confidence_interval",
        "average",
        "smallest",
        "largest",
        "below_final",
        "above_final",
    ),
    "the older six": (
        "average_percent",
        "average_difference",
        "max_below",
        "max_above",
        "below_final",
        "above_final",
    ),
}
"""The statistics that a row of pages 35 to 37 gives, all of one of the two, each once, in every
file read (``OBSERVED.md``): today's, and those of the files from July 2010 to April 2011 at
least."""
_UNIT = re.compile(r"m\d+_(?:unit_descr|unit_description|Unit_Description)\d+")
_COMMODITY_LABEL = "commodity_label"
_LABELLED_STATISTICS = frozenset(
    {"average", "smallest", "largest", "average_difference", "max_below", "max_above"}
)
"""The statistics in the unit a reliability table's ``commodity_label`` names, which the
workbook prints over their columns: the last three are the two oldest forms'."""
_LAYOUT = re.compile(
    r"[Tt]extbox\d+|FormatFiller\d+|ReportFiller\d+|m\d+_filler\d+|m\d+_formatfiller\d+"
    r"|commodity_attribute\d+|m\d+_attribute_title\d+"
)
_TITLE = re.compile(r"sub_report_title(\d*)")
_SUBTITLE = re.compile(r"sub_report_subtitle(\d*)")
_FOOTER = re.compile(r"sub_report_footer(\d*)")
_PAGE_FIELDS = ("Name", "Report_Month", "page_title")
_ON_FIRST_ITEM: Mapping[str, str] = {
    "ReportDate": "Report_Month",
    "m1_ReportDate": "Report_Month",
    "Textbox1": "Report_Month",
    "sub_report_header": "page_title",
    "sub_report_title": "sub_report_title",
    "sub_report_subtitle": "sub_report_subtitle",
    "page1_notes": "sub_report_footer",
    "footnote": "sub_report_footer",
}
"""The attributes by which the first report item of pages 35 to 37 states its page's until
July 2015, each with the page's own name for it (``OBSERVED.md``)."""
_MONTH = re.compile(r"[A-Z][a-z]+ \d{4}")
_NAMESPACE = "{wasde}"
"""The namespace of every element of July 2010's file, as ``ElementTree`` writes it."""
_SCHEMA = "{http://www.w3.org/2001/XMLSchema-instance}schemaLocation"
_PAGE_TITLE = re.compile(r"WASDE\s*-\s*(\d+)\s*-\s*(\d+)")

_MARK = re.compile(r"\d{1,2}/|/\d{1,2}|\*+")
"""A word that is a footnote's mark: ``1/``, ``/2`` or asterisks."""
_ENDING_STARS = re.compile(r"(?<=[^*])\*+$")
"""The asterisks that end a word, as in ``IV*``: a mark too."""
_FOOTER_MARK = re.compile(r"(?<!\S)(?:(\d{1,2})/(?!\d)|(\*+))")
"""A mark in a footer, where a word starts: ``1/ Aggregate ...``, ``2/Includes``, ``* For``.

No mark is a year, ``22/23- 2.3``, which a digit follows."""
_STATUS = re.compile(r"(?P<year>.*?)\s*\(?(?P<status>Est\.|Proj\.)\)?")
_TITLED = re.compile(
    r"(?P<region>U\.S\.|Mexico|World)\s+(?P<commodity>(?!and\s).+?)(?:\s+by\s+Class:)?"
    r"\s+Supply\s+and\s+Use\b"
)
_FOR = re.compile(
    r"World\s+and\s+U\.S\.\s+Supply\s+and\s+Use\s+for\s+(?P<commodity>[^,]+?)(?:,|\s+\d|\s*$)"
)
_TITLE_REGION = re.compile(r"(U\.S\.|Mexico|World)(?=\s)(?!\s+and\s)")
_ON: tuple[FootnoteOn, ...] = get_args(FootnoteOn)


def _refuse(message: str, raw: object) -> NoReturn:
    """Raise the family's ``ValidationError`` for the file, without a chained cause."""
    raise ValidationError(f"{FILE_KIND}: {message}", raw=raw, source=SOURCE) from None


def _words(text: str) -> list[tuple[str, str]]:
    """Each word of ``text`` as a pair: the word without its marks, and its mark or ``""``."""
    found = []
    for word in text.split():
        if _MARK.fullmatch(word):
            found.append(("", word))
        elif stars := _ENDING_STARS.search(word):
            found.append((word[: stars.start()], stars.group(0)))
        else:
            found.append((word, ""))
    return found


def label(text: str | None) -> str | None:
    r"""A printed text as read: runs of spaces and line breaks collapsed, marks left out.

    ``"Total /2\r\nDomestic"`` gives ``"Total Domestic"``, ``"        Argentina"`` gives
    ``"Argentina"``, ``"World  3/"`` gives ``"World"``; ``None`` gives ``None``.
    """
    if text is None:
        return None
    return " ".join(word for word, _ in _words(text) if word)


def marks(text: str | None) -> list[str]:
    """The footnote marks a printed text carries, in order: ``"Total /2 Use 3/"`` gives two."""
    return [] if text is None else [mark for _, mark in _words(text) if mark]


def _key(mark: str) -> str:
    """A mark's number, or its asterisks: ``"2/"`` and ``"/2"`` both give ``"2"``."""
    return mark.strip("/")


@cache
def _notes(footer: str | None) -> tuple[str | None, Mapping[str, str]]:
    """A footer's note before its first mark, and the text of each mark, by its number."""
    if footer is None:
        return None, {}
    found = list(_FOOTER_MARK.finditer(footer))
    lead = footer[: found[0].start()] if found else footer
    texts: dict[str, str] = {}
    for index, match in enumerate(found):
        end = found[index + 1].start() if index + 1 < len(found) else len(footer)
        texts.setdefault(match.group(1) or match.group(2), footer[match.end() : end].strip())
    return lead.strip() or None, texts


@dataclass(frozen=True)
class _Item:
    """What every record of one report item shares: its page's labels and its own."""

    report: str
    element: str
    page_title: str
    page_title_number: int
    report_month: str
    table: str
    footer: str | None
    unit: str | None
    subtitle: str | None
    region: str | None
    commodity: tuple[str, CommoditySource] | None


@dataclass
class _Walk:
    """The walk of one report item: its records so far and the reliability unit carried.

    ``whole`` says that the file is read whole, its pages asked for: then a row whose
    statistics are not all of one kind of ``_ROWS`` is refused. ``units`` gives the unit that
    the XLS prints over each value of the page, in the file's order, shared by its items.
    """

    item: _Item
    whole: bool
    records: list[WasdeRecord] = field(default_factory=list)
    unit: str | None = None
    units: Iterator[str | None] | None = None


def _numbered(attributes: dict[str, str], pattern: re.Pattern[str]) -> list[str]:
    """The texts of ``name``, ``name2``, ``name3``... in ``attributes``, in that order."""
    found = [
        (int(m.group(1) or 1), text)
        for k, text in attributes.items()
        if (m := pattern.fullmatch(k))
    ]
    return [text for _, text in sorted(found)]


def _by_item(texts: list[str], items: int, kind: str, report: str) -> list[str | None]:
    """``texts`` given to ``items`` report items: one to all, N to N, none to none."""
    given: list[str | None] = list(texts)
    if not given:
        return [None] * items
    if len(given) == 1:
        return given * items
    if len(given) == items:
        return given
    _refuse(
        f"{report} has {len(texts)} {kind}s for {items} report items; a page gives one to "
        "every item or one to each",
        {"report": report, kind: texts},
    )


def _number(text: str) -> Decimal | None:
    """The printed value as a number, its marks left out; ``None`` where none is printed."""
    number = parse_decimal(text)
    if number is not None:
        return number
    rest = label(text)
    return parse_decimal(rest) if rest else None


def _year(text: str | None) -> str | None:
    """A printed market year as read, its status left out: ``"2025/26 (Est.) "`` reads 2025/26."""
    read = label(text)
    if read is None:
        return None
    status = _STATUS.fullmatch(read)
    return read if status is None else status.group("year")


def _footnotes(
    item: _Item, texts: Mapping[FootnoteOn, str | None], subtitle: str | None
) -> list[WasdeFootnote]:
    """The table's note, a footnote for each mark of the record's texts, then ``subtitle``.

    The marks are read field by field; ``subtitle`` is the table's subtitle where the value
    does not take it as its unit, followed by a footnote for each of its marks.
    """
    note, notes = _notes(item.footer)
    found = [WasdeFootnote(on="table", mark=None, text=note)] if note else []
    for on in _ON:
        for mark in marks(texts.get(on)):
            found.append(WasdeFootnote(on=on, mark=mark, text=notes.get(_key(mark))))
    printed = (subtitle or "").strip()
    if printed:
        found.append(WasdeFootnote(on="table", mark=None, text=printed))
        for mark in marks(printed):
            found.append(WasdeFootnote(on="table", mark=mark, text=notes.get(_key(mark))))
    return found


def _record(
    item: _Item,
    labels: Mapping[str, str],
    statistic: str | None,
    unit: tuple[str | None, UnitSource | None],
    value: str,
) -> WasdeRecord:
    """One value's record from its item, the labels of its path and its unit with its source.

    A table value whose item carries a unit takes the table's subtitle as that unit; any other
    value, a statistic or a value of a page with unit rows, carries the subtitle as a note.
    """
    region = labels.get("region", labels.get("commodity_header"))
    region_source: RegionSource | None = None
    if region is None and item.region is not None:
        region, region_source = item.region, "title"
    market_year = labels.get("market_year", labels.get("region_header"))
    commodity = labels.get("commodity")
    source: CommoditySource | None = None
    if commodity is None and item.commodity is not None:
        commodity, source = item.commodity
    texts: dict[FootnoteOn, str | None] = {
        "table": item.table,
        "commodity": commodity if source is None else None,
        "region": region,
        "market_year": market_year,
        "forecast_month": labels.get("forecast_month"),
        "attribute": labels.get("attribute"),
        "attribute_group": labels.get("attribute_group"),
        "unit": unit[0],
        "value": value,
    }
    return WasdeRecord(
        page_title=item.page_title,
        page_title_number=item.page_title_number,
        report_month=item.report_month,
        table=item.table,
        table_label=label(item.table) or "",
        commodity=commodity,
        commodity_label=label(commodity),
        commodity_source=source,
        region=region,
        region_label=label(region),
        region_source=region_source,
        market_year=market_year,
        market_year_label=_year(market_year),
        forecast_month=labels.get("forecast_month"),
        attribute=labels.get("attribute"),
        attribute_label=label(labels.get("attribute")),
        attribute_group=labels.get("attribute_group"),
        attribute_group_label=label(labels.get("attribute_group")),
        statistic=statistic,
        unit=unit[0],
        unit_label=label(unit[0]),
        unit_source=unit[1],
        value=value,
        value_number=_number(value),
        footnotes=_footnotes(
            item, texts, None if statistic is None and item.unit is not None else item.subtitle
        ),
    )


def _walk(
    element: ET.Element, labels: dict[str, str], walk: _Walk, *, read: Container[str] = ()
) -> None:
    """Read ``element`` and its descendants: their labels, their values, the unit carried.

    ``read`` names the attributes of the report item itself that the page has read: its
    ``sub_report_footer``, and what an older form states there for the page.
    """
    labels = dict(labels)
    values: list[tuple[str | None, str]] = []
    for name, text in element.attrib.items():
        if name in read:
            continue
        dimension = next((key for key, pattern in _DIMENSIONS if pattern.fullmatch(name)), None)
        if dimension is not None:
            if dimension in labels:
                _refuse(
                    f"{walk.item.report} {walk.item.element}: <{element.tag}> sets {dimension} "
                    f"again with the attribute {name!r}; a value has one {dimension}",
                    {"report": walk.item.report, "element": element.tag, "attribute": name},
                )
            labels[dimension] = text
        elif _CELL_VALUE.fullmatch(name):
            values.append((None, text))
        elif statistic := _STATISTIC.fullmatch(name):
            values.append((statistic.group(1), text))
        elif name == _COMMODITY_LABEL:
            if text:
                walk.unit = text
        elif not (_UNIT.fullmatch(name) or _LAYOUT.fullmatch(name)):
            _refuse(
                f"{walk.item.report} {walk.item.element}: unknown attribute {name!r} on "
                f"<{element.tag}>: not a label, a value, a unit or a filler of the layout the "
                "parser knows "
                "(docs/upstream/OBSERVED.md)",
                {"report": walk.item.report, "element": element.tag, "attribute": name},
            )
    if walk.whole:
        _statistics(walk, element, [name for name, _ in values if name is not None])
    for statistic_name, text in values:
        printed = next(walk.units, None) if walk.units is not None else None
        source: UnitSource | None = None
        if statistic_name is not None:
            unit = walk.unit if statistic_name in _LABELLED_STATISTICS else None
        elif walk.item.unit is not None or printed is None:
            unit = walk.item.unit
        else:
            unit, source = printed, "xls"
        walk.records.append(_record(walk.item, labels, statistic_name, (unit, source), text))
    for child in element:
        _walk(child, labels, walk)


def _statistics(walk: _Walk, element: ET.Element, found: list[str]) -> None:
    """Refuse a row whose statistics are not all of one kind of ``_ROWS``, each once."""
    if not found or any(sorted(found) == sorted(row) for row in _ROWS.values()):
        return
    name, row = max(_ROWS.items(), key=lambda pair: len(set(pair[1]) & set(found)))
    lacks = [statistic for statistic in row if statistic not in found]
    more = list((Counter(found) - Counter(row)).elements())
    differs = [f"lacks {lacks}"] if lacks else []
    differs += [f"has {more}"] if more else []
    _refuse(
        f"{walk.item.report} {walk.item.element}: <{element.tag}> gives the statistics {found}, "
        "where a row of pages 35 to 37 gives today's seven or the older six: against "
        f"{name} it {' and '.join(differs)}",
        {"report": walk.item.report, "element": element.tag, "statistics": found},
    )


def _texts(name: str, holder: ET.Element) -> None:
    """Refuse a text in the page or after it: every file states all in attributes."""
    for node in holder.iter():
        if node.text is not None and node.text.strip():
            _refuse(
                f"{name}: <{node.tag}> holds the text {node.text.strip()!r}, where the file "
                "states every value and label in an attribute",
                {"report": name, "element": node.tag},
            )
        if node.tail is not None and node.tail.strip():
            _refuse(
                f"{name}: the text {node.tail.strip()!r} stands after <{node.tag}>, where the "
                "file states every value and label in an attribute",
                {"report": name, "element": node.tag},
            )


def _span(pages: Iterable[int]) -> str:
    """Page numbers in order, a run of more than three as one: ``"9 to 34, 37"``."""
    runs: list[list[int]] = []
    for page in sorted(pages):
        if runs and page == runs[-1][-1] + 1:
            runs[-1].append(page)
        else:
            runs.append([page])
    return ", ".join(
        f"{run[0]} to {run[-1]}" if len(run) > 3 else ", ".join(map(str, run)) for run in runs
    )


def _commodities(
    name: str, page: int, title: str, items: int, block_titles: Mapping[int, Sequence[str]]
) -> list[tuple[str, CommoditySource] | None]:
    """The commodity of each report item that the page's title or layout gives, if any."""
    read = label(title) or ""
    if read in LAYOUT:
        printed = list(block_titles.get(page, ()))
        if len(printed) == items:
            return [(text, "xls") for text in printed]
        layout = LAYOUT[read]
        if len(layout) != items:
            _refuse(
                f"{name}: the page titled {read!r} holds {items} tables, where the report's "
                f"layout has {len(layout)} ({', '.join(layout)}), and the release's XLS gave "
                f"{len(printed)} block titles for it; its commodities cannot be told",
                {"report": name, "tables": items, "layout": list(layout)},
            )
        return [(text, "layout") for text in layout]
    titled = _TITLED.match(title) or _FOR.match(title)
    if titled is None:
        return [None] * items
    return [(titled.group("commodity"), "title")] * items


def _named(attributes: Mapping[str, str]) -> dict[str, str]:
    """A ``<Report>``'s attributes, July 2010's ``name`` under the name of every later file."""
    return {("Name" if key == "name" else key): text for key, text in attributes.items()}


def _on_first_item(name: str, item: ET.Element) -> dict[str, str]:
    """The names under which ``item`` states its page's attributes, by the page's own names.

    Of the month's three the first that stands: ``Textbox1`` is a layout text elsewhere, so a
    text that is no month is refused.
    """
    stated: dict[str, str] = {}
    for key, page_key in _ON_FIRST_ITEM.items():
        if key in item.attrib:
            stated.setdefault(page_key, key)
    month = stated.get("Report_Month")
    if month is not None and not _MONTH.fullmatch(item.attrib[month]):
        _refuse(
            f"{name}: {month!r} on <{item.tag}> reads {item.attrib[month]!r}, not a month such as "
            "'October 2014', which a page without a Report_Month states there",
            {"report": name, "element": item.tag, "attribute": month},
        )
    return stated


def _page(
    holder: ET.Element,
    block_titles: Mapping[int, Sequence[str]],
    units: Mapping[int, Sequence[str | None]],
    *,
    whole: bool,
) -> tuple[int, list[WasdeRecord]]:
    """The printed number and the records of one page, ``<srNN>``, which holds one ``<Report>``.

    ``whole`` says that the file is read whole, its pages asked for: then the page is refused
    where its element has an attribute or is another page's, where it holds a text outside an
    attribute or no report item, or where a report item gives no value. ``units`` gives the
    page's units where it gives one for each of its values, and else none is read.
    """
    if whole and holder.attrib:
        _refuse(
            f"<{holder.tag}> has the attributes {sorted(holder.attrib)}, where a page's element "
            "has none",
            {"element": holder.tag},
        )
    reports = list(holder)
    if len(reports) != 1 or reports[0].tag != "Report":
        _refuse(
            f"<{holder.tag}> holds {[child.tag for child in reports]}, not one <Report>",
            {"element": holder.tag},
        )
    report = reports[0]
    items = list(report)
    attributes = _named(report.attrib)
    name = attributes.get("Name")
    if name is None:
        _refuse(f"<{holder.tag}>'s <Report> lacks ['Name']", {"element": holder.tag})
    if whole and not items:
        _refuse(f"{name}: the page's <Report> holds no report item", {"report": name})
    if whole:
        _texts(name, holder)
    stated = _on_first_item(name, items[0]) if items and set(attributes) == {"Name"} else {}
    attributes |= {page_key: items[0].attrib[key] for page_key, key in stated.items()}
    missing = [field for field in _PAGE_FIELDS if field not in attributes]
    if missing:
        _refuse(
            f"{name}: neither the page's <Report> nor its first item states {missing}",
            {"report": name, "element": holder.tag},
        )
    for key in attributes:
        if key not in _PAGE_FIELDS and not any(
            pattern.fullmatch(key) for pattern in (_TITLE, _SUBTITLE, _FOOTER)
        ):
            _refuse(
                f"{name}: unknown attribute {key!r} on the page's <Report>",
                {"report": name, "element": "Report", "attribute": key},
            )
    numbers = _PAGE_TITLE.search(attributes["page_title"])
    if numbers is None:
        _refuse(
            f"{name}: the page_title {attributes['page_title']!r} names no report and page "
            "number, as 'WASDE - 676 - 12' does",
            {"report": name, "page_title": attributes["page_title"]},
        )
    titles = _numbered(attributes, _TITLE)
    if not titles:
        _refuse(f"{name}: the page's <Report> has no sub_report_title", {"report": name})
    footers = _numbered(attributes, _FOOTER)
    for child in items:
        footers += _numbered(dict(child.attrib), _FOOTER)
    tables = _by_item(titles, len(items), "title", name)
    subtitles = _by_item(_numbered(attributes, _SUBTITLE), len(items), "subtitle", name)
    footnotes = _by_item(footers, len(items), "footer", name)
    unit_rows = any(_UNIT.fullmatch(key) for node in report.iter() for key in node.attrib)
    page = int(numbers.group(2))
    if whole and holder.tag != f"sr{page:02d}":
        _refuse(
            f"{name}: <{holder.tag}> holds the page_title {attributes['page_title']!r}, page "
            f"{page}, which stands in <sr{page:02d}>",
            {"report": name, "element": holder.tag, "page_title": attributes["page_title"]},
        )

    def read(given: Sequence[str | None] | None) -> list[WasdeRecord]:
        """The page's records, each taking the next of ``given`` as its unit where it has none."""
        shared = iter(given) if given is not None else None
        records: list[WasdeRecord] = []
        for index, child in enumerate(items):
            table = tables[index]
            assert table is not None  # titles is not empty
            same = [position for position, text in enumerate(tables) if text == table]
            commodity = _commodities(name, page, table, len(same), block_titles)[same.index(index)]
            region = _TITLE_REGION.match(table)
            walk = _Walk(
                _Item(
                    report=name,
                    element=child.tag,
                    page_title=attributes["page_title"],
                    page_title_number=int(numbers.group(1)),
                    report_month=attributes["Report_Month"],
                    table=table,
                    footer=footnotes[index],
                    unit=None if unit_rows else subtitles[index],
                    subtitle=subtitles[index],
                    region=region.group(1) if region else None,
                    commodity=commodity,
                ),
                whole,
                units=shared,
            )
            known = {key for key in child.attrib if _FOOTER.fullmatch(key)}
            if index == 0:
                known.update(stated.values())
            _walk(child, {}, walk, read=known)
            if whole and not walk.records:
                _refuse(
                    f"{name} {child.tag}: the report item gives no value: no cell_value, "
                    "wb_value or statistic of the layout the parser knows "
                    "(docs/upstream/OBSERVED.md)",
                    {"report": name, "element": child.tag},
                )
            records += walk.records
        return records

    given = units.get(page)
    records = read(given)
    if given is not None and len(given) != len(records):
        records = read(None)
    return page, records


def _root(path: Path, *, whole: bool) -> ET.Element:
    """The file's root, July 2010's namespace left out; any other root is refused.

    Where the file is read whole (``whole``), so is a root that holds a text before its first
    page.
    """
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        _refuse(f"not well-formed XML: {error}", str(path))
    attributes = _named(root.attrib)
    attributes.pop(_SCHEMA, None)
    if root.tag == f"{_NAMESPACE}Report":
        for element in root.iter():
            element.tag = element.tag.removeprefix(_NAMESPACE)
    if root.tag != "Report" or attributes != {"Name": "wasde"}:
        _refuse(
            f'the root is <{root.tag}> with {sorted(root.attrib)}, not <Report Name="wasde">',
            {"element": root.tag},
        )
    if whole and root.text is not None and root.text.strip():
        _refuse(
            f"the root holds the text {root.text.strip()!r}, where the file states every value "
            "and label in an attribute",
            {"element": root.tag},
        )
    return root


def parse_wasde_xml(
    path: str | PathLike[str],
    *,
    block_titles: Mapping[int, Sequence[str]] | None = None,
    units: Mapping[int, Sequence[str | None]] | None = None,
    pages: Collection[int] | None = None,
) -> list[WasdeRecord]:
    """Every value of a WASDE release's XML file, one record each, in the file's order.

    Pages in order, ``sr08`` to ``sr37``, and within a page its report items and their
    values in document order. The rules (the attribute vocabulary, the titles of a page
    with several, the commodity and region a path does not state, the units, the
    footnotes) are this module's docstring.

    Args:
        path: The XML file as ESMIS serves it, e.g. ``"wasde1026.xml"``, UTF-8 with a
            byte order mark.
        block_titles: The block titles the same release's XLS prints on the sheets of
            pages 12 to 15, by printed page number, as
            ``parse.wasde_xls.read_block_titles`` reads them, e.g. ``{12: ["FEED GRAINS",
            "CORN"], ...}``; ``None`` (the default) reads none, and those pages' records
            take their commodity from ``LAYOUT``.
        units: The unit the same release's XLS prints over each value of a U.S. page, by
            printed page, each page's in the order of its values, as
            ``parse.wasde_xls.read_units`` reads them, e.g. ``{12: ["Million Acres", ...]}``;
            a value takes its page's where the XML states it none, ``unit_source`` ``"xls"``,
            and a page with another count of units than values takes none. ``None`` (the
            default) reads none, and the U.S. pages' values have no unit.
        pages: The printed pages the file holds, each, e.g. ``PAGES``, pages 8 to 37, all
            of a month's file, as the tasks ask for them: the file is read whole or refused
            (this module's docstring, "Read whole"); ``None`` (the default) reads the pages
            the file holds, as of a sample cut to some, as 0.3.0 read them.

    Raises:
        ValidationError: The file is not well-formed XML, its root is not
            ``<Report Name="wasde">`` nor July 2010's, or it holds an attribute, a structure
            or a count of titles or tables the parser does not know; asked for ``pages``,
            also where it holds a text, a structure or a count of pages or statistics that
            no file read holds, or does not hold the pages asked for. The message names the
            page, the element and the attribute, or the pages it lacks.
    """
    records: list[WasdeRecord] = []
    read: list[int] = []
    whole = pages is not None
    for holder in _root(Path(path), whole=whole):
        page, found = _page(holder, block_titles or {}, units or {}, whole=whole)
        if whole and read and page <= read[-1]:
            _refuse(
                f"<{holder.tag}> follows <sr{read[-1]:02d}>, where a file holds each page once, "
                "in order",
                {"element": holder.tag},
            )
        read.append(page)
        records += found
    if pages is not None:
        if not read:
            _refuse("the file holds no page", str(path))
        lacks = sorted(set(pages) - set(read))
        more = sorted(set(read) - set(pages))
        if lacks or more:
            differs = [f"lacks {_span(lacks)}"] if lacks else []
            differs += [f"holds {_span(more)} besides"] if more else []
            _refuse(
                f"the file holds pages {_span(read)}, where {_span(pages)} were asked for: it "
                f"{' and '.join(differs)}",
                {"pages": read, "asked": sorted(pages)},
            )
    return records
