"""Parser tests on the XML samples of ``tests/fixtures/files/wasde_xml/`` (sdk-core ADR-0020).

Each sample is a verbatim cut of a release's file that keeps whole pages
(``tests/fixtures/files/README.md``): nine of October 2026's, and four of older months, whose
names start with their month, July 2010's, April 2011's and October 2014's of the three older
forms and August 2013's, a revised month. The fourteenth holds the 14 pages that no other
sample holds, of December 2024's file, a ``v2``, each table cut to its first two groups, so the
samples of today's form hold all 30 pages. The XLS sample is
October 2026's workbook cut to six sheets. The tests assert the record's shape and the labels
the file prints, never a size: the fields and their readings, where a commodity and a region
come from, the fixed table of the layout against the block titles that
``docs/upstream/OBSERVED.md`` lists and against the XLS sample, the footnotes and their texts,
a subtitle that is no record's unit among them, the value with its number, the reliability
records and their carried unit, that every value attribute of a sample, and nothing else,
gives a record, and for the three older forms where pages 35 to 37 state their title, month
and notes. The refusals are tested on small XML texts
written in the test or on a sample changed in it, never on a fixture file.
"""

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path

import pytest
from xippios.core import ValidationError

from xippios.usda.wasde.models import WasdeFootnote, WasdeRecord
from xippios.usda.wasde.parse import parse_wasde_xml, read_block_titles, wasde_xml
from xippios.usda.wasde.parse.wasde_xml import LAYOUT, label, marks

SAMPLES = Path(__file__).parent / "fixtures" / "files" / "wasde_xml"
XLS_SAMPLE = (
    Path(__file__).parent
    / "fixtures"
    / "files"
    / "wasde_xls"
    / "wasde_text_page_8_page_12_page_13_page_14_page_15.xls"
)
CASES = sorted(path.stem for path in SAMPLES.glob("*.xml"))
STATISTICS = {
    "root_mean_square_error",
    "confidence_interval",
    "average",
    "smallest",
    "largest",
    "below_final",
    "above_final",
}
STATISTICS_2010 = {
    "average_percent",
    "average_difference",
    "max_below",
    "max_above",
    "below_final",
    "above_final",
}
VALUE_ATTRIBUTE = re.compile(
    rf"(?:m\d+_)?cell_value\d+|wb_value|(?:{'|'.join(STATISTICS | STATISTICS_2010)})\d*"
)
FIRST_FORM = "2010_07_sr18_sr35_sr36_sr37"
SECOND_FORM = "2011_04_sr35_sr36_sr37"
THIRD_FORM = "2014_10_sr18_sr35_sr36_sr37"
REVISED = "2013_08_sr37"
"""Page 37 of August 2013's file without a prefix, of the third form."""
FIRST_GROUPS = (
    "2024_12_sr10_sr18_sr19_sr20_sr21_sr22_sr23_sr25_sr26_sr27_sr28_sr29_sr30_sr33_first2"
)
"""December 2024's file, ``wasde1224v2.xml``, a month whose file is a ``v2``, cut to the 14 pages
that no sample of October 2026 holds, each table to its first two groups."""
OCTOBER = [case for case in CASES if case.startswith("sr")]
"""The nine samples of October 2026."""
PAGE_OF = {12: "sr12_sr37", 13: "sr13_sr34", 14: "sr14", 15: "sr15"}
"""The sample that holds each of pages 12 to 15."""
OBSERVED = Path(__file__).parents[1] / "docs" / "upstream" / "OBSERVED.md"


def records(case: str, **kwargs: object) -> list[WasdeRecord]:
    return parse_wasde_xml(SAMPLES / f"{case}.xml", **kwargs)  # type: ignore[arg-type]


def titled(case: str, table: str) -> list[WasdeRecord]:
    """The records of the sample whose table reads ``table``."""
    return [record for record in records(case) if record.table_label == table]


def test_the_samples_are_the_fourteen_cuts() -> None:
    assert CASES == [
        FIRST_FORM,
        SECOND_FORM,
        REVISED,
        THIRD_FORM,
        FIRST_GROUPS,
        "sr08_sr35_sr36",
        "sr09_sr16",
        "sr11_sr24",
        "sr12_sr37",
        "sr13_sr34",
        "sr14",
        "sr15",
        "sr17",
        "sr31_sr32",
    ]


@pytest.mark.parametrize("case", CASES)
def test_every_value_attribute_and_nothing_else_gives_a_record(case: str) -> None:
    """Fillers, unit rows and empty cells give none: counted from the sample itself."""
    root = ET.parse(SAMPLES / f"{case}.xml").getroot()
    texts = [
        text
        for element in root.iter()
        for name, text in element.attrib.items()
        if VALUE_ATTRIBUTE.fullmatch(name)
    ]
    assert [record.value for record in records(case)] == texts


def pages_of(case: str) -> list[int]:
    """The printed pages whose records the sample gives, each once, in order."""
    return sorted({int(record.page_title.rsplit("-", 1)[-1]) for record in records(case)})


def test_the_samples_of_today_s_form_hold_all_30_pages() -> None:
    """October 2026's nine and December 2024's cut hold pages 8 to 37 between them, each page
    in one sample, so the tests read every page that a month's file holds."""
    held = [page for case in [*OCTOBER, FIRST_GROUPS] for page in pages_of(case)]
    assert sorted(held) == list(wasde_xml.PAGES)


FIRST_GROUPS_PAGES = (10, 18, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 30, 33)


def test_a_month_whose_file_is_a_v2_reads_as_one_of_today_s_form() -> None:
    """December 2024's pages read as October 2026's, and read whole where they are asked for, as
    a task asks a month's file for its pages."""
    found = records(FIRST_GROUPS)
    assert {(r.report_month, r.page_title_number) for r in found} == {("December 2024", 655)}
    assert pages_of(FIRST_GROUPS) == list(FIRST_GROUPS_PAGES)
    assert records(FIRST_GROUPS, pages=FIRST_GROUPS_PAGES) == found


def test_a_cut_of_first_groups_keeps_two_groups_of_each_table() -> None:
    """Each report item's collection of groups holds the file's first two at most, and a group
    holds whole what it nests: the world tables keep their first two regions, each with all its
    rows."""
    root = ET.parse(SAMPLES / f"{FIRST_GROUPS}.xml").getroot()
    collections = [
        collection
        for page in root
        for item in page[0]
        for collection in item
        if collection.tag.endswith("_Collection")
    ]
    assert collections
    assert {len(collection) for collection in collections} <= {1, 2}
    world = [r for r in records(FIRST_GROUPS) if 18 <= int(r.page_title.rsplit("-", 1)[-1]) <= 30]
    assert {r.region_label for r in world} == {"World", "World Less China"}
    wheat = on(world, 18)
    assert len({r.attribute_label for r in wheat if r.region_label == "World"}) == 7, "every row"


