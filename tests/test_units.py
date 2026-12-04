r"""The units of the U.S. pages, which the XML states for no row and the XLS prints in place.

``read_units`` lays the sheets of October 2026's two XLS samples, ``Page 12`` to ``Page 15``
in the first and ``Page 11``, ``Page 16``, ``Page 17`` and ``Page 31`` to ``Page 34`` in the
second, beside the records of the XML samples of those pages
(``tests/fixtures/files/README.md``; no XML sample holds page 33), and ``parse_wasde_xml``
gives each value the unit it reads, ``unit_source`` ``"xls"``. The rules' edges, a unit over
columns, a unit in two cells, a size alone, a row in a unit of its own and a page whose values
differ, are tested on small workbooks written in the test with xlwt, beside records built in
the test; the refusals likewise, never on a fixture file. The eight workbooks of 2010 to 2026
that ``docs/upstream/OBSERVED.md`` lists ("Units of the U.S. pages") are not committed, so the
rule is held against them there.
"""

from collections.abc import Mapping, Sequence
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest
import xlwt
from xippios.core import ValidationError

from xippios.usda.wasde.models import WasdeFootnote, WasdeRecord
from xippios.usda.wasde.parse import parse_wasde_xml, read_block_titles, read_units
from xippios.usda.wasde.parse.wasde_xls import UNIT_PAGES, unit_pages
from xippios.usda.wasde.parse.wasde_xml import label

FILES = Path(__file__).parent / "fixtures" / "files"
SAMPLES = FILES / "wasde_xml"
XLS_SAMPLE = FILES / "wasde_xls" / "wasde_text_page_8_page_12_page_13_page_14_page_15.xls"
US_SAMPLE = FILES / "wasde_xls" / "page_11_page_16_page_17_page_31_page_32_page_33_page_34.xls"
PAGE_OF = {
    11: "sr11_sr24",
    12: "sr12_sr37",
    13: "sr13_sr34",
    14: "sr14",
    15: "sr15",
    16: "sr09_sr16",
    17: "sr17",
    31: "sr31_sr32",
    32: "sr31_sr32",
    34: "sr13_sr34",
}
"""The XML sample that holds each of the U.S. pages whose sheets an XLS sample holds."""


def read(page: int) -> list[WasdeRecord]:
    """The records of the sample of ``page``, read with the titles and the units of the XLS
    sample that holds the page's sheet."""
    path = SAMPLES / f"{PAGE_OF[page]}.xml"
    titles = read_block_titles(XLS_SAMPLE)
    workbook = XLS_SAMPLE if 12 <= page <= 15 else US_SAMPLE
    units = read_units(workbook, parse_wasde_xml(path))
    found = parse_wasde_xml(path, block_titles=titles, units=units)
    return [record for record in found if record.page_title.endswith(f"- {page}")]


def units_of(records: Sequence[WasdeRecord]) -> dict[tuple[str | None, str | None], set[str]]:
    """The units of the records by their commodity and row label as read."""
    found: dict[tuple[str | None, str | None], set[str]] = {}
    for record in records:
        key = (record.commodity_label, record.attribute_label)
        found.setdefault(key, set()).add(str(record.unit))
    return found


def test_page_12_s_area_planted_is_in_million_acres_and_its_farm_price_in_none() -> None:
    """``Area Planted`` of page 12 has the unit ``Million Acres``, read from the XLS, and the
    page's farm price none, since its label prints its own, ``($/bu)``."""
    page = read(12)
    planted = [record for record in page if record.attribute_label == "Area Planted"]
    assert planted
    assert {(record.unit, record.unit_source) for record in planted} == {("Million Acres", "xls")}
    price = [record for record in page if record.attribute_label == "Avg. Farm Price ($/bu)"]
    assert price
    assert {(record.unit, record.unit_source) for record in price} == {(None, None)}


