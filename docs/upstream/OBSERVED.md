# WASDE's release files and catalog, as observed

Notes, written by hand, on what no page of this snapshot documents: the layout of the
files a WASDE release carries and what ESMIS's list of WASDE releases holds
(`FETCHED.md`, "How this is captured"; sdk-core's conventions §3, sdk-core ADR-0020 decision
2). `scripts/refresh_upstream.py` neither writes nor checks this file, and `FETCHED.md`
lists it in a row of its own. What a note states holds for the files it was observed
in; a parser that relies on it is checked against the current release by its live test
(sdk-core ADR-0020 decision 6).

Each note ends with `Observed:`, its date and what it was read from: a file of the
release below by its name; a sample under `tests/fixtures/files/` or a recording under
`tests/fixtures/` by its path, a sample being a cut of one file whose provenance
`tests/fixtures/files/README.md` gives; a file of this snapshot by its path under
`docs/upstream/`, or by its URL at the commit that holds it where a later capture
replaced it. A note that no sample holds names the file alone.

## What it was written from

The October 2026 release, ESMIS release 796099, released 2026-10-09, downloaded on
2026-10-28 through xippios-usda-esmis's `download_release_file`:

| File | URL | Bytes | sha256 |
| --- | --- | --- | --- |
| wasde1026.xml | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 |
| wasde1026.xls | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xls | 354304 | 5beb5732b587807d10a12fddf58c1c1120a08891bef4f361a346ab68a7906025 |
| wasde1026.txt | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.txt | 122378 | a60aa93db2328a5ccc0e7a96c8f9f0093d6b168f44b31969635c5a34e54786f6 |
| wasde1026.pdf | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.pdf | 939374 | 6cc97c08be7e683b6114ae8e16d49fce2f21dce3ed3f9933b0acbd2d37e6840b |

The sizes agree with those ESMIS's page of the release printed on 2026-10-28 (917.36 KB,
119.51 KB, 346 KB and 3.4 MB, in units of 1024;
https://github.com/xippios/sdk-usda-wasde/blob/eea3bb95b6740f21adc77e4f5c99f19a0fb6a8a2/docs/upstream/pages/release-wasde.md).
The release history below is read from the 703 WASDE releases that xippios-usda-esmis's
`list_releases("wasde")` returned on 2026-10-28, every page of the list. The notes from
"Older and revised files" on were read from the other release files that each of them names.

## The four files

### What each file holds

| Kind | Format | Holds |
| --- | --- | --- |
| XML | UTF-8 with a byte order mark, CRLF line ends, indented by two spaces, which not every month's file is (Line layout, below) | the tables of pages 8 to 37, one element per page, values as printed text |
| XLS | Excel 97-2003 workbook (BIFF8, OLE2 signature `D0 CF 11 E0 A1 B1 1A E1`) | the narrative in sheet `WASDE Text`, the tables of pages 8 to 37 in sheets `Page 8` to `Page 37`, values as numbers |
| TXT | ASCII, CRLF line ends, at most 80 characters a line | the tables of pages 8 to 37 as printed, fixed width |
| PDF | PDF 1.6, 40 pages | the whole report: narrative, tables, back matter |

The numbers a task returns come from the XML, the XLS or the TXT, never from the PDF
(sdk-core ADR-0020 decision 4).

Observed: 2026-10-28, in `wasde1026.xml`, `wasde1026.xls`, `wasde1026.txt` and
`wasde1026.pdf`.

## XML

### Envelope

The file starts with a byte order mark and `<?xml version="1.0" encoding="utf-8"?>`. The
root is `<Report Name="wasde">`; its 30 children are `<sr08>` to `<sr37>`, one per
printed page 8 to 37, in page order, and each holds exactly one `<Report>` element whose
attributes describe the page:

| Attribute | On | Example |
| --- | --- | --- |
| `Name` | every page | `sr08` |
| `Report_Month` | every page | `October 2026` |
| `page_title` | every page | ` WASDE - 676 - 8`, with the leading space |
| `sub_report_title` | every page | `World and U.S. Supply and Use for Grains  1/` |
| `sub_report_subtitle` | sr08, sr09, sr10, sr14, sr18 to sr30 | `Million Metric Tons`, `(Million Metric Tons)` |
| `sub_report_footer` | sr08 to sr16, sr18 to sr24, sr26, sr28 to sr31 | the page's footnotes, `1/ Aggregate of local marketing years. …` |
| `sub_report_title2` | sr11, sr16, sr31, sr33 | the second table's title, `U.S. Wheat by Class: Supply and Use` |
| `sub_report_title3` | sr09 | `World and U.S. Supply and Use for Cotton  1/` |
| `sub_report_subtitle3` | sr09 | `Million 480-lb. Bales` |
| `sub_report_footer2` | sr09, sr25, sr27, sr31, sr32 | footnotes |
| `sub_report_footer3` | sr16, sr17, sr33, sr34 | footnotes |

On the reliability pages 35 to 37 the footnotes are the `sub_report_footer` of a table
element instead (`table1` on pages 35 and 36, `table4` on page 37). The page elements
range from 7239 bytes (`sr36`) to 238679 bytes (`sr33`) as they stand in the file.

Observed: 2026-10-28, in `wasde1026.xml`; every sample under
`tests/fixtures/files/wasde_xml/` keeps the file's bytes up to the root's opening tag and
its pages whole, among them `tests/fixtures/files/wasde_xml/sr08_sr35_sr36.xml` (pages
8, 35 and 36) and `tests/fixtures/files/wasde_xml/sr12_sr37.xml` (pages 12 and 37).

### Structure

The element names (`matrixN`, `TextboxN`, a `<group>_Collection` around the instances of
each group) are those of an XML export of SQL Server Reporting Services; the file does not
name its producer, so this is an inference. A page's `<Report>` holds its report items:
`matrix1` to `matrix6`, crosstabs, on pages 8 to 34, and `table1` to `table4` on the
reliability pages 35 to 37. Inside a matrix, every group is an element
`<prefix>_<name>_Collection` holding one element per instance, and the instance carries
its label as an attribute: `<m1_commodity_group commodity1="Total Grains 4/">`,
`<m1_year_group market_year1="2024/25">`, `<m1_month_group forecast_month1="Sep">`. The
value is an attribute of an empty `<Cell>` element at the end of the path:

```xml
<m1_attribute_group>
  <s3 attribute1="Total&#xD;&#xA;Supply">
    <s4>
      <Cell cell_value1="3653.72" />
```

A value's labels are therefore the attributes of its ancestors, read from the matrix
down. The names are numbered per matrix (`market_year1` in `matrix1`, `market_year4` in
the first matrix of page 14) and not consistently: the second matrix of page 11 carries
its attribute label on `m2_month_group` and its forecast month on `m2_attribute_group`,
and page 29's third matrix nests `forecast_month2` inside `region6`. The note Pages,
titles and the path to each value gives each matrix's chain.