WORLD_PAGES = {
    18: ("World Wheat Supply and Use", "Wheat", "(Million Metric Tons)"),
    19: ("World Wheat Supply and Use (Cont'd.)", "Wheat", "(Million Metric Tons)"),
    20: ("World Coarse Grain Supply and Use", "Coarse Grain", "(Million Metric Tons)"),
    21: ("World Coarse Grain Supply and Use (Cont'd.)", "Coarse Grain", "(Million Metric Tons)"),
    22: ("World Corn Supply and Use", "Corn", "(Million Metric Tons)"),
    23: ("World Corn Supply and Use (Cont'd.)", "Corn", "(Million Metric Tons)"),
    25: (
        "World Rice Supply and Use (Milled Basis) (Cont'd.)",
        "Rice",
        "(Million Metric Tons)",
    ),
    26: ("World Cotton Supply and Use", "Cotton", "(Million 480-Pound Bales)"),
    27: ("World Cotton Supply and Use", "Cotton", "(Million 480-Pound Bales)"),
    28: ("World Soybean Supply and Use", "Soybean", "(Million Metric Tons)"),
    29: ("World Soybean Meal Supply and Use", "Soybean Meal", "(Million Metric Tons)"),
    30: ("World Soybean Oil Supply and Use", "Soybean Oil", "(Million Metric Tons)"),
}
"""The world pages of December 2024's cut: each one's table, the commodity its title names and
the subtitle that is its unit, as printed; page 27 repeats page 26's title."""


@pytest.mark.parametrize("page", sorted(WORLD_PAGES))
def test_a_world_page_names_its_commodity_in_its_title_and_its_unit_in_its_subtitle(
    page: int,
) -> None:
    """Pages 18 to 30 state no unit attribute: a value takes its table's subtitle as its unit, its
    commodity from the title and its year from the matrix's heading (``region_headerN``)."""
    found = on(records(FIRST_GROUPS), page)
    assert found
    table, commodity, unit = WORLD_PAGES[page]
    assert {
        (r.table_label, r.commodity_label, r.commodity_source, r.unit, r.unit_source) for r in found
    } == {(table, commodity, "title", unit, None)}
    assert {r.region_source for r in found} == {None}, "the rows' regions"
    assert None not in {r.market_year for r in found}, "the matrix's heading"


def test_page_10_s_regions_are_its_matrices_headings() -> None:
    """Page 10's three matrices are headed by their region (``commodity_headerN``), as pages 8
    and 9 are, and its rows state their commodity."""
    found = on(records(FIRST_GROUPS), 10)
    assert {(r.region_label, r.region_source) for r in found} == {
        ("World", None),
        ("United States", None),
        ("Foreign", None),
    }
    assert {(r.commodity_label, r.commodity_source, r.unit) for r in found} == {
        ("Oilseeds", None, "(Million Metric Tons)")
    }


def test_page_33_s_tables_name_their_commodity_and_region_in_their_titles() -> None:
    """Page 33's egg and milk tables, a U.S. page whose XML states no unit for a row."""
    found = on(records(FIRST_GROUPS), 33)
    assert list(dict.fromkeys((r.table_label, r.commodity_label) for r in found)) == [
        ("U.S. Egg Supply and Use", "Egg"),
        ("U.S. Milk Supply and Use", "Milk"),
    ]
    assert {(r.commodity_source, r.region_label, r.region_source, r.unit) for r in found} == {
        ("title", "U.S.", "title", None)
    }


def test_the_record_holds_no_page_element_and_no_matrix() -> None:
    """Complete in itself, in the order of sdk-core ADR-0060, decision 7's record: each
    field under upstream's name with its text, a reading beside it under ``_number`` or
    ``_label`` (conventions §3), and where a value was read from the table's title or the
    XLS, its ``_source``. ``page_title`` is the title the page prints, never its element's
    name."""
    assert list(WasdeRecord.model_fields) == [
        "page_title",
        "page_title_number",
        "report_month",
        "table",
        "table_label",
        "commodity",
        "commodity_label",
        "commodity_source",
        "region",
        "region_label",
        "region_source",
        "market_year",
        "market_year_label",
        "forecast_month",
        "attribute",
        "attribute_label",
        "attribute_group",
        "attribute_group_label",
        "statistic",
        "unit",
        "unit_label",
        "unit_source",
        "value",
        "value_number",
        "footnotes",
    ]


def test_a_world_record_is_complete_in_itself() -> None:
    """Page 24's world rice, its year from the matrix's heading, its region's footnote."""
    first = records("sr11_sr24")[198]
    assert first.model_dump(exclude={"footnotes"}) == {
        "page_title": " WASDE - 676 - 24",
        "page_title_number": 676,
        "report_month": "October 2026",
        "table": "World Rice Supply and Use  (Milled Basis)  1/",
        "table_label": "World Rice Supply and Use (Milled Basis)",
        "commodity": "Rice",
        "commodity_label": "Rice",
        "commodity_source": "title",
        "region": "World  3/",
        "region_label": "World",
        "region_source": None,
        "market_year": "2024/25",
        "market_year_label": "2024/25",
        "forecast_month": None,
        "attribute": "Beginning\r\nStocks",
        "attribute_label": "Beginning Stocks",
        "attribute_group": None,
        "attribute_group_label": None,
        "statistic": None,
        "unit": "(Million Metric Tons)",
        "unit_label": "(Million Metric Tons)",
        "unit_source": None,
        "value": "180.41",
        "value_number": Decimal("180.41"),
    }
    assert first.footnotes == [
        WasdeFootnote(on="table", mark="1/", text="Aggregate of local marketing years."),
        WasdeFootnote(
            on="region",
            mark="3/",
            text="World imports and exports may not balance due to differences in some countries.",
        ),
    ]


def test_the_region_of_pages_8_to_10_is_the_matrix_heading() -> None:
    """``commodity_headerN`` heads each matrix with its region; the rows state none."""
    regions = {
        record.region
        for record in records("sr08_sr35_sr36")
        if record.table_label.startswith("World and U.S.")
    }
    assert regions == {"World", "United States"}
    foreign = [record for record in records("sr09_sr16") if record.region == "Foreign  3/"]
    assert foreign
    assert {record.region_label for record in foreign} == {"Foreign"}
    assert foreign[0].footnotes[-1].on == "region"
    assert foreign[0].footnotes[-1].text == "Total foreign is equal to world minus United States."