def test_page_12_s_blocks_take_the_units_printed_over_their_rows() -> None:
    """Feed grains in metric tons, corn in bushels: a value takes the nearest unit row above."""
    units = units_of(read(12))
    assert units["FEED GRAINS", "Yield per Harvested Acre"] == {"Metric Tons"}
    assert units["FEED GRAINS", "Production"] == {"Million Metric Tons"}
    assert units["CORN", "Yield per Harvested Acre"] == {"Bushels"}
    assert units["CORN", "Ethanol & by-products"] == {"Million Bushels"}


def test_page_13_s_labels_with_a_unit_in_parentheses_take_none() -> None:
    """Page 13 prints one unit row, ``Million Bushels``, and its acres and yields in their
    labels: ``Area Planted (mil. acres)``, ``Yield (bushels/acre)``."""
    units = units_of(read(13))
    for grain in ("SORGHUM", "BARLEY", "OATS"):
        assert units[grain, "Area Planted (mil. acres)"] == {"None"}
        assert units[grain, "Yield (bushels/acre)"] == {"None"}
        assert units[grain, "Production"] == {"Million Bushels"}


def test_page_14_s_unit_in_two_cells_is_one_unit() -> None:
    """``Million`` and `` Hundredweight`` stand in two cells of one row, and are joined; the
    milled rice's ``(rough equiv.)`` is a basis, no unit, and the row takes its block's."""
    units = units_of(read(14))
    assert units["TOTAL RICE", "Production"] == {"Million Hundredweight"}
    assert units["TOTAL RICE", "Milled (rough equiv.)"] == {"Million Hundredweight"}
    assert units["TOTAL RICE", "Use, Total"] == {"Million Hundredweight"}
    assert units["TOTAL RICE", "Yield per Harvested Acre"] == {"Pounds"}


def test_page_14_s_rows_below_its_price_take_none() -> None:
    """``California`` and ``Other States`` stand below the medium- and short-grain price,
    indented further: prices too, so an empty unit, never a wrong one."""
    units = units_of(read(14))
    grain = "MEDIUM & SHORT-GRAIN RICE"
    assert units[grain, "Avg. Farm Price ($/cwt)"] == {"None"}
    assert units[grain, "California"] == {"None"}
    assert units[grain, "Other States"] == {"None"}
    assert units["TOTAL RICE", "Avg. Milling Yield (%)"] == {"None"}


def test_page_15_s_blocks_take_three_units() -> None:
    units = units_of(read(15))
    assert units["SOYBEANS", "Crushings"] == {"Million Bushels"}
    assert units["SOYBEAN OIL", "Production"] == {"Million Pounds"}
    assert units["SOYBEAN MEAL", "Production"] == {"Thousand Short Tons"}
    assert units["SOYBEAN MEAL", "Avg. Price ($/s.t.)"] == {"None"}


def test_read_units_gives_a_unit_or_none_for_each_record_of_a_page() -> None:
    """One entry per page of the records that the workbook has a sheet of, one item per record
    in their order: the first XLS sample gives pages 12 to 15, the second the other U.S. pages
    that an XML sample holds."""
    records = [
        record
        for case in sorted(set(PAGE_OF.values()))
        for record in parse_wasde_xml(SAMPLES / f"{case}.xml")
    ]
    first, second = read_units(XLS_SAMPLE, records), read_units(US_SAMPLE, records)
    assert sorted(first) == [12, 13, 14, 15]
    assert sorted(second) == [11, 16, 17, 31, 32, 34]
    assert unit_pages(records) == sorted(PAGE_OF)
    for page, found in (first | second).items():
        held = [record for record in records if record.page_title.endswith(f"- {page}")]
        assert len(found) == len(held), page


def groups_of(records: Sequence[WasdeRecord]) -> dict[str | None, set[str]]:
    """The units of the records by their class as read, page 11's wheat by class."""
    found: dict[str | None, set[str]] = {}
    for record in records:
        found.setdefault(record.attribute_group_label, set()).add(str(record.unit))
    return found


