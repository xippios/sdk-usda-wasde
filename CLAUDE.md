# sdk-usda-wasde — instructions for Claude Code

`xippios-usda-wasde` wraps USDA WAOB World Agricultural Supply and Demand Estimates as a typed Python client, an MCP server
and FastAPI routes, built on `xippios-core`. This file holds what an agent needs to work on
the package: what it wraps, its layout, its commands and what only it knows. The documents it
follows, sdk-core's conventions among them, are listed under
[`## Documents` in the README](README.md#documents); read them before you change a file. The
rules that no change breaks stand in `.claude/rules/never.md`, which Claude Code loads with
this file.

## What this package wraps

| | |
| --- | --- |
| Upstream | USDA WAOB World Agricultural Supply and Demand Estimates, https://www.usda.gov/oce/commodity/wasde |
| API base URL | `https://esmis.nal.usda.gov`, ESMIS, which catalogs WASDE's releases and serves their files; this package's tasks and its scripts reach it only through `xippios-usda-esmis`'s tasks, whose limiter alone paces it, and this package's own client sends nothing, so `_client.py` holds none (conventions §2 and §6; sdk-core ADR-0021, decision 1; sdk-core ADR-0033, decision 1); a new recording of an ESMIS exchange waits for a public route through xippios-usda-esmis, since no task of esmis returns the exchange, and the fixtures recorded before stay as recorded; the snapshot's two pages of that host, the publication page and its newest release's, are fetched by core's refresh frame through the client it builds (`scripts/refresh_upstream.py`; conventions §3) |
| Documentation | https://esmis.nal.usda.gov/publication/world-agricultural-supply-and-demand-estimates and WAOB's pages under https://www.usda.gov/oce/commodity/wasde, snapshotted in `docs/upstream/` by `scripts/refresh_upstream.py` (`/refresh-upstream`); a page www.usda.gov refuses to automated requests is declared twice, at www.usda.gov by its status and at USDA's CDN origin, usda.azureedge.us, which keeps its file; no page names an OpenAPI or Swagger document; the file layouts, as observed, in `docs/upstream/OBSERVED.md`, each note with the release file or sample it was read from |
| Credentials | none; the API is open |
| Rate limit | 30 requests per minute, burst 1, esmis's self-imposed pace (upstream documents no limit; sdk-core ADR-0033), kept by `xippios-usda-esmis`'s client, through which every request of this package's tasks and scripts goes and which keeps its answers in core's response cache for 300 seconds; no hourly or daily quota documented |
| Write tools | no, this package is read-only |
| Files | a release carries XML, XLS, TXT and PDF since 2016-10 (`docs/upstream/OBSERVED.md`); parsed in `parse/`, one module per file kind: the XML with the standard library's `xml.etree.ElementTree` (`parse/wasde_xml.py`); the XLS with xlrd, a dependency (`parse/wasde_xls.py`): its narrative, sheet `WASDE Text` (`parse_wasde_xls`), the block titles of pages 12 to 15 in its page sheets (`read_block_titles`) and the units of the U.S. pages (`read_units`); the PDF's narrative pages with pypdf, a dependency, text only (`parse/wasde_pdf.py`; sdk-core ADR-0020 decision 4); the TXT is not read; the parser tests read the samples under `tests/fixtures/files/`, their provenance in its `README.md` (sdk-core ADR-0020) |
| Depends on | `xippios-usda-esmis~=0.4.0`: the task layer and its models only, never `api/` or `_client`; this package's servers serve its own tasks, and an agent that wants a dependency's tools runs that package's server (sdk-core ADR-0021); used to list WASDE's releases in ESMIS's catalog and to download their files |

The snapshot listed in `docs/upstream/FETCHED.md` is the reference for names, parameters and
semantics; a wrapper is never written from memory of the API.

## Layout

What this package adds to the family's tree, and its import path, stand in `docs/layout.md`,
imported here:

@docs/layout.md

## Commands

```bash
uv sync --all-extras
uv run pytest                      # offline, replays the fixtures
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pre-commit run --all-files
python3 -I scripts/adr_index.py --check   # the index matches the records in docs/adr/
uv run pytest -m live --tb=short --assert=plain   # needs XIPPIOS_LIVE_TESTS=1

uv run xippios-usda-wasde-mcp   # stdio; add --http for streamable HTTP
```

`.github/workflows/live.yml` runs the live tests nightly at 02:26 UTC, a time derived from
the slug, and on demand; a pull request never runs them.
Its `uv run pytest -m live --tb=short --assert=plain` step reads no secret: the API needs no
key.
Every live run takes `--tb=short --assert=plain`, since the log of `live.yml` is public:
the first keeps a failing test's frame arguments out of it, a raw upstream payload among
them, and the second the values a failed `assert` compares. A live test asserts on shapes
and counts, never on a raw payload.

## Template updates

This repository is generated from sdk-template, at the tag `.copier-answers.yml` records. A
template release reaches it in a pull request of its own, with
`uvx --from 'copier>=9.19' copier update --defaults --vcs-ref=<tag>` (conventions §15). The
update never overwrites a file this package fills, those that `_skip_if_exists` lists in
sdk-template's [`copier.yml`](https://github.com/xippios/sdk-template/blob/main/copier.yml),
and sdk-template's
[CHANGELOG](https://github.com/xippios/sdk-template/blob/main/CHANGELOG.md) says, per
release, what to port into those by hand in the same pull request.

The update writes every other file it renders again, since they are the template's,
`.claude/rules/never.md` among them. This package keeps no text of its own in them, the
docstring of `mcp.py` included: its own words go into a file it fills. A line it has to
add to one, such as a dependency in `pyproject.toml`, the update carries into the new
render, silently where the release leaves the lines around it alone and as a conflict
where it changes them.

## USDA WAOB World Agricultural Supply and Demand Estimates specifics

- **Releases.** WASDE is the ESMIS publication `"wasde"`: 704 releases on 2026-11-27, from
  1973-09-17, the newest first, 25 a page, 29 pages. `list_releases` re-shapes esmis's
  releases into `Release` (`UpstreamModel.project`: `id` and `release_datetime` copied,
  `files` as esmis's `release_files()` reads them) and keeps esmis's `meta.endpoint`
  (`esmis_api_release_findByIdentifier`) and `meta.total`. The month and the revision that
  0.2.0 parsed onto a release left in 0.3.0, since a value that upstream's record does not
  state stands in the envelope (sdk-core ADR-0060, decision 8). xippios-usda-esmis's walk
  reads at most 24 pages, back to about 1982, so `list_releases` without `since` is refused
  after its first page, in this package's words, which name no `page`.
- **A month's release** (`_candidates`, `_releases`, `_carrying`, `_files`, `_named`). A task
  that reads a month walks esmis's list from the newest page to the first whose newest release
  is dated before the month, and reads the month's latest release by its printed date that
  carries the file kind: in 2010-12 and 2014-01 a later release carries a TXT or an ASC only
  and the month answers the earlier one's XML. A month is the printed date's. Of the release's
  files of that kind it reads the first that ESMIS lists whose name marks no original,
  revision or special report, else the first (`PASSED_OVER`: a name that starts with `ORIG` or
  `R1`, or runs on after `wasde-MM-DD-YYYY` before its extension;
  https://github.com/xippios/sdk-usda-wasde/issues/20). So release 95621 (2013-08), which
  lists `ORIGwasde-08-12-2013.xml` before `wasde-08-12-2013.xml`, the same bytes, answers from
  the second, and 2013-07 (95622) from its workbook without a prefix, listed after its `ORIG`
  and `R1` workbooks. Since 2024-12 a reposted month is one release whose files carry `v2`
  (`wasde0626v2.xml`) and the original is not catalogued, so such a month answers its
  revision. The six tasks of a month take `release_id` and `name`, keyword-only, the words of
  xippios-usda-esmis's `download_release_file`
  (https://github.com/xippios/sdk-usda-wasde/issues/16): `release_id` reads the release by
  `esmis.get_release` and walks no list, and an id that is no WASDE release or one of another
  month is refused with `InvalidRequestError` naming both dates; `name` reads the file of that
  name, and a name that the release lacks, or of a format the task does not read, is refused
  naming the release's files. Both refusals come before any file is requested. `meta.notes`
  names the month's other releases that carry a file of the kind read, where the walk found
  several, as on 2019-11-08, and the release's other files of that kind (`_others`,
  `_other_files`). `get_data` and the four lists refuse a month before July 2010 before
  anything is sent, since the first XML is that of 2010-07-09, release 95659 (`FIRST_XML`;
  https://github.com/xippios/sdk-usda-wasde/issues/31). A past month without a WASDE
  (2013-10, 2019-01 and 2025-10 since July 2010) answers the empty list with a note in
  `meta.notes` and no `vintage`, and a month after the latest release raises
  `NotFoundError` naming it, the first row of ESMIS's first page, which esmis's cache
  answers (https://github.com/xippios/sdk-usda-esr/issues/88).
- **The XML** (`parse/wasde_xml.py`, its docstring the rules). One generic walker sorts
  every attribute into a dimension, a value, a unit, layout text or a page attribute; any
  other raises `ValidationError` naming the page, element and attribute. The record,
  `WasdeRecord`, is one value complete in itself (sdk-core ADR-0060, decision 7): a field
  holds the text as printed under upstream's name, the matrix index removed
  (`m1_commodity1` is `commodity`), a dimension the pages spell several ways folded into
  one field (`attr_desc` into `attribute`, `wb_forecast_month_desc` into `forecast_month`,
  every value into `value`; https://github.com/xippios/sdk-usda-wasde/pull/3), and beside
  each label its `_label`, line breaks and runs of spaces collapsed and marks left out,
  which `get_data`'s filters compare. `value` stays as printed (`"10.45 *"`, `"3/"`), with
  `value_number` beside it, `None` where the text holds no number
  (https://github.com/xippios/sdk-usda-wasde/issues/22). A table's footer is read into the
  record's `footnotes`: the table's note, then a `WasdeFootnote` for each mark that the
  record's texts carry, its unit's among them, then the table's subtitle where the value does
  not take it as its unit, a note without a mark `on` `"table"`, with the notes of its own
  marks. So page 14's records say their basis, `(Rough Equivalent of Rough and Milled Rice)`,
  and the reliability records of July 2010 to April 2011 the years that they cover
  (https://github.com/xippios/sdk-usda-wasde/issues/76,
  https://github.com/xippios/sdk-usda-wasde/issues/85). No record names a page's element or a
  matrix of the file (`sr12`, `matrix2`): `table` is the table's title, `page_title` the
  page's as printed and `page_title_number` beside it the report's number that it prints
  first, and `market_year_label` the year with its status, `Est.` or `Proj.`, left out, which
  `market_year` keeps (conventions §3). A page's titles, subtitles and footers go to its
  report items in document order, one to all, N to N (pages 9, 11, 16, 31, 33, 37 checked).
  October 2026 prints 6543 values: 6513 numbers, six with the asterisks that page 17
  explains, and 24 footnote marks on pages 26 and 27 in place of a value. The parser knows
  four forms, named after the month of the sample that holds each, July 2010, April 2011,
  October 2014 and October 2026, which differ in how a file names its elements and on pages
  35 to 37 alone; the form changed between July and August 2010, April and July 2011 and
  July and August 2015 (`docs/upstream/OBSERVED.md`, "Older and revised files", which lists
  the 29 files of 26 months read whole, at least one of each year from 2010 to 2026;
  https://github.com/xippios/sdk-usda-wasde/issues/19). Asked for `pages`, as the tasks ask a
  month's file for `PAGES`, 8 to 37, the parser reads the file whole or refuses it, never a
  part of its pages; without `pages` it reads what the file holds, a sample among them, as
  0.3.0 read it (https://github.com/xippios/sdk-core/issues/657). A file with an attribute or
  a structure that it does not know raises `ValidationError` after its download, naming the
  file, and the live suite reads the current release and two past months nightly. The files
  differ in their line layout, which the reader does not read: four break their lines and
  indent, October 2026's among them, and the others stand on one line, November 2026's among
  them (`docs/upstream/OBSERVED.md`, "Line layout").
- **The XML beside the XLS** (`scripts/compare_month.py`). The script lays a month's XML, read
  by the reader, beside its XLS, both downloaded before, page by page: each value beside the
  sheet's value cell in the same place, the record's texts beside the cells that head it and
  its footnotes beside the notes that their marks call. It sends nothing and writes nothing,
  reads the XML of every month since August 2015, and ends with 0 where every page agrees, 1
  where one differs and 2 where it refuses the XML. In November 2026 all 6543 values agree,
  and so do the labels and the notes as the reader reads them since that comparison
  (`docs/upstream/OBSERVED.md`, "November 2026, cell by cell";
  https://github.com/xippios/sdk-usda-wasde/issues/60).
- **A commodity or a region that the path does not state** (sdk-core ADR-0060, decision 7,
  its one exception). The region that starts the table's title, `U.S.`, `Mexico` or `World`,
  is the record's region, `region_source` `"title"`, and the commodity that the title names
  its commodity, `commodity_source` `"title"`. On pages 12 to 15, whose titles name
  several commodities, the Nth table's commodity is the Nth block title that the same
  release's XLS prints on sheet `Page N` (`read_block_titles`, in columns 0 to 4, since the
  oldest workbooks print it in columns 1 to 4), `"xls"`, where the sheet prints as many as
  the page has tables; else the Nth of `LAYOUT`, the fixed table of the report's layout
  keyed by the page's title, `"layout"`, where the page has as many tables as it names,
  two, three, three and three; a page with another count raises `ValidationError`
  (sdk-core ADR-0060, decision 7, amendment 2026-11-29, which names the fixed table; the
  maintainer's decision of 2026-11-27). Where the release lists an XLS, `get_data` downloads
  it where its `table`, `region` and `attribute` keep a record of those pages or of a U.S.
  page (Units, below), whatever its `commodity` keeps, `list_commodities` where the month's
  records hold one of those pages, and `list_tables`, `list_regions` and `list_attributes`
  never. An XLS that cannot be read leaves the layout's commodity and no unit, and
  `meta.request` names `xls_url` only where a record reads its commodity or its unit from the
  XLS. Offline tests hold `LAYOUT` against the block titles that `docs/upstream/OBSERVED.md`
  lists and against the XLS sample, and the live suite against the latest XLS each night
  (conventions §10; sdk-core ADR-0061, decision 12).
- **Units.** `unit` carries only what the file states for the row or the page
  (https://github.com/xippios/sdk-usda-wasde/pull/3). On the reliability pages `average`,
  `smallest` and `largest`, and the older forms' `average_difference`, `max_below` and
  `max_above`, take the nearest `commodity_label` attribute of their table at or before them,
  as the page reads; the other statistics stay `None`. On a page whose XML holds no unit
  attribute (pages 8 to 10, 18 to 30) a table value takes its table's `sub_report_subtitle`
  as printed. The U.S. pages (11 to 17, 31 to 34, `UNIT_PAGES`) hold unit attributes that
  state no row's unit, since the XML repeats every unit row in every row group of a matrix
  and keeps no trace of which the page prints: there a value takes the unit that the same
  release's XLS prints over it, `unit_source` `"xls"`
  (https://github.com/xippios/sdk-usda-wasde/issues/17). `read_units` (`parse/wasde_xls.py`)
  lays each page's sheet beside the page's records, one value cell each in the XML's order,
  joins a unit that stands in two cells (`Million` and ` Hundredweight`) and gives a page
  whose cells are not its records no unit; a row whose label prints a unit of its own, a
  price, a ratio or a per-capita figure (`Avg. Farm Price ($/bu)`), and a row indented
  further directly below such a row, take none: an empty unit, never a wrong one. A unit
  keeps its mark, page 32's `Million Pounds /4`, which gives the record a footnote `on`
  `"unit"`. Where the release lists no XLS, the XLS cannot be read or a sheet does not print
  its page's values as the XML does, those units stay `None` and `meta.notes` names the pages
  and why. July 2010 prints wrong units for corn in both files, which stay as printed
  (`docs/upstream/OBSERVED.md`, "Units of the U.S. pages").
- **The tasks.** `get_data` answers every record of the month, its filters `commodity`,
  `region`, `table` and `attribute` compared by equality with the record's `_label` after
  the fetch (conventions §2; sdk-core ADR-0061, decision 2); `list_tables`,
  `list_commodities`, `list_regions` and `list_attributes` answer one row per distinct text
  of the month's own records, with the tables that print it, `search` through core's
  `matches`. Each call downloads its files into a temporary directory and keeps nothing. No
  task slices a page or a commodity's matrix, answers a release in bulk or picks the latest
  release (conventions §14; sdk-core ADR-0060, decision 8): `get_data`'s `table` answers a
  page's tables, its `commodity` and `region` a commodity's rows, its `attribute` a row
  label's, and the first row of `list_releases` the latest release. Each description states
  the most requests of one call: `get_data` and `list_commodities` 27, `list_tables`,
  `list_regions` and `list_attributes` 26, `get_report_text` 28, and with `release_id` 3, 2
  and 4, each at most four times that with esmis's 4 attempts (conventions §8). The package
  packages no list and builds none but `LAYOUT`, the fixed table of the report's layout,
  which it writes by hand and which is the one exception of conventions §3 (sdk-core
  ADR-0060, decision 7, amendment 2026-11-29), so no reference refresh runs before a release
  (conventions §12), and `.copier-answers.yml` records `has_reference_data: false`.
  `get_data` alone has a cap of its own over MCP (`MCP_CAPS`; sdk-core ADR-0038, decision 4):
  640 rows or 655,360 bytes, which hold every table of a month whole, so one answer may pass
  500,000 bytes. The measure is of four files that `docs/upstream/OBSERVED.md` records as read
  whole, 2020-10, 2022-09, 2024-12 and 2025-05: of their 34 tables the largest and the
  longest is `World Cotton Supply and Use`, whose title heads pages 26 and 27, 588 records of
  at most 537,886 bytes, 2022-09's, with room for one more region of 28 records; the largest
  table of October 2026's nine samples, page 35's, is 252 records of 338,191 bytes. The files
  are not committed, so `tests/test_tasks.py` holds the rows against `OBSERVED.md`'s count of
  the pages' values and the bytes as measured (`WHOLE_MONTHS`). It is unpaged, since a
  continuation would run the task again and download the month's file again (sdk-core
  ADR-0061, decision 9), and its note names `table`, `commodity`, `region` and `attribute`
  with the tools that list their values (sdk-core ADR-0038, decisions 2 and 3). Every other
  tool keeps core's default, 200 rows or 64 KB, which holds `list_attributes`' longest month
  read whole, April 2015's, 138 rows of 21,936 bytes.
- **The narrative.** `get_report_text(year, month, *, release_id=None, name=None)` reads the
  release's XLS, sheet `WASDE Text` (`parse/wasde_xls.py`): one string per row with text,
  verbatim (25 for October 2026, the first `WASDE - 676\r`). A release without an XLS, or
  whose XLS has no such sheet, no text in it or only its placeholder (`PLACEHOLDER`, July
  2010's one row) while it has a PDF, is read from the PDF (`parse/wasde_pdf.py`, pypdf):
  one string per page from page 1 up to the first page that prints `Interagency Commodity
  Estimates Committees` on a line of its own, after its running header (`WASDE-484-6`):
  pages 1 to 5 in July 2010; no later page is read, and no figure comes from a PDF (sdk-core
  ADR-0020 decision 4; https://github.com/xippios/sdk-usda-wasde/issues/62). Of the
  release's files it reads the first XLS and the first PDF by the rule of a month's release,
  so the report's own PDF, where 0.3.0 read a revision or a special report listed before it
  in six months from May 2001 to July 2006. Where the report's PDF cannot be read, the PDF
  that ESMIS lists before it answers, with a note, and where that one is refused too its
  refusal stands, as in 0.3.0; where the release has no PDF, or its PDF cannot be read after
  a placeholder, the placeholder answers, as in 0.3.0, with a note that says why.
  `meta.vintage` is the ESMIS release id, as on every task that reads a file. The release is
  the month's latest that carries an XLS or a PDF, or the one `release_id` names; a month
  whose releases carry neither is refused naming their formats. The task refuses no month
  before July 2010. ESMIS lists revision workbooks as the XLS of some releases of 2001 to
  2008, and which older report workbooks hold the sheet is unknown: hence the fallback.
- **Samples and fixtures.** Fourteen samples under `tests/fixtures/files/wasde_xml/`, each
  under 256 KiB: nine verbatim cuts of whole pages of the October 2026 file, named after
  their pages (`sr08_sr35_sr36.xml`), which hold 16 of the 30 pages; three of the older
  forms, behind their month, July 2010's and October 2014's of pages 18 and 35 to 37 and
  April 2011's of pages 35 to 37; page 37 of August 2013's file without a prefix; and the 14
  other pages of December 2024's file, `wasde1224v2.xml`, a month whose file is a `v2`, each
  table cut to its first two groups (`--groups 2`), so the samples of today's form hold all
  30 pages. Three under `wasde_xls/`, each copied cell by cell with xlwt (a dev dependency):
  the October 2026 XLS's sheets `WASDE Text`, `Page 8` and `Page 12` to `Page 15`, its sheets
  of the other U.S. pages, 11, 16, 17 and 31 to 34, and July 2010's sheet `WASDE Text`, which
  holds its placeholder; and one under `wasde_pdf/`, the July 2010 PDF whole (release
  95659). All are written by `scripts/cut_sample.py`, from one download each or from a file
  downloaded before (`--file`), provenance in its `README.md`. The download's replay
  fixtures under `download_release_file/` are the recorded exchanges: `wasde1026_xml.json`
  with the sample `sr08_sr35_sr36.xml` as its body, `wasde1026_xml_sr11_sr24.json` with
  `sr11_sr24.xml`, `wasde1026_xml_sr14.json` with `sr14.xml`, `wasde-08-12-2013_xml.json`
  with `2013_08_sr37.xml`, and `wasde1026_xls.json` and `wasde1026_xls_us_pages.json` with
  the two XLS samples of October 2026 (base64), each marked `sample` with the whole file's
  `original_bytes` and `sha256`, rewritten in the script's own step and written with core's
  `write_fixture` (sdk-core ADR-0020, amendment 2026-11-18, point a; sdk-core ADR-0042,
  decision 4), and `wasde-07-09-2010_pdf.json` with the whole PDF (base64), unmarked. Earlier
  runs of the script recorded them through this package's own client, which sends nothing now:
  they stay as recorded, the script records no fixture, and a new recording waits for a public
  route through xippios-usda-esmis (conventions §6; sdk-core ADR-0021, decision 1). The
  secret scan skips their `sha256` lines and reads the three base64 bodies as secrets, which
  `.secrets.baseline` holds audited, `is_secret: false`: no line rule tells a base64 body
  from a token (https://github.com/xippios/sdk-usda-wasde/pull/5). A test serves a sample
  that no fixture records at its file's URL in memory, as the recorded downloads serve the
  others: pages 31 and 32, and July 2010's workbook, whose placeholder sends the narrative to
  the PDF; another replays release 95659 with its XLS left out. `.gitattributes` marks
  `tests/fixtures/files/**` `-text`, so no checkout converts the samples' CRLF
  (https://github.com/xippios/sdk-usda-wasde/pull/3). The catalog fixtures are esmis's
  answers recorded here through core's recorder with esmis's client (sdk-core ADR-0021), but
  those that xippios-usda-esmis recorded itself, byte for byte: WASDE's release page 1,
  `release_find_by_identifier/wasde_page1.json`
  (https://github.com/xippios/sdk-usda-wasde/pull/64, decision 4), pages 0 to 7 of
  2026-11-27 and `release_find_by_id/95621.json`; and those that `scripts/probe_releases.py`
  recorded on 2026-12-03 through this package's own client, page 8 and the three releases of
  2019-11-08, `release_find_by_id/95544.json` to `95546.json`, which stay as recorded while the
  script now reads them through esmis's tasks and records nothing.
- **Live budget.** The nightly run reads the latest release, each file kind once, through one
  session fixture, `latest` (https://github.com/xippios/sdk-usda-wasde/pull/3 and
  https://github.com/xippios/sdk-usda-wasde/pull/5): `list_releases` finds the latest
  release's month, `get_data` runs once for it and downloads the XML and the XLS through
  xippios-usda-esmis, a copy of both kept for the live parser tests, and the release's PDF
  is downloaded once through esmis's `download_release_file`. It checks that pages 12 to 15
  take their commodities and every U.S. page its units from the one download of the XLS,
  with no note that a unit stayed empty, and holds the fixed table against the latest XLS's
  block titles. The four list tasks and `get_report_text` run live through the fixture
  `served`, which hands their downloads the session's copy, their lookups live unless
  esmis's cache answers them. Two past months are read whole, each by its release id, which
  walks no list: `get_data(2013, 8, release_id=95621)`, the revision's XML with its XLS, and
  `get_report_text(2010, 7, release_id=95659)`, the narrative from the PDF. The requests are
  keyless, seven of them downloads: 38 without a hit of esmis's cache, as counted from the
  code, 2 for `test_list_releases_live`, 10 in `latest` (the walk of `list_releases` and of
  `get_data`, 2 pages each, then the release and the file for the XML, the XLS and the PDF),
  then 3, 4, 3, 3 and 3 for the lookups of `list_tables`, `list_commodities`,
  `list_regions`, `list_attributes` and `get_report_text`, and 5 for each past month (the
  release by its id, then the release again and the file for each of its two files); about
  12 where the cache answers the repeated reads. Core's testing plugin prints the count of a
  run, `requests sent by the live run: <n>`.