@pytest.mark.parametrize(
    ("printed", "year"),
    [
        ("2024/25", "2024/25"),
        ("2025/26 Est.", "2025/26"),
        ("2026/27 Proj.", "2026/27"),
        ("2025/26 (Est.) ", "2025/26"),
        ("2026/27 (Proj.) ", "2026/27"),
        ("2027 Proj.", "2027"),
    ],
)
def test_a_market_year_s_label_leaves_its_status_out(printed: str, year: str) -> None:
    """The status stands in ``market_year`` as printed, and the label is the year alone."""
    found = {
        record.market_year_label
        for case in CASES
        for record in records(case)
        if record.market_year == printed
    }
    assert found == {year}


def test_the_year_of_the_world_pages_is_the_matrix_heading() -> None:
    """``region_headerN`` heads each matrix of pages 18 to 30 with its year."""
    rice = titled("sr11_sr24", "World Rice Supply and Use (Milled Basis)")
    assert [record.market_year for record in rice][:: len(rice) // 2] == ["2024/25", "2025/26 Est."]


def test_a_commodity_the_title_names_says_title() -> None:
    wheat = titled("sr11_sr24", "U.S. Wheat Supply and Use")
    assert {(r.commodity, r.commodity_source, r.region) for r in wheat} == {
        ("Wheat", "title", "U.S.")
    }
    by_class = titled("sr11_sr24", "U.S. Wheat by Class: Supply and Use")
    assert {(r.commodity, r.commodity_source) for r in by_class} == {("Wheat", "title")}
    cotton = titled("sr09_sr16", "World and U.S. Supply and Use for Cotton")
    assert {(r.commodity, r.commodity_source) for r in cotton} == {("Cotton", "title")}
    assert {r.region_label for r in cotton} >= {"World", "United States"}, "the rows' regions"
    mexico = titled(
        "sr09_sr16", "Mexico Sugar Supply and Use and High Fructose Corn Syrup Consumption"
    )
    assert {(r.commodity, r.region) for r in mexico} == {("Sugar", "Mexico")}


def test_a_region_the_title_names_says_title() -> None:
    """``U.S.`` and ``Mexico`` start their tables' titles; a region the path states, a
    matrix's heading on pages 8 to 10 among them, has no source (conventions §3)."""
    wheat = titled("sr11_sr24", "U.S. Wheat Supply and Use")
    assert {(r.region, r.region_source) for r in wheat} == {("U.S.", "title")}
    mexico = titled(
        "sr09_sr16", "Mexico Sugar Supply and Use and High Fructose Corn Syrup Consumption"
    )
    assert {(r.region, r.region_source) for r in mexico} == {("Mexico", "title")}
    rice = titled("sr11_sr24", "World Rice Supply and Use (Milled Basis)")
    assert {r.region_source for r in rice} == {None}, "the rows' regions"
    headed = [r for r in records("sr08_sr35_sr36") if r.table_label.startswith("World and U.S.")]
    assert {r.region_source for r in headed} == {None}, "the matrices' headings"


def test_a_commodity_the_path_states_has_no_source() -> None:
    meats = titled("sr31_sr32", "U.S. Meats Supply and Use")
    assert {r.commodity_source for r in meats} == {None}
    assert "Beef" in {r.commodity for r in meats}
    dairy = [r for r in records("sr13_sr34") if r.table_label == "U.S. Dairy Prices"]
    assert {(r.commodity, r.commodity_source) for r in dairy} == {(None, None)}, "none named"


def test_pages_12_to_15_read_the_xls_block_titles_by_position() -> None:
    titles = read_block_titles(XLS_SAMPLE)
    rice = records("sr14", block_titles=titles)
    assert list(dict.fromkeys((r.commodity, r.commodity_source) for r in rice)) == [
        ("TOTAL RICE", "xls"),
        ("LONG-GRAIN RICE", "xls"),
        ("MEDIUM & SHORT-GRAIN RICE", "xls"),
    ]
    assert {(r.region, r.region_source) for r in rice} == {("U.S.", "title")}, "the title's"


def test_without_the_xls_pages_12_to_15_read_the_layout() -> None:
    """The literal ``block_titles`` is an input of the test, not an answer from ESMIS."""
    rice = records("sr14")
    assert list(dict.fromkeys((r.commodity, r.commodity_source) for r in rice)) == [
        ("TOTAL RICE", "layout"),
        ("LONG-GRAIN RICE", "layout"),
        ("MEDIUM & SHORT-GRAIN RICE", "layout"),
    ]
    assert records("sr14", block_titles={14: ["ONE", "TWO"]})[0].commodity_source == "layout", (
        "a sheet with another count of titles is not read"
    )


def observed_block_titles() -> dict[str, tuple[str, ...]]:
    """``OBSERVED.md``'s note "Block titles of pages 12 to 15": each page's title as read,
    with the block titles its sheet prints, in order."""
    text = OBSERVED.read_text(encoding="utf-8")
    note = text.split("### Block titles of pages 12 to 15\n", 1)[1].split("\n### ", 1)[0]
    rows = re.findall(r"^\| `Page 1[2-5]` \| ([^|]+) \| ([^|]+) \|$", note, re.MULTILINE)
    return {label(title) or "": tuple(re.findall(r"`([^`]+)`", texts)) for title, texts in rows}


def test_the_fixed_table_is_the_block_titles_observed_md_lists() -> None:
    """Conventions §10: a value set written by hand, held against the document under
    ``docs/upstream/`` that it was written from (sdk-core ADR-0061, decision 12)."""
    assert observed_block_titles() == dict(LAYOUT)


def test_the_fixed_table_is_the_xls_sample_s_block_titles() -> None:
    """sdk-core ADR-0061, decision 12: the table written by hand, held by an offline test."""
    titles = read_block_titles(XLS_SAMPLE)
    printed = {}
    for page, case in PAGE_OF.items():
        (table,) = {record.table_label for record in records(case)} & set(LAYOUT)
        printed[table] = tuple(titles[page])
    assert printed == dict(LAYOUT)
    assert [len(commodities) for commodities in LAYOUT.values()] == [2, 3, 3, 3]


def test_the_xls_block_titles_are_read_in_columns_0_to_4(tmp_path: Path) -> None:
    """The oldest workbooks print a title in columns 1 to 4, beside the market years.

    The workbook is an input of the test, not an answer from ESMIS.
    """
    import xlwt

    book = xlwt.Workbook()
    sheet = book.add_sheet("Page 12")
    sheet.write(0, 0, "October 2010")
    sheet.write(2, 2, "FEED GRAINS")
    sheet.write(2, 3, "2009/10")
    sheet.write(3, 0, "Area Planted")
    sheet.write(3, 3, 101.5)
    sheet.write(9, 4, "CORN")
    sheet.write(9, 5, "2010/11 Proj.")
    path = tmp_path / "wasde.xls"
    book.save(str(path))
    assert read_block_titles(path) == {12: ["FEED GRAINS", "CORN"]}


def test_a_page_of_the_layout_with_another_count_of_tables_is_refused(tmp_path: Path) -> None:
    """The page written here is an input of the test, not an answer from ESMIS."""
    path = tmp_path / "wasde.xml"
    page = (
        '<sr14><Report Name="sr14" Report_Month="October 2026" page_title=" WASDE - 676 - 14" '
        'sub_report_title="U.S. Rice Supply and Use  1/"><matrix1><m market_year1="2026">'
        '<Cell cell_value1="1" /></m></matrix1><matrix2 /></Report></sr14>'
    )
    path.write_text(f'<?xml version="1.0" encoding="utf-8"?><Report Name="wasde">{page}</Report>')
    with pytest.raises(ValidationError, match="holds 2 tables, where the report's layout has 3"):
        parse_wasde_xml(path)


@pytest.mark.parametrize(
    ("text", "read", "found"),
    [
        ("Total /2\r\nDomestic", "Total Domestic", ["/2"]),
        ("        Argentina", "Argentina", []),
        ("World  3/", "World", ["3/"]),
        ("Steers\r\n2/", "Steers", ["2/"]),
        ("IV*", "IV", ["*"]),
        ("Total\r\nUse 3/", "Total Use", ["3/"]),
        ("2024/25", "2024/25", []),
        ("Area Planted (mil. acres)", "Area Planted (mil. acres)", []),
    ],
)
def test_a_label_collapses_spaces_and_leaves_marks_out(
    text: str, read: str, found: list[str]
) -> None:
    """Each text is an input of the test, not an answer from ESMIS."""
    assert label(text) == read
    assert marks(text) == found


def test_a_value_printed_with_a_mark_keeps_its_number_and_the_mark() -> None:
    """Page 17's six marked values (https://github.com/xippios/sdk-usda-wasde/issues/22)."""
    marked = [record for record in records("sr17") if "*" in record.value]
    assert [(record.value, record.value_number) for record in marked] == [
        ("10.45 *", Decimal("10.45")),
        ("10.45 **", Decimal("10.45")),
        ("8.16 *", Decimal("8.16")),
        ("8.16 **", Decimal("8.16")),
        ("776 *", Decimal("776")),
        ("790 **", Decimal("790")),
    ]
    stars = {note.mark: note.text for note in marked[1].footnotes if note.on == "value"}
    assert stars == {"**": marked[1].footnotes[-1].text}
    assert (stars["**"] or "").startswith("October planted area")


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("2,141", Decimal("2141")),
        ("-4", Decimal("-4")),
        ("10.45 *", Decimal("10.45")),
        ("776 **", Decimal("776")),
        ("3/", None),
        ("", None),
        ("filler", None),
    ],
)
def test_value_number_reads_a_number_with_its_marks_left_out(
    tmp_path: Path, text: str, number: Decimal | None
) -> None:
    """The value written here is an input of the test, not an answer from ESMIS."""
    body = f'<m1_year_group market_year1="2026"><Cell cell_value1="{text}" /></m1_year_group>'
    (record,) = parse_wasde_xml(xml_file(tmp_path, body))
    assert (record.value, record.value_number) == (text, number)
    if text == "3/":
        assert [(note.on, note.mark) for note in record.footnotes] == [("value", "3/")]