def test_page_11_s_classes_take_a_size_and_its_measure_in_two_cells() -> None:
    """``Million`` and ``Bushels`` stand in two cells over the classes: one unit."""
    page = read(11)
    units = units_of([record for record in page if record.attribute_group is None])
    assert units["Wheat", "Area Planted"] == {"Million Acres"}
    assert units["Wheat", "Yield per Harvested Acre"] == {"Bushels"}
    assert units["Wheat", "Production"] == {"Million Bushels"}
    assert units["Wheat", "Avg. Farm Price ($/bu)"] == {"None"}
    classes = groups_of([record for record in page if record.attribute_group is not None])
    assert classes
    assert all(units == {"Million Bushels"} for units in classes.values()), classes


def test_page_16_s_units_go_on_after_a_comma() -> None:
    """The U.S. table in raw value, Mexico's in actual weight, the ratio in none."""
    page = read(16)
    us = units_of([record for record in page if record.region_label == "U.S."])
    mexico = units_of([record for record in page if record.region_label == "Mexico"])
    assert us["Sugar", "Production"] == {"1,000 Short Tons, Raw Value"}
    assert us["Sugar", "Stocks to Use Ratio"] == {"None"}
    assert mexico["Sugar", "Production"] == {"1,000 Metric Tons, Actual Weight"}


def test_page_17_s_bales_and_its_price() -> None:
    units = units_of(read(17))
    assert units["Cotton", "Planted"] == {"Million Acres"}
    assert units["Cotton", "Yield per Harvested Acre"] == {"Pounds"}
    assert units["Cotton", "Production"] == {"Million 480 Pound Bales"}
    assert units["Cotton", "Avg. Farm Price"] == {"None"}


def test_page_31_s_units_stand_over_their_columns() -> None:
    """Page 31's records have no row label: each column's commodity takes the unit over it,
    and beef, pork and the totals the row's one unit across columns, ``Million Pounds``."""
    units = {commodity: units for (commodity, _), units in units_of(read(31)).items()}
    assert units == {
        "Beef": {"Million Pounds"},
        "Pork": {"Million Pounds"},
        "Red Meat": {"Million Pounds"},
        "Broiler": {"Million Pounds"},
        "Turkey": {"Million Pounds"},
        "Total Poultry": {"Million Pounds"},
        "Red Meat & Poultry": {"Million Pounds"},
        "Egg": {"Mil doz"},
        "Milk": {"Bil lbs", "Dol./cwt"},
        "Steers": {"Dol./cwt"},
        "Barrows and gilts": {"Dol./cwt"},
        "Broilers": {"Cents/lb."},
        "Turkeys": {"Cents/lb."},
        "Eggs": {"Cents/doz."},
    }


def test_page_32_s_unit_brings_the_note_of_its_mark() -> None:
    """The sheet prints `` Pounds /4`` after ``Million``: the unit keeps the mark, and each
    record that takes it carries the footer's note ``4/``; ``Per Capita`` takes none."""
    page = read(32)
    note = WasdeFootnote(
        on="unit",
        mark="/4",
        text="Carcass weight for red meats and certified ready-to-cook weight for poultry.",
    )
    capita = [record for record in page if record.attribute_label == "Per Capita"]
    others = [record for record in page if record.attribute_label != "Per Capita"]
    assert capita
    assert others
    assert {(record.unit, record.unit_label) for record in others} == {
        ("Million Pounds /4", "Million Pounds")
    }
    assert all(record.footnotes[-1] == note for record in others)
    assert {record.unit for record in capita} == {None}
    assert not [n for record in capita for n in record.footnotes if n.on == "unit"]