Observed: 2026-10-28, in `wasde1026.xml`; samples
`tests/fixtures/files/wasde_xml/sr08_sr35_sr36.xml` (page 8's groups and cells) and
`tests/fixtures/files/wasde_xml/sr11_sr24.xml` (page 11's second matrix).

### Cells

| `Cell` attribute | Where | Count | What it holds |
| --- | --- | --- | --- |
| `cell_value1` to `cell_value6` | pages 8 to 30, 33, 34 | 5414 | a value as printed |
| `m1_cell_value1`, `m2_cell_value1` | pages 31, 32 | 475 | a value as printed |
| `wb_value` | page 16, the Mexico sugar table | 24 | a value as printed |
| `m1_unit_descr1` to `m1_unit_descr5`, `m2_unit_descr1` | pages 11, 12, 14 to 17, 33, 34 | 1422 | a unit as printed, on a row of its own (`Million Acres` before `Area Planted`), empty in the columns where the page prints none; the file repeats each unit row in every row group of its matrix, with its text (page 12's `Million Acres`, `Metric Tons` and `Million Metric Tons` in all 13 groups of its first matrix), and does not say which of them the page shows |
| `TextboxN`, `FormatFillerN`, `ReportFillerN`, `m1_filler2`, `m1_filler4`, `m2_filler2`, `m2_filler4`, `m3_filler2`, `m3_filler4`, `m1_formatfiller10` | most pages | 3126 | `filler` or `Filler` (36 `m1_filler2` cells on page 15 hold `1` to `4`): layout, no value of the table |
| none | most pages | 1090 | an empty `<Cell />` |

Observed: 2026-10-28, in `wasde1026.xml`, every page counted; samples
`tests/fixtures/files/wasde_xml/sr09_sr16.xml` (page 16's `wb_value`),
`tests/fixtures/files/wasde_xml/sr31_sr32.xml` (pages 31 and 32) and
`tests/fixtures/files/wasde_xml/sr12_sr37.xml` (page 12's unit rows).

### Values as printed

Of the 5913 value cells, 5883 hold a number as printed: digits with a decimal point
where the page prints one (`2858.26`, `824.20`), a comma as thousands separator (589
cells, `2,141`), a minus sign (33 cells). The rest are printed marks: on page 17 six
values carry the asterisks the page explains in its footnotes (`10.45 *`, `776 **`), and
on pages 26 and 27, 24 cells hold a footnote marker instead of a value (`3/`). A unit can
be split over several unit cells where the page prints it on two lines
(`Million 480 ` and ` Pound Bales`).

Observed: 2026-10-28, in `wasde1026.xml`, every value cell counted; on 2026-11-27 in the
sample `tests/fixtures/files/wasde_xml/sr17.xml`, page 17 whole, its six marked values and
the footnotes of its asterisks. No sample holds pages 26 or 27.

### Units on elements

Units also stand on elements: `m1_unit_description1` and `m2_unit_description1` (pages
31, 32), `m2_unit_descr1` (page 11) and `m2_Unit_Description1` (page 16) are attributes
of the elements in a value's path. Each holds the text of its own column's cell, so a unit
printed across columns is split over them (`Million` over Broiler and ` Pounds` over
Turkey on page 31, `Million` and `Bushels` over two of page 11's six classes), and the
other columns hold an empty one. The XML thus carries no per-row unit for these pages;
the XLS and the TXT print the unit rows in place (XLS, below).

Observed: 2026-10-28, in `wasde1026.xml`; samples
`tests/fixtures/files/wasde_xml/sr31_sr32.xml` (pages 31 and 32),
`tests/fixtures/files/wasde_xml/sr11_sr24.xml` (page 11) and
`tests/fixtures/files/wasde_xml/sr09_sr16.xml` (page 16).

### Layout text and the commodity headings

Other attributes on elements are layout text, not labels of a value: `m1_filler1` and its
like (`Filler`), page 13's `Textbox2` in a value's path (`Million Bushels` in 42 of 168),
page 31's `Textbox17` and `m2_formatfiller7` (`Annual`, over rows without values), page
34's `m1_attribute_title1` (`Milk Prices 2/` once, empty six times), and page 35's
`commodity_attribute2` (`Percent`, as `Textbox41` and `textbox4` on pages 36 and 37). The
U.S. pages print a commodity heading over each matrix (`FEED GRAINS` and `CORN` on page
12, `SORGHUM`, `BARLEY` and `OATS` on page 13) that no attribute of the file holds: there
the matrix tells the commodities apart, and the XLS prints the heading (XLS, below).

Observed: 2026-10-28, in `wasde1026.xml`; samples
`tests/fixtures/files/wasde_xml/sr13_sr34.xml` (pages 13 and 34),
`tests/fixtures/files/wasde_xml/sr31_sr32.xml` (page 31) and
`tests/fixtures/files/wasde_xml/sr12_sr37.xml` (page 12).

### Labels as printed

Labels keep the page's text: a line break inside a label is a CR LF
(`Total&#xD;&#xA;Supply`; 4444 such breaks in the labels of the file, none in the page
attributes), footnote markers stay (`Trade 2/`, `Total&#xD;&#xA;Use 3/`, `World  3/`), and
the leading spaces that indent a row stay (`  Supply, Total 3/`), as do the two trailing
ones (`Area Harvested `). The year and month labels the October 2026 file uses:

| Label | Values | Pages |
| --- | --- | --- |
| `market_yearN` | `2024/25`, `2025/26 Est.`, `2026/27 Proj.` | 11 to 17 |
| `market_yearN` | `2024/25`, `2025/26 (Est.) `, `2026/27 (Proj.) `, with the trailing space | 8 to 11 |
| `market_yearN` | `2024`, `2025`, `2026 Proj.`, `2027 Proj.` | 33, 34 |
| `region_headerN` | `2024/25`, `2025/26 Est.`, `2026/27 Proj.`: the year heads the matrix | 18 to 30 |
| `m1_market_year1`, `m2_market_year1` | `2025`, `2026`, `2027`, `2026 Proj.`, `2027 Proj.` | 31, 32 |
| `forecast_monthN` | `Sep`, `Oct`, or empty for a year that is not projected | 8 to 17, 19, 21, 23, 25, 27 to 30, 33, 34 |
| `forecast_monthN` | `September`, `October` as well | 12 to 15 |
| `wb_forecast_month_desc` | `Sep`, `Oct` | 16 |
| `m1_forecast_month1`, `m2_forecast_month1` | quarters `I` to `IV`, with `*` when projected, `Annual`, `Sep Proj.`, `Oct Proj.` | 31 |
| `m1_forecast_month1` | `Sep`, `Oct`, or empty | 32 |

Observed: 2026-10-28, in `wasde1026.xml`, every label counted; the six samples under
`tests/fixtures/files/wasde_xml/` hold pages 8, 9, 11, 12, 13, 16, 24, 31, 32 and 34 to
37 whole.

### Reliability pages 35 to 37

These pages have tables, not matrices, and no `Cell` elements: each row is one element
whose attributes are its labels and its values. On pages 35 and 36 a `region_group`
carries `region` and the seven values `root_mean_square_error`, `confidence_interval`,
`average`, `smallest`, `largest`, `below_final` and `above_final`, inside an
`attribute_group` (`attribute`: `Production`) inside a `commodity_group` (`commodity`:
`WHEAT`). The `commodity_group` carries `Percent` in `commodity_attribute2` (page 35),
`Textbox41` (page 36) or `textbox4` (page 37), and on pages 36 and 37 a `commodity_label`
with the commodity's unit (`Million Metric Tons`, `Million Bushels`); page 35's footnote
explains the measures. On page 37 the commodity label is `commodity1` on the
`commodity_group` of table 1 and `commodity2` to `commodity4` on `commodity_group2` to
`commodity_group4` in tables 2 to 4; the values sit on `attribute_group` (suffix `1`:
`root_mean_square_error1`, …) and on `commodity_group2` to `commodity_group4` (suffixes
`2` to `4`). Page 36's footnote says that no WASDE was published in October 2013 or
October 2025.

Observed: 2026-10-28, in `wasde1026.xml`; samples
`tests/fixtures/files/wasde_xml/sr08_sr35_sr36.xml` (pages 35 and 36, page 36's
footnote among them) and `tests/fixtures/files/wasde_xml/sr12_sr37.xml` (page 37).

### Pages, titles and the path to each value

| Page | Titles | Item: labels from the outside in → value (cells) | Values |
| --- | --- | --- | --- |
| `sr08`, 8 | World and U.S. Supply and Use for Grains  1/ | matrix1: `commodity_header1` › `commodity1` › `market_year1` › `forecast_month1` › `attribute1` → `cell_value1` (80)<br>matrix2: `commodity_header2` › `commodity2` › `market_year2` › `forecast_month2` › `attribute2` → `cell_value2` (80) | 160 |
| `sr09`, 9 | World and U.S. Supply and Use for Grains, Continued  1/<br>World and U.S. Supply and Use for Cotton  1/ | matrix1: `commodity_header1` › `commodity1` › `market_year1` › `forecast_month1` › `attribute1` → `cell_value1` (80)<br>matrix2: `region2` › `market_year2` › `forecast_month2` › `attribute2` → `cell_value2` (60) | 140 |
| `sr10`, 10 | World and U.S. Supply and Use for Oilseeds  1/ | matrix1: `commodity_header1` › `commodity1` › `market_year1` › `forecast_month1` › `attribute1` → `cell_value1` (60)<br>matrix2: `commodity_header2` › `commodity2` › `market_year2` › `forecast_month2` › `attribute2` → `cell_value2` (60)<br>matrix3: `commodity_header3` › `commodity3` › `market_year3` › `forecast_month3` › `attribute3` → `cell_value3` (60) | 180 |
| `sr11`, 11 | U.S. Wheat Supply and Use  1/<br>U.S. Wheat by Class: Supply and Use | matrix1: `attribute1` › `market_year1` › `forecast_month1` → `cell_value1` (60)<br>matrix2: `market_year2` › `attribute2` › `forecast_month2` › `attribute_group2` › `m2_unit_descr1` → `cell_value2` (138) | 198 |
| `sr12`, 12 | U.S. Feed Grain and Corn Supply and Use  1/ | matrix1: `attribute1` › `market_year1` › `forecast_month1` → `cell_value1` (52)<br>matrix2: `attribute2` › `market_year2` › `forecast_month2` → `cell_value2` (60) | 112 |
| `sr13`, 13 | U.S. Sorghum, Barley, and Oats Supply and Use  1/ | matrix1: `attribute1` › `market_year1` › `forecast_month1` › `Textbox2` → `cell_value1` (56)<br>matrix2: `attribute2` › `market_year2` › `forecast_month2` → `cell_value2` (56)<br>matrix3: `attribute3` › `market_year3` › `forecast_month3` → `cell_value3` (56) | 168 |
| `sr14`, 14 | U.S. Rice Supply and Use  1/ | matrix1: `attribute4` › `market_year4` › `forecast_month4` → `cell_value4` (60)<br>matrix2: `attribute5` › `market_year5` › `forecast_month5` → `cell_value5` (40)<br>matrix3: `attribute6` › `market_year6` › `forecast_month6` → `cell_value6` (48) | 148 |
| `sr15`, 15 | U.S. Soybeans and Products Supply and Use (Domestic Measure)  1/ | matrix1: `attribute4` › `market_year4` › `forecast_month4` → `cell_value4` (56)<br>matrix2: `attribute5` › `market_year5` › `forecast_month5` → `cell_value5` (44)<br>matrix3: `attribute6` › `market_year6` › `forecast_month6` → `cell_value6` (36) | 136 |
| `sr16`, 16 | U.S. Sugar Supply and Use  1/<br>Mexico Sugar Supply and Use and High Fructose Corn Syrup Consumption 1/ | matrix1: `attribute4` › `market_year4` › `forecast_month4` → `cell_value4` (88)<br>matrix2: `market_year2` › `wb_forecast_month_desc` › `attr_desc` › `m2_Unit_Description1` → `wb_value` (24) | 112 |
| `sr17`, 17 | U.S. Cotton Supply and Use  1/ | matrix1: `attribute4` › `market_year4` › `forecast_month4` → `cell_value4` (52) | 52 |
| `sr18`, 18 | World Wheat Supply and Use  1/ | matrix1: `region_header1` › `region1` › `attribute1` → `cell_value1` (161)<br>matrix2: `region_header2` › `region2` › `attribute2` → `cell_value2` (161) | 322 |
| `sr19`, 19 | World Wheat Supply and Use  1/  (Cont'd.) | matrix1: `region_header1` › `region1` › `forecast_month1` › `attribute1` → `cell_value1` (322) | 322 |
| `sr20`, 20 | World Coarse Grain Supply and Use  1/ | matrix1: `region_header1` › `region1` › `attribute1` → `cell_value1` (140)<br>matrix2: `region_header2` › `region2` › `attribute2` → `cell_value2` (140) | 280 |
| `sr21`, 21 | World Coarse Grain Supply and Use  1/  (Cont'd.) | matrix1: `region_header1` › `region1` › `forecast_month1` › `attribute1` → `cell_value1` (280) | 280 |
| `sr22`, 22 | World Corn Supply and Use  1/ | matrix1: `region_header1` › `region1` › `attribute1` → `cell_value1` (133)<br>matrix2: `region_header2` › `region2` › `attribute2` → `cell_value2` (133) | 266 |
| `sr23`, 23 | World Corn Supply and Use  1/  (Cont'd.) | matrix1: `region_header1` › `region1` › `forecast_month1` › `attribute1` → `cell_value1` (266) | 266 |
| `sr24`, 24 | World Rice Supply and Use  (Milled Basis)  1/ | matrix1: `region_header1` › `region1` › `attribute1` → `cell_value1` (138)<br>matrix2: `region_header2` › `region2` › `attribute2` → `cell_value2` (138) | 276 |
| `sr25`, 25 | World Rice Supply and Use  (Milled Basis)  1/  (Cont'd.) | matrix1: `region_header1` › `region1` › `forecast_month1` › `attribute1` → `cell_value1` (276) | 276 |
| `sr26`, 26 | World Cotton Supply and Use  1/ | matrix3: `region_header3` › `region3` › `attribute3` → `cell_value3` (147)<br>matrix4: `region_header4` › `region4` › `attribute4` → `cell_value4` (147) | 294 |
| `sr27`, 27 | World Cotton Supply and Use  1/ | matrix2: `region_header2` › `region2` › `forecast_month2` › `attribute2` → `cell_value2` (294) | 294 |
| `sr28`, 28 | World Soybean Supply and Use  1/ | matrix4: `region_header4` › `region4` › `attribute4` → `cell_value4` (91)<br>matrix5: `region_header5` › `region5` › `attribute5` → `cell_value5` (91)<br>matrix3: `region_header2` › `region2` › `forecast_month2` › `attribute2` → `cell_value2` (182) | 364 |
| `sr29`, 29 | World Soybean Meal Supply and Use  1/ | matrix4: `region_header4` › `region4` › `attribute4` → `cell_value4` (78)<br>matrix5: `region_header5` › `region5` › `attribute5` → `cell_value5` (78)<br>matrix6: `region_header6` › `region6` › `forecast_month2` › `attribute6` → `cell_value6` (156) | 312 |
| `sr30`, 30 | World Soybean Oil Supply and Use  1/ | matrix4: `region_header4` › `region4` › `attribute4` → `cell_value4` (72)<br>matrix5: `region_header5` › `region5` › `attribute5` → `cell_value5` (72)<br>matrix6: `region_header6` › `region6` › `forecast_month2` › `attribute6` → `cell_value6` (144) | 288 |
| `sr31`, 31 | U.S. Quarterly Animal Product Production  1/<br>U.S. Quarterly Prices for Animal Products | matrix1: `m1_market_year1` › `m1_forecast_month1` › `m1_commodity1` › `m1_unit_description1` → `m1_cell_value1` (117)<br>matrix2: `m2_market_year1` › `m2_forecast_month1` › `m2_commodity1` › `m2_unit_description1` → `m2_cell_value1` (78) | 195 |
| `sr32`, 32 | U.S. Meats Supply and Use | matrix1: `m1_commodity1` › `m1_market_year1` › `m1_forecast_month1` › `m1_attribute1` › `m1_unit_description1` → `m1_cell_value1` (280) | 280 |
| `sr33`, 33 | U.S. Egg Supply and Use<br>U.S. Milk Supply and Use | matrix1: `attribute4` › `market_year4` › `forecast_month4` → `cell_value4` (54)<br>matrix2: `attribute5` › `market_year5` › `forecast_month5` → `cell_value5` (96) | 150 |
| `sr34`, 34 | U.S. Dairy Prices | matrix1: `attribute5` › `market_year5` › `forecast_month5` → `cell_value5` (42) | 42 |
| `sr35`, 35 | Reliability of October Projections 1/ | table1: rows `region_group`, 7 values each (36 rows) | 36 rows |
| `sr36`, 36 | Reliability of October Projections  (Continued) 1/ | table1: rows `region_group`, 7 values each (24 rows) | 24 rows |
| `sr37`, 37 | Reliability of United States October Projections  1/ | table1: rows `attribute_group` (24); table2: `commodity_group2` (4); table3: `commodity_group3` (1); table4: `commodity_group4` (1); 7 values each | 30 rows |

The world pages run in pairs, the historical and estimated years on the first page and
the projected year, by forecast month, on the second (`(Cont'd.)` in the title on pages
19, 21, 23 and 25; page 27 repeats page 26's title); soybeans, soybean meal and soybean
oil hold all three years on one page each (28 to 30).

Observed: 2026-10-28, in `wasde1026.xml`, every page; the six samples under
`tests/fixtures/files/wasde_xml/` hold pages 8, 9, 11, 12, 13, 16, 24, 31, 32 and 34 to
37 whole.

### Older and revised files

The reader reads these 29 XML files of 26 months whole, 30 pages and 34 tables each, at least
one of each year from 2010 to 2026. They were downloaded without a key on 2026-11-23, 2026-11-27
and 2026-12-03, those of the last two days by `scripts/probe_releases.py`, but the second of
August 2013, by `scripts/cut_sample.py`. A form is named after the month of the sample that
holds it:

| Month | Release | File | Bytes | sha256 | Form | Records |
| --- | --- | --- | --- | --- | --- | --- |
| 2010-07 | 95659 | wasde-07-09-2010.xml | 3719364 | e32c2378a008cf9fe5f6ba2861863c0cd78f5e89587a2abb56caa57c577908ed | July 2010 | 6189 |
| 2010-08 | 95658 | wasde-08-12-2010.xml | 3718176 | ca73a81d35aede57a63cc03825b4f3e2e48570df5954b011dba86842e5cfe105 | April 2011 | 6189 |
| 2010-10 | 95656 | wasde-10-08-2010.xml | 2114658 | 0c372e89d9c305a19aac2328e1089705f9e7c433780099da6975982d2853ac10 | April 2011 | 6192 |
| 2011-01 | 95652 | wasde-01-12-2011.xml | 2107948 | 5c48758c5200582c23a745cb7c398f42d29d35a67528fd7562a05b1092dc1e1a | April 2011 | 6199 |
| 2011-04 | 95649 | wasde-04-08-2011.xml | 2112947 | 6efb60f1937d05e26be6f86f43194c96de71d0cae89159cad6a45048a7293129 | April 2011 | 6203 |
| 2011-07 | 95646 | wasde-07-12-2011.xml | 2121380 | 10c2bf1fcad64b3677a2d664d6fdbab6558f3d176b95e976adc76292522b0404 | October 2014 | 6283 |
| 2012-08 | 95633 | wasde-08-10-2012.xml | 2115777 | 174eb78cba36f287d3cdbdab3889432d43dc362ad630d77b761a223a28c3441d | October 2014 | 6275 |
| 2013-07 | 95622 | wasde-07-11-2013.xml | 2130773 | 8fb87c1c2bc05ea258af4b696e7b12108aa7d1086fbcde7a97a503e1d0deef96 | October 2014 | 6311 |
| 2013-08 | 95621 | ORIGwasde-08-12-2013.xml | 2129780 | 072337623d4242742abb994af4abfe73021089ee0bfa7de0f883f3ebae90cd15 | October 2014 | 6311 |
| 2013-08 | 95621 | wasde-08-12-2013.xml | 2129780 | 072337623d4242742abb994af4abfe73021089ee0bfa7de0f883f3ebae90cd15 | October 2014 | 6311 |
| 2014-10 | 95607 | wasde-10-10-2014.xml | 2082761 | db9cea77ef6a98b434bb6a09ee71698a24b68b66af28bf27787f622c51308e68 | October 2014 | 6290 |
| 2015-04 | 95601 | wasde-04-09-2015.xml | 2084289 | db9bad6e4fb91a57a4263e2af1f2d2ef7705a051e1e8efdd8a17772aba77031f | October 2014 | 6309 |
| 2015-07 | 95598 | wasde-07-10-2015.xml | 2049484 | c7ad8395e8faf4d66308bc363aa8a95983f12de5f76f490a64103f8fa6a6e29f | October 2014 | 6265 |
| 2015-08 | 95597 | wasde-08-12-2015.xml | 1986093 | 9035d21eeeef776d80f23a25c204e907623e43aad61d0abd84e7050572c7f0b6 | October 2026 | 6237 |
| 2015-10 | 95595 | wasde-10-09-2015.xml | 1985743 | e7fb80503592efd638012c97247c6411eeb545be37e764ee798853de79ceea84 | October 2026 | 6237 |
| 2016-10 | 95583 | wasde-10-12-2016.xml | 1985425 | d1dc6bebc99f3250026bfbcc66a1d0dd1fa19466ac7acbe1e554a5f2d6fbb6a7 | October 2026 | 6237 |
| 2017-11 | 95570 | wasde-11-09-2017.xml | 1985110 | ac283becc269b1c7aab8bdc78b58ab480ea53f274974690fbf8219a6d9dfdab3 | October 2026 | 6237 |
| 2018-08 | 95561 | wasde-08-10-2018.xml | 1985649 | 354b4f273f5ce16b13210334e657b18d58ba7fe56195d411c6aec81b54316756 | October 2026 | 6237 |
| 2018-12 | 95556 | latest.xml | 3454224 | 27ff2c80034616c654e2e46efbac801b751f539763178cd72ac6cd3ec3e2d00e | October 2026 | 6237 |
| 2019-11 | 95546 | latest.xml | 2032160 | d57a2be34a292177b4f99859e7115eb0d0fc90f8cc4b02d998d9bddfd7b1491d | October 2026 | 6473 |
| 2019-11 | 95545 | latest.xml | 2032160 | d57a2be34a292177b4f99859e7115eb0d0fc90f8cc4b02d998d9bddfd7b1491d | October 2026 | 6473 |
| 2019-11 | 95544 | latest.xml | 2032160 | d57a2be34a292177b4f99859e7115eb0d0fc90f8cc4b02d998d9bddfd7b1491d | October 2026 | 6473 |
| 2020-10 | 95533 | latest.xml | 2033128 | 91b6ad1ff5c86636523e8cb7dcf646e88f9288da08e82b42e03c11baab2d6195 | October 2026 | 6473 |
| 2021-02 | 95529 | latest.xml | 2032107 | b005dcda8c124385a03ed16129b31f0c2e5d6a081e209e6897d76a7316503509 | October 2026 | 6481 |
| 2022-09 | 95510 | wasde0922.xml | 2034775 | 05fca8f281d757a10f540ea65a007b2e033bf76a48a3045e4386525aa34f83c5 | October 2026 | 6495 |
| 2023-10 | 95497 | wasde1023.xml | 2053092 | ef7f11aa7e7fc3233402d1cd254b6754c9278c82bf94ed68a4a6828e0d5984ff | October 2026 | 6543 |
| 2024-12 | 95483 | wasde1224v2.xml | 2052263 | 71bc46339a77ceca168ee97b0d37db5d1411ab8b2387b7aecfe7f991d324977c | October 2026 | 6543 |
| 2025-05 | 96165 | wasde0525v2.xml | 2024450 | b7a133dabca19e9f85dc4c1323c3dd0d0c89b62c85542d9943e04ebda644ab2b | October 2026 | 6477 |
| 2026-11 | 796142 | wasde1126.xml | 2052149 | c285bbba0e9228dfa91f255cdbdacc7612718162d264fe09fe53050ce016780a | October 2026 | 6543 |

Beside layout fillers, the forms differ in how a file names its elements and in pages 35 to 37
alone:

- **July 2010**, the first XML: every element stands in the namespace `wasde`, the root carries
  an `xsi:schemaLocation`, and the root and each page name themselves with `name`, not `Name`.
  The `<Report>` of pages 35 to 37 holds that name alone. The page's first table states the
  rest: the month as `ReportDate` (page 35), `m1_ReportDate` (36) or `Textbox1` (37), the page's
  title as `sub_report_header`, the table's as `sub_report_title`, a `sub_report_subtitle`
  (`Differences between projected & final estimate, …`) and the notes as `page1_notes` (35) or
  `footnote` (36); page 37's stand on its last table as `sub_report_footer`, as they do today. A
  row has six statistics: `average_percent`, `average_difference`, `max_below`, `max_above`,
  `below_final` and `above_final`.
- **April 2011**: as July 2010 on pages 35 to 37, with neither the namespace nor the
  `xsi:schemaLocation`, and with `Name`.
- **October 2014**: as April 2011, but a row has today's seven statistics (Reliability pages 35
  to 37, above) and the table no subtitle.
- **October 2026**: today's, whose `<Report>` states all this on every page.

One more difference does not follow the forms: the cells of page 33 carry a second unit,
`m1_unit_descr2` (`"Million"`, `" Pounds"`), in the nine files from July 2010 to August 2013, and in
none from October 2014 on, so the files of the form named October 2014 differ in it. The reader
passes over it, as over every unit attribute of the U.S. pages.

The form changed between July and August 2010, between April and July 2011 and between July and
August 2015. The files of May and June 2011 are unread, so the second change is known to these
three months alone. A file that has none of the four forms is refused whole, after its
download, with the page, the element and the attribute.

Each of the 29 files holds pages 8 to 37 in that order, each `<srNN>` without an attribute and
with the number of its page in its `page_title`; no text stands outside an attribute, every
report item gives values, a cell that gives one carries nothing else, and every row of pages 35
to 37 gives all of the seven statistics or all of the six, each once. A task, which asks the
reader for pages 8 to 37, refuses a file that differs in one of these whole too, with the page
and what it lacks or holds.

The units of `average_difference`, `max_below` and `max_above` are those of the table, as July
2010's workbook prints them over the columns. The numbers of pages 35 to 37 are those of the same
release's workbook, in the same order, in every older month whose workbook was read: 540 in July
2010, 630 each in August 2012 and July 2013.

| Month | Release | Workbook | Bytes | sha256 |
| --- | --- | --- | --- | --- |
| 2010-07 | 95659 | wasde-07-09-2010.xls | 304128 | baddad70943d2e72f3ad2c0178de13bccea903685b57ad0e6ed756581b538fd5 |
| 2012-08 | 95633 | wasde-08-10-2012.xls | 339968 | c14c80c96092c2bdb5a02d6a997ac1a0a2affd95420a463160e7f891f12efa84 |
| 2013-07 | 95622 | wasde-07-11-2013.xls | 299520 | dbd0e83faa414fb85287ebc170518836310458e038149c107a485d7ec13481e9 |
| 2013-07 | 95622 | ORIGwasde-07-11-2013.xls | 343040 | 2ac6429bb98960358176e2b8f1a768069a256ba0e0c2f844bb7662299eb51a17 |
| 2013-07 | 95622 | R1wasde-07-11-2013.xls | 298496 | 1f2337ab01a487fc5fcf90ace72935bbb73edbc9715267c60742b935e3942a41 |

Observed: 2026-12-03, in the files above, downloaded through ESMIS's `findById` and file
URLs; samples `tests/fixtures/files/wasde_xml/2010_07_sr18_sr35_sr36_sr37.xml`,
`tests/fixtures/files/wasde_xml/2011_04_sr35_sr36_sr37.xml` and
`tests/fixtures/files/wasde_xml/2014_10_sr18_sr35_sr36_sr37.xml`, the three older forms;
recordings `tests/fixtures/release_find_by_identifier/wasde_page8.json`, the releases of
2010-02 to 2012-01 with their files, and `tests/fixtures/release_find_by_id/95659.json`.

### Line layout

The files differ in their line layout, which the reader does not read. Four of the 26 files of
the table above with October 2026's own break their lines with CR LF and indent each element by
two spaces, 3,454,224 to 3,719,364 bytes: those of 2010-07, 2010-08, 2018-12 (`latest.xml` of
release 95556) and 2026-10. The other 23 stand on one line, without a CR, an LF or an indent
between the elements, 1,985,110 to 2,130,773 bytes, the November 2026 file among them: release
796142's `wasde1126.xml`, 2,052,149 bytes, sha256
`c285bbba0e9228dfa91f255cdbdacc7612718162d264fe09fe53050ce016780a`. Every file starts with the
byte order mark, and in every file a line break inside a label is written `&#xD;&#xA;`, from
4,160 of them in April 2011 to 4,444 since October 2023, November 2026 and October 2026 among
them. So the size of a month's XML says nothing of its form: the latest file that the live run
downloads is about 2 MB where it stands on one line and about 3.5 MB where it is indented
(https://github.com/xippios/sdk-usda-wasde/issues/42).

Observed: 2026-12-03, in the files of the table above, read from disk, which sent no request,
and in `wasde1026.xml`; the samples keep a file's bytes up to the root's opening tag and its
pages whole with the line breaks between them, `tests/fixtures/files/wasde_xml/2010_07_sr18_sr35_sr36_sr37.xml`
indented and `tests/fixtures/files/wasde_xml/2011_04_sr35_sr36_sr37.xml` on one line.

### Subtitles that are no unit

A page's subtitle is the unit of its tables' values where the page holds no unit attribute
(Units on elements, above), and else the reader reads it as no unit. In the 26 files of the
table above two subtitles are no value's unit:

- page 14's, `(Rough Equivalent of Rough and Milled Rice)`, in every file: the page has unit
  rows, and the subtitle alone states the basis of its U.S. rice figures, where the world pages
  state theirs in the title, `World Rice Supply and Use  (Milled Basis)  1/`;
- that of pages 35 to 37, `Differences between projected & final estimate, 1981/82-2009/10 1/`,
  `2/` on page 37, in the five files from July 2010 to April 2011, the form of either month: a
  statistic takes no subtitle as its unit. The note of `1/` stands on page 36, `Final estimate
  for 1981/82-2008/09 is defined as the first November estimate following the marketing year,
  and for 2009/10 last month's estimate.` in July 2010, and that of page 37's `2/` on page 37.
  Page 35 prints none of its notes, as in November 2026 (November 2026, cell by cell, below).

No other page of these files has a subtitle that is no unit, and no reliability page has a
subtitle from July 2011 on. A record carries such a subtitle after its other footnotes, as a
note without a mark, with the note of each of its marks
(https://github.com/xippios/sdk-usda-wasde/issues/76,
https://github.com/xippios/sdk-usda-wasde/issues/85).

Observed: 2026-12-03, in the files of the table above, read from disk, which sent no request;
samples `tests/fixtures/files/wasde_xml/sr14.xml`,
`tests/fixtures/files/wasde_xml/2010_07_sr18_sr35_sr36_sr37.xml` and
`tests/fixtures/files/wasde_xml/2011_04_sr35_sr36_sr37.xml`.

### Row labels

The row labels of a month's records, `attribute`, are 88 to 93 as read, in 110 to 138 texts as
printed, in the 26 files of the table above: a label stands with an indent, a line break or a
mark in some tables and without in others, `Ending Stocks` on page 11, `  Ending Stocks` on page
14 and `Ending&#xD;&#xA;Stocks` on the world pages, all `Ending Stocks` as read. The fewest texts,
110, are January 2011's, the most, 138, April 2015's, and November 2026 has 132 for 88 labels.
The values of page 31, whose rows are quarters and its columns the commodities, and of page
37's animal products carry no row label, 231 to 237 a month. Two labels differ in their case
alone, `Ending Stocks` and page 15's `Ending stocks`.

Observed: 2026-12-03, in the files of the table above, read from disk with the reader, which
sent no request; sample `tests/fixtures/files/wasde_xml/sr11_sr24.xml`, which holds page 11's
and page 24's.

## XLS

### Sheets

The workbook has 31 sheets: `WASDE Text`, then `Page 8` to `Page 37`, one per printed
table page, named after it. Strings are stored as UTF-16 (codepage 1200 in the file).

Observed: 2026-10-28, in `wasde1026.xls`, read with xlrd; the sample
`tests/fixtures/files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls`, cut on 2026-11-27, holds six of
its sheets, `WASDE Text`, `Page 8` and `Page 12` to `Page 15`, copied cell by cell into a
workbook written with xlwt, so it keeps neither the other sheets nor the codepage.

### The narrative sheet

`WASDE Text` is one column of 26 rows: row 0 is `WASDE - 676` followed by a carriage
return, row 1 is empty, and rows 2 to 25 are the report's narrative, one paragraph a
row, as the PDF prints it on pages 1 to 5 (`WHEAT: The outlook for 2026/27 U.S. wheat …`
to the cotton paragraphs).

Observed: 2026-10-28, in `wasde1026.xls`, read with xlrd; sample
`tests/fixtures/files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls`, its sheet `WASDE Text`.

### Page sheets

A page sheet starts with the report month (`October 2026`), the page title
(` WASDE - 676 - 11`) and the table title (`U.S. Wheat Supply and Use  1/`), one row each
with an empty row between them: rows 0, 2 and 4, except on `Page 9`, where they are rows
1, 3 and 5. A subtitle row follows where the page prints one. Then each table is laid
out as the page prints it, which differs from sheet to sheet:

- row labels (commodity, region, attribute, market year, forecast month) in the first
  columns, column labels (attributes, market years, forecast months, classes) in header
  rows; a line break inside a label is a line feed here (`Total\nSupply`), where the XML
  has CR LF;
- values as numbers (floating point: `855.0`, `2858.26`), except the printed marks, which
  are text as in the XML (`10.45 *`, `3/`);
- a unit as text on a row of its own, in a value column, before the rows it governs
  (`Million Acres` in column 9 of row 10 on `Page 11`);
- `filler` as text where the XML has a filler cell (a blank line between groups on
  `Page 8`);
- on `Page 12` to `Page 15`, a block title in column 0 of each block's header row, the
  row whose other cells hold the market years (`FEED GRAINS` in row 8 and `CORN` in row
  29 of `Page 12`), one per matrix of the XML's page, in the same order (Block titles of
  pages 12 to 15, below); `Page 11`, `Page 16` and `Page 17` leave column 0 of their
  header row empty;
- the footnotes in the last row, in column 0.

Observed: 2026-10-28, in `wasde1026.xls`, read with xlrd; sample
`tests/fixtures/files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls`, its sheet `Page 8`, and on
2026-11-27 its sheets `Page 12` to `Page 15`, the block titles.

### Block titles of pages 12 to 15

The block titles that the sheets `Page 12` to `Page 15` print, in sheet order, beside the
title that the XML's page of the same number prints; the Nth title stands over the table
of the page's Nth matrix, and the XML holds none of them (Layout text and the commodity
headings, above):

| Sheet | The XML page's title | Block titles |
| --- | --- | --- |
| `Page 12` | U.S. Feed Grain and Corn Supply and Use  1/ | `FEED GRAINS`, `CORN` |
| `Page 13` | U.S. Sorghum, Barley, and Oats Supply and Use  1/ | `SORGHUM`, `BARLEY`, `OATS` |
| `Page 14` | U.S. Rice Supply and Use  1/ | `TOTAL RICE`, `LONG-GRAIN RICE`, `MEDIUM & SHORT-GRAIN RICE` |
| `Page 15` | U.S. Soybeans and Products Supply and Use (Domestic Measure)  1/ | `SOYBEANS`, `SOYBEAN OIL`, `SOYBEAN MEAL` |

The same eleven titles stand in July 2010's workbook, in other columns (Block titles in
older workbooks, below).

Observed: 2026-11-27, in `wasde1026.xls`, read with xlrd, and `wasde1026.xml`; samples
`tests/fixtures/files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls`,
its sheets `Page 12` to `Page 15`, `tests/fixtures/files/wasde_xml/sr12_sr37.xml`,
`tests/fixtures/files/wasde_xml/sr13_sr34.xml`, `tests/fixtures/files/wasde_xml/sr14.xml`
and `tests/fixtures/files/wasde_xml/sr15.xml`.

### Columns with numbers

Value columns are not contiguous on some sheets: `Page 11` has 13 columns, its first
table's values in columns 4, 6, 9 and 11. Rows × columns and the columns that hold
numbers (counted from 0):

| Sheet | Rows × columns | Columns with numbers |
| --- | --- | --- |
| Page 8 | 63 × 8 | 3, 4, 5, 6, 7 |
| Page 9 | 64 × 8 | 3, 4, 5, 6, 7 |
| Page 10 | 70 × 8 | 3, 4, 5, 6, 7 |
| Page 11 | 58 × 13 | 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 |
| Page 12 | 51 × 5 | 1, 2, 3, 4 |
| Page 13 | 66 × 5 | 1, 2, 3, 4 |
| Page 14 | 65 × 5 | 1, 2, 3, 4 |
| Page 15 | 60 × 5 | 1, 2, 3, 4 |
| Page 16 | 50 × 12 | 2, 3, 4, 5, 6, 7, 8, 9, 10, 11 |
| Page 17 | 29 × 5 | 1, 2, 3, 4 |
| Page 18 | 61 × 8 | 1, 2, 3, 4, 5, 6, 7 |
| Page 19 | 58 × 9 | 2, 3, 4, 5, 6, 7, 8 |
| Page 20 | 57 × 8 | 1, 2, 3, 4, 5, 6, 7 |
| Page 21 | 52 × 9 | 2, 3, 4, 5, 6, 7, 8 |
| Page 22 | 57 × 8 | 1, 2, 3, 4, 5, 6, 7 |
| Page 23 | 51 × 9 | 2, 3, 4, 5, 6, 7, 8 |
| Page 24 | 63 × 7 | 1, 2, 3, 4, 5, 6 |
| Page 25 | 59 × 8 | 2, 3, 4, 5, 6, 7 |
| Page 26 | 57 × 8 | 1, 2, 3, 4, 5, 6, 7 |
| Page 27 | 56 × 9 | 2, 3, 4, 5, 6, 7, 8 |
| Page 28 | 70 × 9 | 2, 3, 4, 5, 6, 7, 8 |
| Page 29 | 70 × 8 | 2, 3, 4, 5, 6, 7 |
| Page 30 | 64 × 8 | 2, 3, 4, 5, 6, 7 |
| Page 31 | 55 × 16 | 0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 |
| Page 32 | 53 × 11 | 1, 3, 4, 5, 6, 7, 8, 9, 10 |
| Page 33 | 48 × 7 | 1, 2, 3, 4, 5, 6 |
| Page 34 | 22 × 7 | 1, 2, 3, 4, 5, 6 |
| Page 35 | 62 × 8 | 1, 2, 3, 4, 5, 6, 7 |
| Page 36 | 44 × 8 | 1, 2, 3, 4, 5, 6, 7 |
| Page 37 | 50 × 8 | 1, 2, 3, 4, 5, 6, 7 |

Observed: 2026-10-28, in `wasde1026.xls`, read with xlrd, every sheet; sample
`tests/fixtures/files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls`, its sheet `Page 8`.

### Block titles in older workbooks

July 2010's workbook prints the block titles of pages 12 to 15 where the market years
start further right, in column 2 of `Page 12` and `Page 15`, column 1 of `Page 13` and
columns 3 and 4 of `Page 14`, where October 2026's prints them in column 0: the eleven
titles, `FEED GRAINS` to `SOYBEAN MEAL`, read the same characters in both. Its sheet
`WASDE Text` holds one row, `This is worksheet is a placeholder for the textual portion of
the WASDE Report`, and no narrative, and the first cell of `Page 8` holds no month.

Observed: 2026-11-27, in release 95659's workbook, wasde-07-09-2010.xls (Older and revised files,
above), read with xlrd; recording `tests/fixtures/release_find_by_id/95659.json`.

### Units of the U.S. pages

The sheets `Page 11` to `Page 17` and `Page 31` to `Page 34`, the pages whose XML states no
unit for a row (Units on elements, above), print each unit once, as text in a row that holds
no value, in the columns that hold values, over the rows it governs, up to the next such
row on the page:

- one unit in one cell over a block: `Million Acres` over `Area Planted`, `Metric Tons` over
  the feed grains' yield and `Bushels` over corn's on `Page 12`, one `Million Bushels` over
  all of `Page 13`;
- one unit in two cells of one row, the second starting with a space or the first ending
  with a space or a comma or being a size alone: `Million` and ` Hundredweight` on
  `Page 14`, `Thousand Short` and ` Tons` on `Page 15`, `1,000 Short Tons, ` and
  `Raw Value` on `Page 16`, `Million 480 ` and ` Pound Bales` on `Page 17`, `Million` and
  ` Pounds /4` on `Page 32`, `Dollars Per` and ` Pound` on `Page 34`, and over the class
  table of `Page 11` `Million` and `Bushels`;
- several units in one row, each over its own columns: on `Page 31` `Million` and
  ` Pounds` over broilers and turkeys, the row's one unit across columns, which beef, pork
  and the totals take too, since no unit stands over their columns, `Mil doz` over eggs and
  `Bil lbs` over milk, and in its price table `Dol./cwt`, `Cents/lb.` and `Cents/doz.`, each
  over its own columns;
- no unit for a row whose label prints its own: in parentheses, `($/bu)`, `($/cwt)`,
  `(c/lb)`, `($/s.t.)`, `(mil. acres)`, `(bushels/acre)`, `(pounds/acre)`, `(mil.)`, `(%)`
  and `(number)`; a price without them, `Avg. Farm Price` on `Page 17`; `Stocks to Use
  Ratio` on `Page 16`; `Per Capita` on `Page 32` and `Page 33`; and from October 2015 on
  `California` and `Other States`, indented below the medium- and short-grain price of
  `Page 14`.
  `Milled (rough equiv.)` on `Page 14` names its basis in parentheses, no unit, and stands
  under its block's `Million Hundredweight`. The prices of `Page 34` stand under the units
  printed over them, `Dollars Per Pound` and `Dollars Per Cwt`, below headings that no
  record holds (`Product Prices 1/`, `Milk Prices 2/`; November 2026, cell by cell, below).

The value cells of each of these sheets, read row by row, are the values of the XML's page
in its order, one each, in every workbook below: numbers equal to `value_number`, and the
marks, ranges and `NA` as text equal to `value`, once the years that head a row or a column
and the numbers of a row whose first text reads `Filler` are left out (`Page 15` of 2010 and
2012 prints 1 to 4 beside `Filler` in column 2), and the values that the XML holds empty, as
the projections of `CCC Inventory`, `Free Stocks` and `Outstanding Loans` in 2010 and 2012,
have no cell.

July 2010 prints wrong units for corn in both files: its `Page 12` prints `Metric Tons` and
`Million Metric Tons`, the feed grains' units, over corn's yield of 153.9 to 164.7 and its
million bushels, which later workbooks print as `Bushels` and `Million Bushels`, and the
XML's corn matrix carries the same two texts. They stay as printed. July 2010 also prints
Mexico's sugar on `Page 16` in `1,000 Metric Tons, Raw Value`, where August 2012 and later
print `1,000 Metric Tons, Actual Weight`.

| Month | Release | Workbook | Bytes | sha256 |
| --- | --- | --- | --- | --- |
| 2010-07 | 95659 | wasde-07-09-2010.xls | 304128 | baddad70943d2e72f3ad2c0178de13bccea903685b57ad0e6ed756581b538fd5 |
| 2012-08 | 95633 | wasde-08-10-2012.xls | 339968 | c14c80c96092c2bdb5a02d6a997ac1a0a2affd95420a463160e7f891f12efa84 |
| 2015-10 | 95595 | wasde-10-09-2015.xls | 272384 | f4a4999d2dc7ba68dba7332830ca93d1494f7ef8c7b5ca3f423452ae423c9531 |
| 2017-11 | 95570 | wasde-11-09-2017.xls | 318464 | f1b17ac34039c2e61576b0bf513e0e8a9462aa1e58720455756a2e8679be8190 |
| 2018-12 | 95556 | latest.xls | 274432 | b9b22027929bc60da285711a9223474069a709b9d229eec6b39338c1f6e56627 |
| 2021-02 | 95529 | latest.xls | 325632 | 586fcc9dfd24de980053220fd567dd869b37524ea6405ecf9b54972f2d79dd18 |
| 2022-09 | 95510 | wasde0922.xls | 355328 | d6cfa9f36f842fb3843a3e3958429550f8075ae16b962c64b5171be9391454e4 |
| 2026-11 | 796142 | wasde1126.xls | 357376 | 109ecac843e4cb1bdc9da5f53560cfa1739b80c51f09e016be2e487f1412557e |

Observed: 2026-12-03, in the workbooks above, read from disk with xlrd beside the XML files
of the same releases (Older and revised files, above), which sent no request, and in
`wasde1026.xls`; samples
`tests/fixtures/files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls`, its
sheets `Page 12` to `Page 15`, and
`tests/fixtures/files/wasde_xls/page_11_page_16_page_17_page_31_page_32_page_33_page_34.xls`,
beside `tests/fixtures/files/wasde_xml/sr11_sr24.xml`,
`tests/fixtures/files/wasde_xml/sr09_sr16.xml`, `tests/fixtures/files/wasde_xml/sr12_sr37.xml`,
`tests/fixtures/files/wasde_xml/sr13_sr34.xml`, `tests/fixtures/files/wasde_xml/sr14.xml`,
`tests/fixtures/files/wasde_xml/sr15.xml`, `tests/fixtures/files/wasde_xml/sr17.xml` and
`tests/fixtures/files/wasde_xml/sr31_sr32.xml`.

## TXT

### Pages as printed

1824 lines, CRLF, ASCII only, no form feeds, no line longer than 80 characters; six tab
characters stand in the column headings of the reliability pages. It holds
the table pages 8 to 37 in order and no narrative. Each page starts with a header line,
the page title centred and the report month at the right
(`                                WASDE - 676 - 8                     October 2026`),
then the table title and subtitle centred, the column headings between two rules of 80
`=`, and the rows: labels at the left, values right-aligned in fixed columns as printed
(`824.20`); a market year or commodity that heads several rows stands on a line of its
own (`    2026/27 (Proj.)`, then `Sep` and `Oct` rows).

Observed: 2026-10-28, in `wasde1026.txt`; no sample holds it, as the package reads no
TXT.

## PDF

### Pages

40 pages, made with Acrobat PDFMaker 26 for Word (`Creator`), produced by Adobe PDF
Library 26.2.171. Page 1 carries the ISSN 1554-9089 and the narrative runs to page 5;
page 6 lists the Interagency Commodity Estimates Committees, page 7 is the table of
contents, pages 8 to 37 are the tables the XML, XLS and TXT carry (35 to 37 the
reliability tables), page 38 lists related USDA reports, page 39 has no text a text
extractor reads, and page 40 is the back cover with links. Every page but 39 has a text
layer.

Observed: 2026-10-28, in `wasde1026.pdf`; no sample holds it, the PDF sample being the
July 2010 release's.

## The XML beside the XLS

### November 2026, cell by cell

The two files of the November 2026 release, ESMIS release 796142, released 2026-11-10 and
downloaded without a key on 2026-11-20:

| File | URL | Bytes | sha256 |
| --- | --- | --- | --- |
| wasde1126.xml | https://esmis.nal.usda.gov/sites/default/release-files/796142/wasde1126.xml | 2052149 | c285bbba0e9228dfa91f255cdbdacc7612718162d264fe09fe53050ce016780a |
| wasde1126.xls | https://esmis.nal.usda.gov/sites/default/release-files/796142/wasde1126.xls | 357376 | 109ecac843e4cb1bdc9da5f53560cfa1739b80c51f09e016be2e487f1412557e |

`scripts/compare_month.py` laid them side by side, page by page: each value that the reader
reads from the XML beside the value cell of the sheet in the same place, the texts of its
record beside the cells that head the value, and its footnotes beside the notes that the marks
of those cells call. All 6543 values are equal, and so are the labels and the notes, as the
reader reads them since this comparison:

| Page | Values | Equal | Different | Labels | Equal | Different | Notes | Equal | Different |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 8 | 160 | 160 | 0 | 1440 | 1440 | 0 | 304 | 304 | 0 |
| 9 | 140 | 140 | 0 | 1200 | 1200 | 0 | 320 | 320 | 0 |
| 10 | 180 | 180 | 0 | 1620 | 1620 | 0 | 276 | 276 | 0 |
| 11 | 198 | 198 | 0 | 1326 | 1326 | 0 | 274 | 274 | 0 |
| 12 | 112 | 112 | 0 | 784 | 784 | 0 | 236 | 236 | 0 |
| 13 | 168 | 168 | 0 | 1176 | 1176 | 0 | 348 | 348 | 0 |
| 14 | 148 | 148 | 0 | 1036 | 1036 | 0 | 512 | 512 | 0 |
| 15 | 136 | 136 | 0 | 952 | 952 | 0 | 296 | 296 | 0 |
| 16 | 112 | 112 | 0 | 672 | 672 | 0 | 132 | 132 | 0 |
| 17 | 52 | 52 | 0 | 312 | 312 | 0 | 112 | 112 | 0 |
| 18 | 322 | 322 | 0 | 2254 | 2254 | 0 | 466 | 466 | 0 |
| 19 | 322 | 322 | 0 | 2576 | 2576 | 0 | 466 | 466 | 0 |
| 20 | 280 | 280 | 0 | 1960 | 1960 | 0 | 404 | 404 | 0 |
| 21 | 280 | 280 | 0 | 2240 | 2240 | 0 | 404 | 404 | 0 |
| 22 | 266 | 266 | 0 | 1862 | 1862 | 0 | 374 | 374 | 0 |
| 23 | 266 | 266 | 0 | 2128 | 2128 | 0 | 374 | 374 | 0 |
| 24 | 276 | 276 | 0 | 1932 | 1932 | 0 | 394 | 394 | 0 |
| 25 | 276 | 276 | 0 | 2208 | 2208 | 0 | 394 | 394 | 0 |
| 26 | 294 | 294 | 0 | 2058 | 2058 | 0 | 434 | 434 | 0 |
| 27 | 294 | 294 | 0 | 2352 | 2352 | 0 | 430 | 430 | 0 |
| 28 | 364 | 364 | 0 | 2730 | 2730 | 0 | 476 | 476 | 0 |
| 29 | 312 | 312 | 0 | 2340 | 2340 | 0 | 408 | 408 | 0 |
| 30 | 288 | 288 | 0 | 2160 | 2160 | 0 | 384 | 384 | 0 |
| 31 | 195 | 195 | 0 | 1170 | 1170 | 0 | 281 | 281 | 0 |
| 32 | 280 | 280 | 0 | 1960 | 1960 | 0 | 185 | 185 | 0 |
| 33 | 150 | 150 | 0 | 900 | 900 | 0 | 150 | 150 | 0 |
| 34 | 42 | 42 | 0 | 252 | 252 | 0 | 48 | 48 | 0 |
| 35 | 252 | 252 | 0 | 1764 | 1764 | 0 | 588 | 588 | 0 |
| 36 | 168 | 168 | 0 | 1248 | 1248 | 0 | 168 | 168 | 0 |
| 37 | 210 | 210 | 0 | 1290 | 1290 | 0 | 210 | 210 | 0 |
| All | 6543 | 6543 | 0 | 47902 | 47902 | 0 | 9848 | 9848 | 0 |

Rows and columns are counted from 0. No value and no label differs. Two kinds of notes differed
with the reader of 0.3.0, 64 in all, and both files print them alike: each was a fault of the
reader, mended with this comparison (https://github.com/xippios/sdk-usda-wasde/issues/60).

- `Page 14`, row 16, columns 1 to 4, `Beginning Stocks 2/`: the record's note ended with `by type
  (in mil. cwt):`, and the sheet's goes on, `22/23- 2.3; 23/24-1.6;24/25—2.8`. The reader took
  the year `22/23` for a mark.
- `Page 31`, columns 2 to 15, rows 16, 21, 22 and 23, nine values each, and rows 41, 46, 47 and
  48, six each, the projected quarters `I*` to `IV*`: the record had no note for the asterisk,
  and the sheet prints `* Projection.` below the one table and `*Projection.` below the other.
  The reader read no mark in the quarter.

Page 14's notes are 148 more since the reader carries the page's subtitle, `(Rough Equivalent
of Rough and Milled Rice)`, row 6, column 0, on each of its records, which the reader of 0.3.0
left out, and the comparison lays it beside the sheet's subtitle above the table
(Subtitles that are no unit, above; https://github.com/xippios/sdk-usda-wasde/issues/76).

The workbook's 6542 cells with a number are the 6519 values that are numbers, the years that
head a column or a row on `Page 31` (6), `Page 32` (7), `Page 33` (4) and `Page 34` (2), and
the four fillers `1` to `4` of `Page 15`. The other 24 values are the marks `3/` of pages 26
and 27, text in both files. A number cell holds no more digits than the XML prints, and fewer
where the XML's end in a zero, 1489 values: page 8's `1068.90` is `1068.9` in a cell whose format
is `General`, as that of every number cell is. Of the two files the XML alone says how a value
is printed.

The XML holds no text that the sheets do not print, but the names of its pages (`sr08`) and
fillers. The sheets print these texts that the XML does not hold, and the record is without
them:

| Sheet | Row, column | Text | What it is |
| --- | --- | --- | --- |
| Page 11 | 31, 0 | `Year beginning June 1` | the heading of the years of wheat by class |
| Page 12 to 15 | | the eleven block titles | the tables' commodities (Block titles of pages 12 to 15, above), which the record reads from the XLS |
| Page 14, 15, 16, 17, 33 | 28, 0; 28, 44 and 58, 0; 35, 0; 27, 0; 20 and 45, 0 | `Total` | a row without values at a table's end |
| Page 16 | 41, 0 | `Sugar` | the heading of the rows of Mexico's table |
| Page 17 | 11, 0 | `Area` | the heading of the rows `  Planted` and `  Harvested`, whose labels are no more than that in the XML |
| Page 31, 32, 33, 34 | 8 and 33, 0; 8, 0; 8 and 24, 0; 8, 0 | `Year and Quarter`, `Item`, `Commodity` | the heading of the row labels |
| Page 33 | 10 and 26, 0 | `Eggs`, `Milk` | the commodity, which the table's title names |
| Page 34 | 10, 0 | `Product Prices 1/` | the heading of the four product prices, whose note `1/` no record calls |
| Page 35 to 37 | 7 to 9, 6 to 8 and 6 to 8 | `Root mean square error`, `90 percent` over `confidence interval`, `Average`, … | the headings of the seven statistics, which the XML gives as names of attributes |
| Page 35 | 10, 3 | `Million Metric Tons` | the unit of the average, the smallest and the largest difference: the XML's page 35 states none, so `unit` is `None` on its records |
| Page 35 | 61, 0 and 6 | `1/ Footnotes at end of table.`, `CONTINUED` | the notes `1/` and `2/` of page 35 stand on page 36, in the XML too |
| Page 37 | 40, 0 and 3; 45, 3; 47, 3 | `ANIMAL PROD. `, `Million Pounds`; `Million Dozen`; `Billion Pounds` | the heading and the units of beef to turkeys, of eggs and of milk: the XML's tables 2 to 4 state none, so `unit` is `None` there |

The units of pages 11 to 17 and 31 to 34 stand in both files; the sheet alone prints each once,
in its place (Page sheets, above). Page 32's note `4/` belongs to its unit, ` Pounds /4`, which
the XML's value paths do not carry (Units of the U.S. pages, above), and page 34's `2/` to the
heading `Milk Prices 2/`, which the XML holds as layout text (Layout text and the commodity
headings, above).

Observed: 2026-12-03, in the two files above, read from disk with `scripts/compare_month.py`,
which sent no request, the formats with xlrd. The files are not committed; the samples
`tests/fixtures/files/wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls`,
`tests/fixtures/files/wasde_xml/sr08_sr35_sr36.xml`, `tests/fixtures/files/wasde_xml/sr12_sr37.xml`,
`tests/fixtures/files/wasde_xml/sr13_sr34.xml`, `tests/fixtures/files/wasde_xml/sr14.xml` and
`tests/fixtures/files/wasde_xml/sr15.xml` hold pages 8 and 12 to 15 of October 2026 in both
forms, and the script's test compares them.

## The releases ESMIS lists

### Release times

703 releases, the first on 1973-09-17 and the last on 2026-10-09. Every
`release_datetime` reads `T12:00:00Z`, while WAOB states the release time as noon
Eastern (on 2026-10-28, `pages/wasde-faqs.md`: "released at 12:00 noon Eastern time";
`pages/wasde-report.md`: "12:00pm ET").

Observed: 2026-10-28, in the 703 releases of `list_releases("wasde")`, every page of
the list; recording `tests/fixtures/release_find_by_identifier/wasde_page0.json`, its
first page of 25, and the snapshot's `pages/wasde-faqs.md` and `pages/wasde-report.md`.

### Files by year

Releases per year, and the releases that carry at least one file of each kind:

| Year | Releases | PDF | TXT | XLS | XLSX | XML | ZIP | DOC | ASC |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1973 | 6 | 6 |  |  |  |  |  |  |  |
| 1974 | 16 | 16 |  |  |  |  |  |  |  |
| 1975 | 13 | 13 |  |  |  |  |  |  |  |
| 1976 | 14 | 14 |  |  |  |  |  |  |  |
| 1977 | 16 | 16 |  |  |  |  |  |  |  |
| 1978 | 14 | 14 |  |  |  |  |  |  |  |
| 1979 | 15 | 15 |  |  |  |  |  |  |  |
| 1980 | 16 | 16 |  |  |  |  |  |  |  |
| 1981 | 16 | 16 |  |  |  |  |  |  |  |
| 1982 | 16 | 16 |  |  |  |  |  |  |  |
| 1983 | 17 | 17 |  |  |  |  |  |  |  |
| 1984 | 17 | 17 |  |  |  |  |  |  |  |
| 1985 | 12 | 12 |  |  |  |  |  |  |  |
| 1986 | 12 | 12 |  |  |  |  |  |  |  |
| 1987 | 13 | 13 |  |  |  |  |  |  |  |
| 1988 | 12 | 12 |  |  |  |  |  |  |  |
| 1989 | 12 | 12 |  |  |  |  |  |  |  |
| 1990 | 12 | 12 |  |  |  |  |  |  |  |
| 1991 | 12 | 12 |  |  |  |  |  |  |  |
| 1992 | 12 | 12 |  |  |  |  |  |  |  |
| 1993 | 12 | 12 |  |  |  |  |  |  |  |
| 1994 | 12 | 12 |  |  |  |  |  |  |  |
| 1995 | 23 |  | 23 |  |  |  | 1 |  |  |
| 1996 | 15 |  | 15 |  |  |  |  |  |  |
| 1997 | 12 |  | 12 |  |  |  |  |  |  |
| 1998 | 12 | 11 | 12 |  |  |  |  |  |  |
| 1999 | 12 | 12 | 12 |  |  |  |  |  |  |
| 2000 | 12 | 12 | 12 |  |  |  |  |  |  |
| 2001 | 14 | 13 | 13 | 2 |  |  |  |  |  |
| 2002 | 12 | 12 | 12 | 2 |  |  |  |  |  |
| 2003 | 12 | 12 | 12 | 1 |  |  |  |  |  |
| 2004 | 12 | 12 | 12 | 1 |  |  |  |  |  |
| 2005 | 12 | 12 | 12 |  |  |  |  |  |  |
| 2006 | 12 | 12 | 12 |  |  |  |  | 2 |  |
| 2007 | 12 | 12 | 12 |  |  |  |  |  |  |
| 2008 | 17 | 15 | 15 | 1 |  |  |  | 1 |  |
| 2009 | 13 | 12 | 13 |  |  |  |  |  |  |
| 2010 | 13 | 12 | 10 | 6 | 1 | 6 |  |  |  |
| 2011 | 12 | 12 |  | 12 |  | 12 |  |  |  |
| 2012 | 12 | 12 |  | 12 |  | 12 |  |  |  |
| 2013 | 11 | 11 |  | 11 |  | 11 |  |  |  |
| 2014 | 13 | 12 |  | 12 |  | 12 |  |  | 1 |
| 2015 | 12 | 12 |  | 12 |  | 12 |  |  |  |
| 2016 | 12 | 12 | 3 | 12 |  | 12 |  |  |  |
| 2017 | 12 | 12 | 12 | 12 |  | 12 |  |  |  |
| 2018 | 13 | 13 | 13 | 13 |  | 13 |  |  |  |
| 2019 | 13 | 13 | 13 | 13 |  | 13 |  |  |  |
| 2020 | 12 | 12 | 12 | 12 |  | 12 |  |  |  |
| 2021 | 12 | 12 | 12 | 12 |  | 12 |  |  |  |
| 2022 | 12 | 12 | 12 | 12 |  | 12 |  |  |  |
| 2023 | 12 | 12 | 12 | 12 |  | 12 |  |  |  |
| 2024 | 12 | 12 | 12 | 12 |  | 12 |  |  |  |
| 2025 | 11 | 11 | 11 | 11 |  | 11 |  |  |  |
| 2026 | 10 | 10 | 10 | 10 |  | 10 |  |  |  |

The first XML is that of 2010-07-09, and every release since 2011 carries an XML and an
XLS but one, 2014-01-23, which carries an ASC file only. The XLS files of 2001 to 2008
are revision files (File names, below), not the report's tables. TXT is missing from 2011
to 2015 and from the first nine releases of 2016 (it is back from 2016-10-12). The one
XLSX is that of 2010-08-12, the one ZIP (`95501.zip`, with a `readme.txt`) that of
1995-01-31, the three DOC files belong to 2006-05-12 and 2006-07-12 (revision notes) and
2008-07-02, and the one ASC is `wasde-01-23-2014.asc`. Every release that carries an XLS
carries a PDF too, in the 704 releases of 2026-11-27.

Observed: 2026-10-28, in the 703 releases of `list_releases("wasde")`, every page of
the list, and 2026-11-27, in the 704 releases of the 29 pages that the note "The order of
the pages", below, names, for the PDF beside each XLS; recording
`tests/fixtures/release_find_by_identifier/wasde_page0.json`, the releases of 2024-09-12 to
2026-10-09.

### The order of the pages

ESMIS's list of WASDE's releases, read whole on 2026-11-27, holds 704 releases on 29 pages,
25 a page and 4 on the last. Pages 0 to 2 and 5 to 28 are in date order, newest first;
pages 3 and 4 are not: 21 older releases stand there out of place, 3 on page 3 (of
1995-01-31, 2004-11-12 and 2004-09-10) and 18 on page 4 (of 2002-03-08 to 2006-05-12),
missing where their dates would put them, on pages 10 to 16. Each page's newest release
is dated before the newest of the page before it, on all 29 pages. So a walk that ends at
the first page whose oldest release is dated before `since`, as xippios-usda-esmis 0.3.0's
`list_releases` walks, ends at page 3 for any `since` after 1995-01-31 and misses the
months from 1995-02 to 2018-11, while a walk that ends at the first page whose newest
release is dated before `since` misses none. The mended walk is
https://github.com/xippios/sdk-usda-esmis/pull/71.

Observed: 2026-11-27, the 29 pages of `esmis_api_release_findByIdentifier` for `wasde`,
29 keyless requests, as the comment of that date on
https://github.com/xippios/sdk-usda-esmis/issues/67 gives them; recording
`tests/fixtures/release_find_by_identifier/wasde_page0.json`, page 0 of 2026-10-28, in
date order.

### Months without a release

Counting every calendar month from the first release (September 1973) to the last
(October 2026), eight months have no release in the catalog: 1974-02, 1975-02, 1975-05,
1976-02, 1977-02, 2013-10, 2019-01 and 2025-10. Page 36's footnote names two of them,
October 2013 and October 2025, as months without a WASDE, due to a partial government
shutdown.

Observed: 2026-10-28, in the 703 releases of `list_releases("wasde")`, every page of
the list, and page 36 of `wasde1026.xml`; sample
`tests/fixtures/files/wasde_xml/sr08_sr35_sr36.xml`, page 36's footnote.

### File names

| Form | Releases |
| --- | --- |
| `wasde-<mm>-<dd>-<yyyy>.<ext>` | 1973-09-17 to 2018-09-12 |
| `WASDE-582-October-11-2018.<ext>` | 2018-10-11 |
| `latest.<ext>` | 2018-11-08 to 2021-07-12 except 2019-05-10, and the PDF and TXT of 2024-11-08 |
| `wasde<mm><yy>.<ext>` | 2019-05-10, then 2021-08-12 to 2026-10-09 except the revised months below; on 2024-11-08 the XML and the XLS only |
| `wasde<mm><yy>v2.<ext>` | the revised months 2024-12-10, 2025-04-10, 2025-05-12, 2026-05-12, 2026-06-11 |

WAOB's notice of 2018 (`New_WASDE_Filename_Format.pdf`) announces the `WASDEmmyy` names
on its own website from the August 10, 2018 report on, beside the `latest.*` names,
which were to continue through the April 2019 release only. ESMIS's catalog uses the
`wasde<mm><yy>` names once, on 2019-05-10, and from 2021-08-12 on, and the `latest.*`
names until 2021-07-12, and once more for the PDF and the TXT of 2024-11-08. Other names
occur once or a few times: revision files of 2001 to 2008
(`wasde-05-10-2001_wheat-revision.pdf`, `wasde-05-10-2002_EUgrains_revision.xls`,
`wasde-05-09-2008_Historical_Dairy_revisions.xls`, …), announcements and special reports
of 2001 and 2008, cotton TXT files of January to April 1996
(`wasde-01-16-1996_cotton.txt`), the original and the revision of July 2013
(`ORIGwasde-07-11-2013.pdf`, `R1wasde-07-11-2013.pdf`) and the original of August 2013
(`ORIGwasde-08-12-2013.xml`), and `Pages_from_wasde-06-22-1984-2.pdf`.

Six releases list a revision or a special report's PDF before the report's own PDF, named
`wasde-<mm>-<dd>-<yyyy>.pdf`: 95776 (2001-05-10) `wasde-05-10-2001_wheat-revision.pdf`, 95763
(2002-05-10) `wasde-05-10-2002_broilers_revision.pdf`, 95757 (2002-11-12)
`wasde-11-12-2002_China_wheat_revision.pdf`, 95733 (2004-11-12)
`wasde-11-12-2004_China_cotton_ending_stocks.pdf`, 95714 (2006-06-09)
`wasde-06-09-2006_revision.pdf` and 95713 (2006-07-12)
`wasde-07-12-2006_China_rice_revision.pdf`. Releases 95777 (2001-05-09) and 95717
(2006-03-13) list such files alone, and no release lists a workbook of the report beside a
revision workbook.

Observed: 2026-10-28, in the 703 releases of `list_releases("wasde")`, every page of
the list, and 2026-11-27, in the 704 releases of the 29 pages that the note "The order of
the pages", above, names, for the order of the revision files; the snapshot's
`New_WASDE_Filename_Format.pdf`; recording
`tests/fixtures/release_find_by_identifier/wasde_page0.json`, the `wasde<mm><yy>` and
`v2` names and the `latest.*` files of 2024-11-08.

### Revisions and several releases in a month

A revised month is one release whose files carry the `v2` suffix only: release 795937
(2026-06-11) lists `wasde0626v2.pdf`, `wasde0626v2.txt`, `wasde0626v2.xls` and
`wasde0626v2.xml`, and the catalog lists no file of the original. Most months have one
release; months with more are frequent until 1996, and later 2001-05, 2001-09, 2008-05,
2008-07, 2008-10, 2008-12, 2009-09, 2010-12, 2014-01, 2018-12 (2018-12-11 and
2018-12-14) and 2019-11 (three releases on 2019-11-08, each with `latest.*` files).

Observed: 2026-10-28, in the 703 releases of `list_releases("wasde")`, every page of
the list; recording `tests/fixtures/release_find_by_identifier/wasde_page0.json`,
release 795937 among them.

### The files of a month with several

- **November 2019**: the releases 95544, 95545 and 95546 have one time, 2019-11-08, and one set
  of names, `latest.pdf`, `latest.txt`, `latest.xls` and `latest.xml`, and their XML is one file,
  byte for byte.
- **July 2013**, release 95622: one XML and three workbooks, `ORIGwasde-07-11-2013.xls`,
  `R1wasde-07-11-2013.xls` and `wasde-07-11-2013.xls`. Pages 8 to 37 are equal in the three, cell
  for cell. The narrative differs in one word each time: `R1` has "At the $7.10-per-bushel
  midpoint" for the original's "$7.20", and the file without a prefix also "Australia production
  is raised 1.0 million tons" for "acres". So the file without a prefix is the last.
- **August 2013**, release 95621: `ORIGwasde-08-12-2013.xml` and `wasde-08-12-2013.xml` are one
  file, byte for byte, so the original and the revision have the same figures there. The
  release's other files were not compared.

Observed: 2026-12-03, in the files listed in Older and revised files, above; recordings
`tests/fixtures/release_find_by_id/95544.json`, `tests/fixtures/release_find_by_id/95545.json`,
`tests/fixtures/release_find_by_id/95546.json` and
`tests/fixtures/download_release_file/wasde-08-12-2013_xml.json`.