def test_value_number_serialises_as_a_json_number() -> None:
    first = records("sr08_sr35_sr36")[0]
    assert json.loads(first.model_dump_json())["value_number"] == 2858.26


def test_a_table_note_without_a_mark_stands_first() -> None:
    wheat = titled("sr11_sr24", "U.S. Wheat Supply and Use")[0]
    assert wheat.footnotes[0] == WasdeFootnote(
        on="table", mark=None, text="Note: Totals may not add due to rounding."
    )
    assert wheat.footnotes[1] == WasdeFootnote(
        on="table", mark="1/", text="Marketing year beginning June 1."
    )


def test_a_note_keeps_the_years_that_it_prints() -> None:
    """Page 14's note ``2/`` names its years, ``22/23- 2.3; 23/24-1.6;24/25—2.8``: a year is
    no mark, so the note reaches to ``3/``, as the page prints it."""
    rice = [r for r in records("sr14") if r.attribute == "  Beginning Stocks 2/"]
    assert len(rice) == 4
    for record in rice:
        (note,) = [note for note in record.footnotes if note.mark == "2/"]
        assert note == WasdeFootnote(
            on="attribute",
            mark="2/",
            text="Includes the following quantities of broken kernel rice (type undetermined) "
            "not included in estimates of ending stocks by type (in mil. cwt): 22/23- 2.3; "
            "23/24-1.6;24/25—2.8",
        )


def test_a_projected_quarter_carries_its_note() -> None:
    """Page 31 marks a projected quarter, ``IV*``, and explains the mark under both of its
    tables, ``* Projection.``; a quarter without the mark has no such note."""
    quarters = [r for r in records("sr31_sr32") if r.forecast_month in {"III", "IV*", "I*"}]
    assert {r.table_label for r in quarters} == {
        "U.S. Quarterly Animal Product Production",
        "U.S. Quarterly Prices for Animal Products",
    }
    for record in quarters:
        starred = [(note.on, note.text) for note in record.footnotes if note.mark == "*"]
        projected = record.forecast_month != "III"
        assert starred == ([("forecast_month", "Projection.")] if projected else [])


RICE_BASIS = WasdeFootnote(
    on="table", mark=None, text="(Rough Equivalent of Rough and Milled Rice)"
)
"""Page 14's subtitle as a note without a mark, as printed but for the space before it."""