def test_page_34_s_prices_take_the_units_printed_over_them() -> None:
    """Page 34's records name no commodity; its row labels are the products."""
    units = {attribute: units for (_, attribute), units in units_of(read(34)).items()}
    assert units == {
        "Cheese": {"Dollars Per Pound"},
        "Butter": {"Dollars Per Pound"},
        "Nonfat Dry Milk": {"Dollars Per Pound"},
        "Dry Whey": {"Dollars Per Pound"},
        "Class III": {"Dollars Per Cwt"},
        "Class IV": {"Dollars Per Cwt"},
        "All Milk": {"Dollars Per Cwt"},
    }


def test_the_unit_pages_are_the_us_pages() -> None:
    assert UNIT_PAGES == (11, 12, 13, 14, 15, 16, 17, 31, 32, 33, 34)


def record(attribute: str | None, value: str, *, year: str | None = None) -> WasdeRecord:
    """A record of page 31 built here, an input of the test, not a record read from a file."""
    try:
        number: Decimal | None = Decimal(value)
    except InvalidOperation:
        number = None
    return WasdeRecord(
        page_title=" WASDE - 677 - 31",
        page_title_number=677,
        report_month="November 2026",
        table="A table",
        table_label="A table",
        commodity=None,
        commodity_label=None,
        commodity_source=None,
        region=None,
        region_label=None,
        region_source=None,
        market_year=year,
        market_year_label=year,
        forecast_month=None,
        attribute=attribute,
        attribute_label=label(attribute),
        attribute_group=None,
        attribute_group_label=None,
        statistic=None,
        unit=None,
        unit_label=None,
        unit_source=None,
        value=value,
        value_number=number,
        footnotes=[],
    )


def workbook(tmp_path: Path, cells: Mapping[tuple[int, int], object]) -> Path:
    """A workbook written with xlwt whose sheet ``Page 31`` holds ``cells`` by row and column."""
    book = xlwt.Workbook()
    sheet = book.add_sheet("Page 31")
    for (row, column), value in cells.items():
        sheet.write(row, column, value)
    path = tmp_path / "wasde.xls"
    book.save(str(path))
    return path


def test_a_row_of_units_over_columns_gives_each_column_its_own(tmp_path: Path) -> None:
    """Page 31's form: ``Million`` and `` Pounds`` over two columns, ``Dol./cwt`` over one."""
    path = workbook(
        tmp_path,
        {
            (1, 1): "Million",
            (1, 2): " Pounds",
            (1, 3): "Dol./cwt",
            (2, 0): "Beef",
            (2, 1): 1.0,
            (2, 2): 2.0,
            (2, 3): 3.0,
        },
    )
    records = [record("Beef", value) for value in ("1", "2", "3")]
    assert read_units(path, records) == {31: ["Million Pounds", "Million Pounds", "Dol./cwt"]}


def test_a_unit_after_a_comma_goes_on_in_the_next_cell(tmp_path: Path) -> None:
    """Page 16's form: ``1,000 Short Tons, `` and ``Raw Value`` over two columns."""
    path = workbook(
        tmp_path,
        {
            (1, 1): "1,000 Short Tons, ",
            (1, 2): "Raw Value",
            (2, 0): "Production",
            (2, 1): 5.0,
            (2, 2): 6.0,
        },
    )
    records = [record("Production", "5"), record("Production", "6")]
    assert read_units(path, records) == {31: ["1,000 Short Tons, Raw Value"] * 2}


def test_a_size_alone_is_no_unit(tmp_path: Path) -> None:
    path = workbook(tmp_path, {(1, 1): "Million", (2, 0): "Production", (2, 1): 5.0})
    assert read_units(path, [record("Production", "5")]) == {31: [None]}


def test_a_value_above_every_unit_row_takes_none(tmp_path: Path) -> None:
    path = workbook(
        tmp_path,
        {(0, 0): "Area", (0, 1): 4.0, (1, 1): "Million Acres", (2, 0): "Production", (2, 1): 5.0},
    )
    records = [record("Area", "4"), record("Production", "5")]
    assert read_units(path, records) == {31: [None, "Million Acres"]}