def test_page_14_s_subtitle_stands_after_each_record_s_footnotes() -> None:
    """Page 14 states the basis of its U.S. rice figures in its subtitle alone, which no record
    reads as its unit, since the page has unit rows: each of its records carries it once, after
    the footnotes that 0.3.0 gave, and ``unit`` stays ``None``
    (https://github.com/xippios/sdk-usda-wasde/issues/76)."""
    rice = records("sr14")
    assert len(rice) == 148
    assert {record.unit for record in rice} == {None}
    for record in rice:
        assert record.footnotes[-1] == RICE_BASIS
        assert RICE_BASIS not in record.footnotes[:-1]
    first = rice[0].footnotes
    assert first[:2] == [
        WasdeFootnote(on="table", mark=None, text="Note: Totals may not add due to rounding."),
        WasdeFootnote(on="table", mark="1/", text="Marketing year beginning August 1."),
    ], "the table's note and its title's mark stand first, as before"


def test_a_subtitle_read_as_the_unit_is_no_note() -> None:
    """Pages 8, 9 and 18 read their subtitles as the unit of their tables' values, so no record
    carries one among its footnotes."""
    for case, subtitles in (
        ("sr08_sr35_sr36", {"Million Metric Tons"}),
        ("sr09_sr16", {"Million Metric Tons", "Million 480-lb. Bales"}),
        (FIRST_FORM, {"(Million Metric Tons)"}),
        (THIRD_FORM, {"(Million Metric Tons)"}),
    ):
        tables = [record for record in records(case) if record.statistic is None]
        assert {record.unit for record in tables} >= subtitles
        assert not [
            note for record in tables for note in record.footnotes if note.text in subtitles
        ], case


def test_the_reliability_rows_give_one_record_per_statistic() -> None:
    reliability = [r for r in records("sr08_sr35_sr36") if r.statistic is not None]
    assert {r.statistic for r in reliability} == STATISTICS
    assert {r.market_year for r in reliability} == {None}
    corn = [r for r in records("sr12_sr37") if r.statistic == "average" and r.commodity == "CORN"]
    assert {r.unit for r in corn} == {"Million Bushels"}


@pytest.mark.parametrize(
    ("case", "number", "month", "titles"),
    [
        (
            FIRST_FORM,
            484,
            "July 2010",
            [
                "Reliability of July Projections",
                "Reliability of July Projections (Continued)",
                "Reliability of United States July Projections 1/",
            ],
        ),
        (
            SECOND_FORM,
            493,
            "April 2011",
            [
                "Reliability of April Projections",
                "Reliability of April Projections (Continued)",
                "Reliability of United States April Projections 1/",
            ],
        ),
        (
            THIRD_FORM,
            534,
            "October 2014",
            [
                "Reliability of October Projections 1/",
                "Reliability of October Projections (Continued)",
                "Reliability of United States October Projections 1/",
            ],
        ),
    ],
    ids=["July 2010", "April 2011", "October 2014"],
)
def test_an_older_form_s_reliability_pages_take_their_titles_from_their_first_item(
    case: str, number: int, month: str, titles: list[str]
) -> None:
    """Until July 2015 a reliability page's ``<Report>`` holds its name alone, and its first
    table the page's title, month and the table's title; the page's other tables take them."""
    reliability = [r for r in records(case) if r.statistic is not None]
    assert list(dict.fromkeys(r.table for r in reliability)) == titles
    assert list(dict.fromkeys(r.page_title for r in reliability)) == [
        f"WASDE - {number} - {page}" for page in (35, 36, 37)
    ]
    assert {r.page_title_number for r in records(case)} == {number}
    assert {r.report_month for r in records(case)} == {month}
    united_states = [r for r in reliability if r.table.startswith("Reliability of United States")]
    assert {"CORN", "Beef", "Eggs", "Milk"} <= {r.commodity for r in united_states}


def test_an_older_form_s_notes_stand_on_the_records_of_their_page() -> None:
    """``page1_notes`` on page 35, ``footnote`` on page 36 and the last table's
    ``sub_report_footer`` on page 37, as ``sub_report_footer`` states them from August 2015."""
    first, second, third = (
        next(r for r in records(THIRD_FORM) if r.page_title == f"WASDE - 534 - {page}")
        for page in (35, 36, 37)
    )
    assert (first.footnotes[0].on, first.footnotes[0].mark) == ("table", None)
    assert (first.footnotes[0].text or "").startswith("Note: Tables on pages 35-37 present")
    assert first.footnotes[1] == WasdeFootnote(on="table", mark="1/", text=None), "as printed"
    assert second.footnotes == [], "page 36's two notes carry a mark, and its first row none"
    assert third.footnotes[0].mark == "1/"
    assert (third.footnotes[0].text or "").startswith("See pages 35 and 36 for record of")
    milk = [r for r in records(FIRST_FORM) if r.commodity == "Milk"]
    assert (milk[0].footnotes[0].text or "").startswith("See pages 35 and 36"), "the last table"


YEARS = "Differences between projected & final estimate, 1981/82-2009/10"
"""The subtitle of pages 35 to 37 from July 2010 to April 2011 at least, before its mark."""


@pytest.mark.parametrize(
    ("case", "on_36", "on_37"),
    [
        (
            FIRST_FORM,
            "Final estimate for 1981/82-2008/09 is defined as the first November estimate\r\n"
            "following the marketing year, and for 2009/10 last month's estimate.",
            "Final estimate for 1981/82-2008/09 is defined as the first November estimate "
            "following the marketing year, and for 2009/10 last month's estimate.",
        ),
        (
            SECOND_FORM,
            "Final estimate for 1981/82-2009/10 is defined as the first November estimate "
            "following the marketing year.",
            "Final estimate for 1981/82-2009/10 is defined as the first November estimate "
            "following the marketing year.",
        ),
    ],
    ids=["July 2010", "April 2011"],
)
def test_an_older_reliability_page_s_subtitle_and_its_note_stand_on_its_records(
    case: str, on_36: str, on_37: str
) -> None:
    """Pages 35 to 37 print the years they cover in a subtitle with a mark, ``1/`` on pages 35
    and 36 and ``2/`` on page 37, which their statistics never read as a unit: each record, page
    37's animal products among them, carries the subtitle as printed, then the note of its mark,
    which page 35 leaves to page 36, as it does for its other marks
    (https://github.com/xippios/sdk-usda-wasde/issues/85)."""
    page = {
        number: [r for r in records(case) if r.page_title.endswith(f" {number}")]
        for number in (35, 36, 37)
    }
    assert {number: len(found) for number, found in page.items()} == {35: 216, 36: 144, 37: 180}
    noted = {
        35: [
            WasdeFootnote(on="table", mark=None, text=f"{YEARS} 1/"),
            WasdeFootnote(on="table", mark="1/", text=None),
        ],
        36: [
            WasdeFootnote(on="table", mark=None, text=f"{YEARS} 1/"),
            WasdeFootnote(on="table", mark="1/", text=on_36),
        ],
        37: [
            WasdeFootnote(on="table", mark=None, text=f"{YEARS} 2/"),
            WasdeFootnote(on="table", mark="2/", text=on_37),
        ],
    }
    for number, found in page.items():
        assert {tuple(record.footnotes[-2:]) for record in found} == {tuple(noted[number])}
    assert {r.unit for r in page[35]} == {None}, "the subtitle is no record's unit"


def test_the_later_reliability_pages_have_no_subtitle() -> None:
    """From July 2011 the reliability pages print no subtitle, so no record carries one."""
    for case in (THIRD_FORM, "sr08_sr35_sr36", "sr12_sr37", REVISED):
        reliability = [r for r in records(case) if r.statistic is not None]
        assert reliability
        assert not [
            note
            for record in reliability
            for note in record.footnotes
            if (note.text or "").startswith("Differences between")
        ], case


def test_the_first_form_s_statistics_are_read_under_their_own_names() -> None:
    """July 2010 prints an average in percent and one in the table's unit, and the largest
    difference on each side, which its workbook heads with the same unit."""
    reliability = [r for r in records(FIRST_FORM) if r.statistic is not None]
    assert {r.statistic for r in reliability} == STATISTICS_2010
    corn = [r for r in reliability if r.commodity == "CORN" and r.attribute == "Production"]
    assert [(r.statistic, r.value, r.unit) for r in corn] == [
        ("average_percent", "7.2", None),
        ("average_difference", "546", "Million Bushels"),
        ("max_below", "-1,172", "Million Bushels"),
        ("max_above", "2,034", "Million Bushels"),
        ("below_final", "17", None),
        ("above_final", "12", None),
    ]


def test_the_second_form_s_statistics_are_those_its_own_note_explains() -> None:
    """April 2011's page 35 explains its columns with world wheat's production: "the final
    estimate have averaged 2.1 million tons (0.4%) ranging from -6.8 to 6.5 million tons. The
    April projection has been below the estimate 18 times and above 11 times"."""
    reliability = records(SECOND_FORM)
    assert {r.statistic for r in reliability} == STATISTICS_2010
    note = reliability[0].footnotes[0].text or ""
    assert "averaged 2.1 million tons (0.4%) ranging from -6.8 to 6.5 million tons" in note
    assert "below the estimate 18 times and above 11 times" in note
    wheat = reliability[:6]
    assert {(r.commodity, r.region, r.attribute) for r in wheat} == {
        ("WHEAT", "World", "Production")
    }
    assert {str(r.statistic): r.value for r in wheat} == {
        "average_percent": "0.4",
        "average_difference": "2.1",
        "max_below": "-6.8",
        "max_above": "6.5",
        "below_final": "18",
        "above_final": "11",
    }


def test_the_revised_file_of_august_2013_is_read() -> None:
    """Release 95621's file without a prefix, beside ``ORIGwasde-08-12-2013.xml``."""
    revised = records(REVISED)
    assert {r.statistic for r in revised} == STATISTICS
    assert {r.report_month for r in revised} == {"August 2013"}
    assert {r.page_title for r in revised} == {"WASDE - 521 - 37"}


def test_the_first_form_s_namespace_is_left_out() -> None:
    """July 2010 writes every element in the namespace ``wasde`` and names a page with
    ``name``; its page 18 reads as October 2014's does."""
    tables = [
        {
            (r.table, r.commodity, r.commodity_source, r.unit)
            for r in records(case)
            if r.statistic is None
        }
        for case in (FIRST_FORM, THIRD_FORM)
    ]
    assert tables[0] == tables[1]
    ((table, *read),) = tables[0]
    assert (label(table), read) == (
        "World Wheat Supply and Use",
        ["Wheat", "title", "(Million Metric Tons)"],
    )
    argentina = [r for r in records(FIRST_FORM) if r.region_label == "Argentina"]
    assert argentina[0].market_year == "2008/09"


def test_the_us_pages_state_no_unit() -> None:
    assert {r.unit for r in records("sr14")} == {None}
    assert {r.unit for r in titled("sr11_sr24", "U.S. Wheat Supply and Use")} == {None}


PAGE = (
    '<sr99><Report Name="sr99" Report_Month="October 2026" page_title=" WASDE - 676 - 99" '
    'sub_report_title="A table"{titles}><matrix1>{body}</matrix1>{more}</Report></sr99>'
)


def xml_file(tmp_path: Path, body: str, *, titles: str = "", more: str = "") -> Path:
    """The small XML text written here is an input of the test, not an answer from ESMIS."""
    path = tmp_path / "wasde.xml"
    text = PAGE.format(titles=titles, body=body, more=more)
    path.write_text(f'﻿<?xml version="1.0" encoding="utf-8"?><Report Name="wasde">{text}</Report>')
    return path


def test_a_small_text_parses(tmp_path: Path) -> None:
    body = (
        '<m1_year_group market_year1="2026">'
        '<Cell cell_value1="1,5" FormatFiller3="x" /></m1_year_group>'
    )
    (record,) = parse_wasde_xml(xml_file(tmp_path, body))
    assert (record.page_title, record.page_title_number) == (" WASDE - 676 - 99", 676)
    assert (record.market_year, record.value) == ("2026", "1,5")
    assert (record.commodity, record.commodity_source) == (None, None)
    assert (record.region, record.region_source) == (None, None)


def test_an_unknown_attribute_is_refused_naming_it(tmp_path: Path) -> None:
    body = '<m1_year_group market_year1="2026"><Cell surprise1="7" /></m1_year_group>'
    with pytest.raises(ValidationError) as caught:
        parse_wasde_xml(xml_file(tmp_path, body))
    message = str(caught.value)
    assert message.startswith("wasde.xml: sr99 matrix1: unknown attribute 'surprise1' on <Cell>")
    assert message.endswith("the layout the parser knows (docs/upstream/OBSERVED.md)")
    assert caught.value.raw == {"report": "sr99", "element": "Cell", "attribute": "surprise1"}


def test_a_dimension_met_twice_on_a_path_is_refused(tmp_path: Path) -> None:
    body = (
        '<m1_year_group market_year1="2026"><s1 m1_market_year1="2027">'
        '<Cell cell_value1="1" /></s1></m1_year_group>'
    )
    with pytest.raises(ValidationError, match="sets market_year again with the attribute"):
        parse_wasde_xml(xml_file(tmp_path, body))