def test_a_row_in_a_unit_of_its_own_and_its_sub_rows_take_none(tmp_path: Path) -> None:
    """A price takes none, as does the row below it indented further, and the next row at the
    price's indent takes the unit again."""
    labels = ["Production", "Avg. Farm Price ($/bu)", "  California", "Ending Stocks"]
    cells: dict[tuple[int, int], object] = {(1, 1): "Million Bushels"}
    for row, text in enumerate(labels, start=2):
        cells[row, 0] = text
        cells[row, 1] = float(row)
    path = workbook(tmp_path, cells)
    records = [record(text, str(row)) for row, text in enumerate(labels, start=2)]
    assert read_units(path, records) == {31: ["Million Bushels", None, None, "Million Bushels"]}


@pytest.mark.parametrize(
    "text",
    [
        "Avg. Price (c/lb)",
        "Yield (pounds/acre)",
        "Harvested Acres (mil.)",
        "Avg. Milling Yield (%)",
        "Per Capita (number)",
        "Stocks to Use Ratio",
        "Per Capita",
        "Avg. Farm Price",
    ],
)
def test_a_label_that_names_its_own_unit_takes_none(tmp_path: Path, text: str) -> None:
    path = workbook(tmp_path, {(1, 1): "Million Pounds", (2, 0): text, (2, 1): 5.0})
    assert read_units(path, [record(text, "5")]) == {31: [None]}


def test_years_fillers_and_text_values_are_told_apart(tmp_path: Path) -> None:
    """A row or a column of years heads the values, a filler row's numbers are none, and a
    value printed as text, a range or ``NA``, is a value; a record without a value has no
    cell and no unit."""
    path = workbook(
        tmp_path,
        {
            (0, 1): 2025.0,
            (0, 2): 2026.0,
            (1, 0): "Filler",
            (1, 1): 1.0,
            (2, 1): "Million Acres",
            (3, 0): "Area",
            (3, 1): "4.00 - 4.80",
            (3, 2): "NA",
            (4, 0): "Yield",
            (4, 1): 7.0,
        },
    )
    records = [
        record("Area", "4.00 - 4.80", year="2025"),
        record("Area", "NA", year="2026"),
        record("Yield", "7", year="2025"),
        record("Yield", "", year="2026"),
    ]
    assert read_units(path, records) == {
        31: ["Million Acres", "Million Acres", "Million Acres", None]
    }


@pytest.mark.parametrize(
    "values", [["1", "2"], ["1", "2", "3", "4"], ["1", "2", "9"]], ids=["fewer", "more", "other"]
)
def test_a_page_whose_values_are_not_its_records_gives_no_unit(
    tmp_path: Path, values: list[str]
) -> None:
    path = workbook(
        tmp_path,
        {(1, 1): "Million Pounds", (2, 0): "Beef", (2, 1): 1.0, (2, 2): 2.0, (2, 3): 3.0},
    )
    assert read_units(path, [record("Beef", value) for value in values]) == {}


def test_a_page_whose_sheet_the_workbook_lacks_gives_no_unit(tmp_path: Path) -> None:
    path = workbook(tmp_path, {(1, 1): "Million Pounds"})
    page_32 = record("Beef", "1").model_copy(update={"page_title": " WASDE - 677 - 32"})
    assert read_units(path, [page_32]) == {}


def test_a_record_of_another_page_is_not_read(tmp_path: Path) -> None:
    path = workbook(tmp_path, {(1, 1): "Million Pounds"})
    page_8 = record("Beef", "1").model_copy(update={"page_title": " WASDE - 677 - 8"})
    assert read_units(path, [page_8]) == {}