def test_a_title_count_no_item_order_maps_is_refused(tmp_path: Path) -> None:
    titles = ' sub_report_title2="B" sub_report_title3="C"'
    with pytest.raises(ValidationError, match="sr99 has 3 titles for 2 report items"):
        parse_wasde_xml(xml_file(tmp_path, "", titles=titles, more="<matrix2 />"))


def test_an_unknown_page_attribute_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="unknown attribute 'chart' on the page's <Report>"):
        parse_wasde_xml(xml_file(tmp_path, "", titles=' chart="1"'))


def test_a_page_title_without_its_numbers_is_refused(tmp_path: Path) -> None:
    """The text written here is an input of the test, not an answer from ESMIS."""
    path = xml_file(tmp_path, "")
    path.write_text(path.read_text().replace(" WASDE - 676 - 99", "Page 99"))
    with pytest.raises(ValidationError, match="names no report and page number"):
        parse_wasde_xml(path)


def test_a_file_that_is_not_well_formed_is_refused(tmp_path: Path) -> None:
    """The cut sample is an input of the test, not an answer from ESMIS."""
    path = tmp_path / "wasde.xml"
    path.write_bytes((SAMPLES / "sr08_sr35_sr36.xml").read_bytes()[:5000])
    with pytest.raises(ValidationError, match=r"^wasde\.xml: not well-formed XML"):
        parse_wasde_xml(path)


@pytest.mark.parametrize(
    "root",
    [
        '<Report Name="other"></Report>',
        '<Report name="wasde" xmlns="another"></Report>',
        '<Report Name="wasde" version="2"></Report>',
    ],
    ids=["another name", "another namespace", "an attribute more"],
)
def test_another_root_is_refused(tmp_path: Path, root: str) -> None:
    """The root written here is an input of the test, not an answer from ESMIS."""
    path = tmp_path / "other.xml"
    path.write_text(root)
    with pytest.raises(ValidationError, match='not <Report Name="wasde">'):
        parse_wasde_xml(path)


def changed(tmp_path: Path, old: str, new: str) -> Path:
    """The October 2014 sample with one text changed, in the first place that holds it.

    The file written here is an input of the test, not an answer from ESMIS.
    """
    path = tmp_path / "wasde.xml"
    text = (SAMPLES / f"{THIRD_FORM}.xml").read_text(encoding="utf-8-sig")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("old", "new", "refused"),
    [
        (
            ' page1_notes="',
            ' page1_remarks="',
            "sr35 table1: unknown attribute 'page1_remarks' on <table1>",
        ),
        (
            ' ReportDate="October 2014"',
            "",
            r"sr35: neither the page's <Report> nor its first item states \['Report_Month'\]",
        ),
        (
            ' Textbox1="October 2014"',
            ' Textbox1="Percent"',
            "sr37: 'Textbox1' on <table1> reads 'Percent', not a month",
        ),
        (
            ' sub_report_header="WASDE - 534 - 36"',
            "",
            r"sr36: neither the page's <Report> nor its first item states \['page_title'\]",
        ),
    ],
    ids=["another name", "no month", "a text that is no month", "no page title"],
)
def test_a_reliability_page_of_a_form_not_known_is_refused_naming_what_differs(
    tmp_path: Path, old: str, new: str, refused: str
) -> None:
    """The whole file is refused, so a month is never answered with a part of its pages.

    The file changed here is an input of the test, not an answer from ESMIS.
    """
    with pytest.raises(ValidationError, match=refused):
        parse_wasde_xml(changed(tmp_path, old, new))


def test_a_statistic_of_a_name_not_known_is_refused(tmp_path: Path) -> None:
    """The file changed here is an input of the test, not an answer from ESMIS."""
    path = changed(tmp_path, ' smallest="', ' least="')
    with pytest.raises(ValidationError, match="sr35 table1: unknown attribute 'least' on <region"):
        parse_wasde_xml(path)


def edited(tmp_path: Path, case: str, edit: Callable[[str], str]) -> Path:
    """The sample ``case`` as ``edit`` changes it, a variant of its form.

    The file written here is an input of the test, not an answer from ESMIS.
    """
    path = tmp_path / "wasde.xml"
    text = (SAMPLES / f"{case}.xml").read_text(encoding="utf-8-sig")
    changed_text = edit(text)
    assert changed_text != text
    path.write_text(changed_text, encoding="utf-8")
    return path


def page_of(text: str, page: str) -> str:
    """A page's element as the file writes it, ``<srNN>`` to ``</srNN>``."""
    return text[text.index(f"<{page}>") : text.index(f"</{page}>") + len(f"</{page}>")]


def on_page(page: str, old: str, new: str) -> Callable[[str], str]:
    """An edit that replaces the pattern ``old`` with ``new`` throughout one page."""

    def edit(text: str) -> str:
        found = page_of(text, page)
        return text.replace(found, re.sub(old, new, found))

    return edit


def without(page: str) -> Callable[[str], str]:
    """An edit that leaves one page out."""
    return lambda text: text.replace(page_of(text, page), "")


def twice(page: str) -> Callable[[str], str]:
    """An edit that writes one page twice."""
    return lambda text: text.replace(page_of(text, page), page_of(text, page) * 2)


def last(page: str) -> Callable[[str], str]:
    """An edit that moves one page after the file's last."""

    def edit(text: str) -> str:
        found = page_of(text, page)
        rest = text.replace(found, "")
        end = rest.rindex("</Report>")
        return rest[:end] + found + rest[end:]

    return edit


def on(found: list[WasdeRecord], page: int) -> list[WasdeRecord]:
    """The records of one printed page, which its ``page_title`` ends with."""
    return [record for record in found if record.page_title.split("-")[-1].strip() == str(page)]


TODAY = "sr08_sr35_sr36"
"""October 2026's sample of pages 8, 35 and 36, of today's form."""