@pytest.mark.parametrize("content", [b"", b"not a workbook"])
def test_a_file_that_is_no_workbook_is_refused(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "wasde.xls"
    path.write_bytes(content)
    with pytest.raises(ValidationError, match=r"^wasde\.xls: not a workbook xlrd reads"):
        read_units(path, [record("Beef", "1")])


def test_a_file_that_cannot_be_opened_passes_as_raised(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_units(tmp_path / "missing.xls", [record("Beef", "1")])


def sample(case: str, **kwargs: object) -> list[WasdeRecord]:
    return parse_wasde_xml(SAMPLES / f"{case}.xml", **kwargs)  # type: ignore[arg-type]


def page(records: Sequence[WasdeRecord], number: int) -> list[WasdeRecord]:
    return [record for record in records if record.page_title.endswith(f"- {number}")]


def test_a_value_takes_its_page_s_unit_in_order_and_says_xls() -> None:
    """Each record of the page takes the next unit given; ``None`` gives none and no source.

    The units given here are an input of the test, not units read from a file.
    """
    count = len(sample("sr14"))
    units = ["Million Hundredweight", None] * (count // 2)
    read = sample("sr14", units={14: units})
    assert [record.unit for record in read] == units
    assert [record.unit_label for record in read] == units
    assert [record.unit_source for record in read] == ["xls", None] * (count // 2)


def test_a_page_given_another_count_of_units_takes_none() -> None:
    """The units given here are an input of the test, not units read from a file."""
    read = sample("sr14", units={14: ["Million Hundredweight"]})
    assert {(record.unit, record.unit_source) for record in read} == {(None, None)}


def test_a_unit_the_xml_states_stands() -> None:
    """Page 8's values take their subtitle, the reliability pages' statistics their
    ``commodity_label``: a unit given for those pages changes none of them.

    The units given here are an input of the test, not units read from a file.
    """
    plain = sample("sr08_sr35_sr36")
    given = {number: ["Bushels"] * len(page(plain, number)) for number in (8, 35, 36)}
    assert sample("sr08_sr35_sr36", units=given) == plain


def test_a_unit_s_mark_gives_the_record_its_footnote() -> None:
    """Page 32 prints its unit `` Pounds /4``, whose note the footer's ``4/`` gives: the unit
    keeps its mark as printed, its label leaves it out, and the record carries the note after
    those of its other texts.

    The units given here are an input of the test, not units read from a file.
    """
    meats = page(sample("sr31_sr32"), 32)
    read = page(sample("sr31_sr32", units={32: ["Million Pounds /4"] * len(meats)}), 32)
    assert {(record.unit, record.unit_label) for record in read} == {
        ("Million Pounds /4", "Million Pounds")
    }
    note = WasdeFootnote(
        on="unit",
        mark="/4",
        text="Carcass weight for red meats and certified ready-to-cook weight for poultry.",
    )
    assert [record.footnotes for record in read] == [[*before.footnotes, note] for before in meats]
    assert not [n for record in meats for n in record.footnotes if n.on == "unit"], "none before"


def test_without_units_the_us_pages_state_none() -> None:
    """The default reads no unit: as 0.3.0 read them, a U.S. value has none."""
    assert {(record.unit, record.unit_source) for record in sample("sr14")} == {(None, None)}


def test_a_record_as_0_3_0_dumps_it_validates_without_unit_source() -> None:
    """A record of 0.3.0's fields, which hold no ``unit_source``, still makes a record.

    ``WasdeRecord(**fields)``, ``model_validate`` and ``model_validate_json`` of a record as
    0.3.0 dumps it stand in 0.3.0's released signature: the field is added with a default,
    ``None``, so none of the three is refused. An added surface alone makes a patch, and a call
    that was answered before and is refused breaks (conventions §12; sdk-core ADR-0039,
    decision 1; https://github.com/xippios/sdk-core/issues/657).
    """
    before = sample("sr14")[0]
    fields = before.model_dump(exclude={"unit_source"})
    dumped = before.model_dump_json(exclude={"unit_source"})
    assert "unit_source" not in fields
    assert "unit_source" not in dumped
    assert WasdeRecord(**fields) == before
    assert WasdeRecord.model_validate(fields) == before
    assert WasdeRecord.model_validate_json(dumped) == before