VARIANTS = {
    "a root without a page": (
        lambda text: re.sub(r'(?s)(<Report Name="wasde">).*(</Report>)\s*$', r"\1\2", text),
        r"^wasde\.xml: the file holds no page$",
    ),
    "a page twice": (
        twice("sr36"),
        r"<sr36> follows <sr36>, where a file holds each page once, in order",
    ),
    "page 8 after page 36": (
        last("sr08"),
        r"<sr08> follows <sr36>, where a file holds each page once, in order",
    ),
    "a text between two pages": (
        lambda text: text.replace("</sr08>", "</sr08>x", 1),
        r"sr08: the text 'x' stands after <sr08>, where the file states every value and label "
        r"in an attribute",
    ),
    "an attribute on a page's element": (
        lambda text: text.replace("<sr08>", '<sr08 a="1">', 1),
        r"<sr08> has the attributes \['a'\], where a page's element has none",
    ),
    "a page under another page's element": (
        lambda text: text.replace("<sr35>", "<sr53>", 1).replace("</sr35>", "</sr53>", 1),
        r"sr35: <sr53> holds the page_title ' WASDE - 676 - 35', page 35, which stands in <sr35>",
    ),
    "page 35's average under a layout name": (
        on_page("sr35", r' average="', ' Textbox99="'),
        r"sr35 table1: <region_group> gives the statistics \[.*\], where a row of pages 35 to 37 "
        r"gives today's seven or the older six: against today's seven it lacks \['average'\]",
    ),
    "one row with a statistic of the other form": (
        lambda text: text.replace(' smallest="', ' max_below="', 1),
        r"against today's seven it lacks \['smallest'\] and has \['max_below'\]",
    ),
    "page 8's values as an element's text": (
        on_page("sr08", r'<Cell cell_value\d+="([^"]*)" />', r"<Cell>\1</Cell>"),
        r"sr08: <Cell> holds the text '2858\.26', where the file states every value and label "
        r"in an attribute",
    ),
    "one value as an element's text": (
        lambda text: text.replace('<Cell cell_value1="2858.26" />', "<Cell>2858.26</Cell>", 1),
        r"sr08: <Cell> holds the text '2858\.26'",
    ),
    "page 8's values under a layout name": (
        on_page("sr08", r' cell_value\d+="', ' Textbox99="'),
        r"sr08 matrix1: the report item gives no value",
    ),
    "a page without a report item": (
        on_page("sr08", r'(?s)(<Report Name="sr08"[^>]*>).*(</Report>)', r"\1\2"),
        r"sr08: the page's <Report> holds no report item",
    ),
}
"""Changes of October 2026's sample, each with the refusal that names the page and what
differs: the first five are the review's, built on November 2026's whole file in
https://github.com/xippios/sdk-usda-wasde/pull/83, the others this change's own."""

ANSWERED: dict[str, Callable[[list[WasdeRecord]], list[WasdeRecord]]] = {
    "a root without a page": lambda found: [],
    "a page twice": lambda found: found + on(found, 36),
    "page 8 after page 36": lambda found: on(found, 35) + on(found, 36) + on(found, 8),
    "a text between two pages": lambda found: found,
    "an attribute on a page's element": lambda found: found,
}
"""What 0.3.0 answers for the review's five changes, from the sample's own records."""


@pytest.mark.parametrize(("edit", "refused"), VARIANTS.values(), ids=VARIANTS.keys())
def test_a_variant_is_refused_whole_where_its_pages_are_asked_for(
    tmp_path: Path, edit: Callable[[str], str], refused: str
) -> None:
    """Asked for its pages, as the tasks ask a month's file for pages 8 to 37, a file is read
    whole or refused, never a part of its pages; asked for none, it is answered as 0.3.0
    answered it, since a refusal of a call answered before is breaking
    (https://github.com/xippios/sdk-core/issues/657).

    The file changed here is an input of the test, not an answer from ESMIS.
    """
    path = edited(tmp_path, TODAY, edit)
    with pytest.raises(ValidationError, match=refused):
        parse_wasde_xml(path, pages=(8, 35, 36))
    assert isinstance(parse_wasde_xml(path), list)


@pytest.mark.parametrize("name", ANSWERED)
def test_without_pages_the_review_s_changes_are_answered_as_by_0_3_0(
    tmp_path: Path, name: str
) -> None:
    """The file changed here is an input of the test, not an answer from ESMIS."""
    edit, _ = VARIANTS[name]
    assert parse_wasde_xml(edited(tmp_path, TODAY, edit)) == ANSWERED[name](records(TODAY))


@pytest.mark.parametrize(
    ("edit", "refused"),
    [
        (
            on_page("sr35", r' average="', ' Textbox99="'),
            r"sr35 table1: <region_group> gives the statistics .* it lacks \['average'\]",
        ),
        (
            on_page("sr18", r'<Cell cell_value\d+="([^"]*)" />', r"<Cell>\1</Cell>"),
            r"sr18: <Cell> holds the text '196\.16'",
        ),
    ],
    ids=["page 35's average under a layout name", "page 18's values as an element's text"],
)
def test_a_variant_of_an_older_form_is_refused_whole_where_its_pages_are_asked_for(
    tmp_path: Path, edit: Callable[[str], str], refused: str
) -> None:
    """The review's two changes of October 2014's whole file, on its sample, which 0.3.0
    refused whole and this reader answered in part.

    The file changed here is an input of the test, not an answer from ESMIS.
    """
    with pytest.raises(ValidationError, match=refused):
        parse_wasde_xml(edited(tmp_path, THIRD_FORM, edit), pages=(18, 35, 36, 37))


@pytest.mark.parametrize(
    ("edit", "pages", "refused"),
    [
        (
            without("sr35"),
            (18, 35, 36, 37),
            r"^wasde\.xml: the file holds pages 18, 36, 37, where 18, 35, 36, 37 were asked "
            r"for: it lacks 35$",
        ),
        (
            lambda text: text,
            (18, 35, 36),
            r"the file holds pages 18, 35, 36, 37, where 18, 35, 36 were asked for: it holds 37 "
            r"besides$",
        ),
    ],
    ids=["a page left out", "a page more"],
)
def test_a_file_without_the_pages_asked_for_is_refused_naming_them(
    tmp_path: Path, edit: Callable[[str], str], pages: tuple[int, ...], refused: str
) -> None:
    """The tasks ask for pages 8 to 37, all a month's file holds; a sample is read as cut.

    The file changed here is an input of the test, not an answer from ESMIS.
    """
    path = tmp_path / "wasde.xml"
    path.write_text(edit((SAMPLES / f"{THIRD_FORM}.xml").read_text(encoding="utf-8-sig")))
    with pytest.raises(ValidationError, match=refused):
        parse_wasde_xml(path, pages=pages)


def test_the_pages_asked_for_read_as_the_file_holds_them() -> None:
    """A whole file holds pages 8 to 37; a sample, read without them, its own."""
    assert range(8, 38) == wasde_xml.PAGES
    sample = SAMPLES / "sr08_sr35_sr36.xml"
    assert parse_wasde_xml(sample, pages=(8, 35, 36)) == parse_wasde_xml(sample)
