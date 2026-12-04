# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/) (pre-1.0: breaking changes bump the minor).

## [0.3.1] - 2026-12-04

### Added

- `parse.read_units(path, records)` answers the unit that a release's XLS prints over each value
  of the U.S. pages, by printed page, as `get_data` reads it, and `parse.wasde_xls` exports it
  with `unit_pages`, the pages of `UNIT_PAGES` that the records hold, `UNIT_PAGES`, the printed
  pages 11 to 17 and 31 to 34, and `PLACEHOLDER`, the text that July 2010's sheet `WASDE Text`
  prints in place of the narrative. `parse.wasde_xml` exports `PAGES`, the printed pages 8 to 37
  that the tasks ask a month's file for, and `models` exports `UnitSource`, the type of
  `WasdeRecord.unit_source`.
  (https://github.com/xippios/sdk-usda-wasde/issues/93)
- `get_data`'s records of pages 11 to 17 and 31 to 34, those of the United States, carry the
  unit that the same release's XLS prints over each value, with a new field, `unit_source`,
  `"xls"`, where 0.3.0 left `unit` empty. A row whose label prints a unit of its own, a price,
  a ratio or a per-capita figure, keeps `unit` empty, as does every row of a page whose XLS
  cannot be read or does not print its values as its XML does, and a note says so. Page 32's
  `Million Pounds /4` brings the note of its mark among the record's footnotes, and a call that
  keeps a record of those pages reads the XLS within the 27 requests that its description
  states.
  (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/17)
- `get_data` takes `attribute`, compared by equality with each record's `attribute_label` after
  the download: `attribute="Ending Stocks"` keeps page 14's `  Ending Stocks` and the world
  pages' `Ending\r\nStocks` alike. The note of `get_data`'s cap over MCP names it with
  `usda_wasde_list_attributes`, which lists its values.
  (sdk-core ADR-0061, https://github.com/xippios/sdk-usda-wasde/issues/32)
- `list_attributes(year, month, *, search=None)` answers a month's row labels, one
  `WasdeAttribute` per text as printed, `attribute`, with its `attribute_label` and the tables
  that print it, 110 to 138 a month in the files read, and takes `release_id` and `name` as the
  other lists take them. The MCP server serves it as `usda_wasde_list_attributes`.
  (sdk-core ADR-0061, https://github.com/xippios/sdk-usda-wasde/issues/23)
- `parse.wasde_xml` exports `label`, which reads a printed text as the `_label` fields do, and
  `marks`, the footnote marks a text carries, and `parse.wasde_xls` exports `BLOCK_PAGES`, the
  printed pages whose sheets print a block title over each table, 12 to 15: 0.3.0 exported the
  three, and its changelog named none of them.
  (https://github.com/xippios/sdk-usda-wasde/issues/73)
- `get_data`, `get_report_text`, `list_tables`, `list_commodities` and `list_regions` take
  `release_id` and `name`, keyword-only, which name the release and the file to read:
  `release_id` reads the release by its id and walks no list, 3 requests at most where the walk
  may take 27 (4 and 28 for `get_report_text` where a refused report PDF gives way to the PDF
  listed before it), and `get_data(2013, 8, name="ORIGwasde-08-12-2013.xml")` reads August 2013's
  original. An id of another month or publication is refused with both dates, and a name the
  release lacks with its files. Where the walk finds several releases in the month with a file
  of the kind read, or the release several files of that kind, `meta.notes` names those not
  read.
  (https://github.com/xippios/sdk-usda-wasde/issues/16)
- `get_data`, `list_tables`, `list_commodities` and `list_regions` answer the months from July
  2010 to July 2015, all 30 pages, which 0.3.0 refused with `ValidationError` after the
  download. Twelve of these months were read whole, and a file of yet another form, or one that
  lacks a page, is still refused whole, since the tasks ask `parse_wasde_xml` for pages 8 to 37
  by its new `pages`. On the reliability pages 35 to 37 the files from July 2010 to April 2011
  at least print `average_percent`, `average_difference`, `max_below` and `max_above` in place
  of the first five of today's statistics.
  (https://github.com/xippios/sdk-usda-wasde/issues/19)

### Changed

- The package is tested on xippios-usda-esmis 0.4.1, which its bound `~=0.4.0` admits beside
  0.4.0, and nothing in it changes for that release. That release's nightly run checks the
  order of WASDE's releases over pages 0 to 4 of WASDE's list. This package's nightly run
  reads August 2013 and July 2010 by their release ids beside the latest month.
  (https://github.com/xippios/sdk-usda-wasde/issues/24,
  https://github.com/xippios/sdk-usda-esmis/pull/100)

### Fixed

- A record of page 14 carries the page's subtitle, `(Rough Equivalent of Rough and Milled
  Rice)`, the basis of the U.S. rice figures, as its last footnote, with `on` `"table"` and no
  mark, after the footnotes that 0.3.0 gave it in the same order. On pages 35 to 37 from July
  2010 to April 2011 the subtitle that names the years of the statistics stands there too,
  `Differences between projected & final estimate, 1981/82-2009/10 1/`, followed by the note
  of its mark. 0.3.0 left out every subtitle that is no unit.
  (https://github.com/xippios/sdk-usda-wasde/issues/76,
  https://github.com/xippios/sdk-usda-wasde/issues/85)
- `get_report_text(2010, 7)` answers the narrative of the release's PDF, pages 1 to 5: its
  workbook's sheet `WASDE Text` holds only a placeholder sentence, which 0.3.0 answered as the
  narrative, and the task now reads a sheet that holds it alone as one without a narrative.
  Where the release's PDF cannot be read, or it has none, the placeholder still answers, with a
  note, and `parse_wasde_xls` answers it as before.
  (https://github.com/xippios/sdk-usda-wasde/issues/62)
- A release that lists an original, a revision or a special report beside the report's own file
  of a kind answers from the report's, which `meta.endpoint` names: a file named `ORIG…` or
  `R1…`, or whose name runs on after `wasde-MM-DD-YYYY`, is passed over. So `get_data(2013, 8)`
  reads `wasde-08-12-2013.xml`, the same bytes as the original that 0.3.0 downloaded,
  `get_report_text` of July and August 2013 reads the workbook without a prefix, whose
  narrative in July 2013 is the last revision's, and in six months from May 2001 to July 2006
  it reads the report's PDF, where 0.3.0 read a revision listed before it. Where the report's
  PDF cannot be read, that revision answers as in 0.3.0, with a note.
  (https://github.com/xippios/sdk-usda-wasde/issues/20)
- A record of a projected quarter on page 31, whose `forecast_month` reads `IV*`, carries the note
  that explains the mark, `Projection.`, with `on` `"forecast_month"`, a new value of that field.
  0.3.0 kept the mark in `forecast_month` and left its note out.
  (https://github.com/xippios/sdk-usda-wasde/issues/60)
- `get_data` answers a note that prints a year as `22/23` whole: 0.3.0 took such a year for the
  mark of another note and cut the note there. So the note `2/` of page 14's
  `Beginning Stocks 2/` goes on with the broken kernel rice by year,
  `22/23- 2.3; 23/24-1.6;24/25—2.8`, as in November 2026, and in October 2016 the note `1/` of
  page 16's Mexico table with `14/15 = 1,320, Oct-Aug 2015/16 = 1,352`.
  (https://github.com/xippios/sdk-usda-wasde/issues/60)

## [0.3.0] - 2026-12-02

### Added

- `parse.read_block_titles(path)` reads the block titles of pages 12 to 15 from a release's XLS,
  and `parse.parse_wasde_xml` takes them by keyword as `block_titles`. Where they are left out
  or give a page another number of titles than it has tables, the page takes its commodities
  from the fixed table of the report's layout, `parse.wasde_xml.LAYOUT`. (sdk-core ADR-0060,
  https://github.com/xippios/sdk-usda-wasde/issues/57)

### Changed

- Over MCP, `usda_wasde_get_data` answers at most 640 records or 655,360 bytes, which hold every table of a month whole, `World Cotton Supply and Use`'s 588 records of about 526,000 bytes the largest, where v0.2.0's `get_table` answered a page in at most 400 rows or 128 KB. A cut answer's note names `table`, `commodity` and `region` with the tools that list their values, and offers no continuation, since a second run would download the month's file again. (sdk-core ADR-0038, sdk-core ADR-0061, https://github.com/xippios/sdk-usda-wasde/issues/56)
- The README's `## Scope` states what of WASDE the package reads and what it leaves out,
  each choice that a caller cannot make with its public issue: the TXT tables before July
  2010, the XML of the older layouts that the reader refuses, the XLS's page sheets, a
  release or a file that the caller names, WAOB's archive of report data and its release
  dates. (https://github.com/xippios/sdk-usda-wasde/issues/56)
- The text of each argument of the six tools stands in the tool's input schema, beside its description, the task's docstring before `Args:`, under 1,000 characters. (https://github.com/xippios/sdk-core/issues/485)
- A task reads a page of ESMIS's list of releases or a release once within 300 seconds, from xippios-usda-esmis's response cache: a task that downloads a month's XML and XLS looks its release up once, and a second call of the month within that time sends only its downloads. (sdk-core ADR-0061, https://github.com/xippios/sdk-core/issues/479)
- A number without fractional digits is a JSON integer in the answers, a `value_number` of `2141` where v0.2.0's `value` read `2141.0`. (https://github.com/xippios/sdk-core/issues/478)
- Every refusal of a call as given says `Nothing was sent.` after its first sentence, the MCP adapter's refusal of an argument among them, and a refusal after a request says what was sent: that ESMIS's list of releases was read and no file requested, or which file was downloaded where the reader refuses it. The refusals' classes are unchanged. (https://github.com/xippios/sdk-core/issues/481)
- `meta.retrieved_at` of a task that reads a file is the oldest time of the answers it read, ESMIS's list of releases among them, where it was the time of the file's download. (https://github.com/xippios/sdk-core/issues/479)

### Fixed

- `list_releases(since=...)` and the tasks that read a month find the releases before December
  2018 that 0.2.0 missed. For any `since` after 1995-01-31 its walk of ESMIS's list ended at the
  list's fourth page at the latest, where a release of 1995 stands among those of 2018 to 2020:
  on the pages recorded on 2026-11-27 a walk from 2015-10-01 returned 97 of the 135 releases
  dated from then on, and 2016-05 was refused as a month without a release. A month found now
  whose XML has a layout that the reader does not know is refused after its download.
  (https://github.com/xippios/sdk-usda-esmis/issues/67,
  https://github.com/xippios/sdk-usda-wasde/issues/19)
- A value printed with a mark, as page 17's `"10.45 *"`, keeps its number in `value_number` and its mark in `value`, with the footnote that explains it. A mark printed in place of a value, `"3/"`, has no number. (https://github.com/xippios/sdk-usda-wasde/issues/22)

### Removed

- `xippios.usda.wasde.errors`, which held the template's empty `__all__` and no class, is removed, since the package refuses with core's errors, and `xippios.usda.wasde._client` no longer declares `API_KEY_ENV`, a key variable that no code read. (https://github.com/xippios/sdk-template/issues/300)

### Breaking

- This release bundles the adoption of `xippios-core` 0.5.0 and `xippios-usda-esmis` 0.4.0 with
  the package's own changes that this section lists, and accepts the window that this left.
  From 2026-11-28, when `xippios-usda-esmis` 0.4.0 reached PyPI, until this release, the latest
  release of that package and the latest of this one did not install together, since 0.2.0
  requires `xippios-core~=0.4.0` and `xippios-usda-esmis~=0.3.0`, and `xippios-usda-esmis` 0.4.0
  requires `xippios-core~=0.5.0`. (sdk-core ADR-0039,
  https://github.com/xippios/sdk-usda-wasde/issues/56)
- A past month in which ESMIS lists no WASDE answers the empty list with a note in `meta.notes`, where it raised `NotFoundError`, and a month after the latest release raises `NotFoundError` naming the latest and saying that ESMIS's list of releases was read and no file requested. The five tasks that read a month answer so, `get_report_text` among them. (sdk-core ADR-0061, https://github.com/xippios/sdk-usda-esr/issues/88)
- The package depends on `xippios-core~=0.5.0`, its extras likewise, and on `xippios-usda-esmis~=0.4.0`, is updated to sdk-template v0.5.0 and applies conventions 1.31. (https://github.com/xippios/sdk-usda-wasde/issues/56)
- `list_releases` without `since` is refused with `InvalidRequestError` after its first request, where it walked WASDE's 29 pages, since xippios-usda-esmis 0.4.0 walks at most 24 pages in a call. A walk from `since` reads one page past the last release it keeps and reaches back to about 1982, so `list_releases` or `get_report_text` from further back is refused after its 24 requests, and each description states its call's most requests and, with the 4 attempts of each counted, the most it spends, 108 at most. (sdk-core ADR-0034, https://github.com/xippios/sdk-core/issues/480)
- `get_data` and the three lists refuse a month before July 2010, the first with an XML file, with `InvalidRequestError` before anything is sent, naming the TXT tables' issue. A month outside 1 to 12 is refused likewise. (https://github.com/xippios/sdk-usda-wasde/issues/31)
- `get_data(year, month, *, commodity=None, region=None, table=None)` answers one `WasdeRecord` per value of a month's tables, complete in itself: the page's title with the report's number beside it, the report's month, the table, the commodity, the region, the market year with its status, the forecast month, the row label with its class and statistic, the unit, `value` as printed with `value_number` beside it, and the footnotes with their texts, each label beside its `_label`, and no page's element or matrix. It replaces the bulk `get_release` and its `WasdeXmlCell`, whose `cell_value` is now `value` and whose number is now `value_number`, `parse.parse_wasde_xml` returns `list[WasdeRecord]` where it returned `list[WasdeXmlCell]`, and its filters compare the records' `_label` fields after the fetch. On pages 12 to 15 the commodity is the block title of the same release's XLS, else a fixed table of the report's layout, and `commodity_source` says `title`, `xls` or `layout`, as `region_source` says `title` for a region read from the table's title. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/57)
- `read_report_text(month=None)` is now `get_report_text(year, month)`, with its tool `usda_wasde_get_report_text`. The year and the month are required, and `meta.vintage` is the ESMIS release id for the XLS as for the PDF. (https://github.com/xippios/sdk-usda-esr/issues/60)
- `list_releases` takes `since` and `until` by keyword alone, and its `Release` keeps ESMIS's `id`, `release_datetime` and `files`, without `month` and `revision`: a reposted month's file names carry `v2`. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-esr/issues/60)
- `list_tables`, `list_commodities` and `list_regions` take `(year, month, *, search=None)` and answer the distinct labels of that month's own records, `WasdeTable`, `WasdeCommodity` and `WasdeRegion`, read from its XML, and for the commodities of pages 12 to 15 from its XLS, else from the fixed table of the report's layout, as `commodity_source` says. Each call now downloads the month's file, where the packaged lists answered without a request. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/21)
- `get_balance_sheet` and its tool leave: a balance sheet is `get_data(year, month, commodity=..., region=...)`, the commodity and the region as the month's records read them. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/57)
- `get_latest_release` and its tool leave, since a task that picks the latest release leaves the source package: the latest release is the first row of `list_releases(since=...)`. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/57)
- `get_table` and its tool leave, with `WasdeTableValue`: a table is `get_data(year, month, table=...)`, the title as `list_tables` reads it. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/57)
- The four packaged lists under `reference/`, `params.py`, `enums.py` and the models `Table`, `Commodity`, `Region` and `Attribute` leave, with the script that built them: a package builds no list of its own but the fixed table of a report's layout, and the lists named every month by the labels of one. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/21)
- `meta.vintage` of every task that reads a file is the ESMIS release id, e.g. `"796099"`, where the XML's and the XLS's tasks gave the printed `Report_Month`. The record carries the report's month itself. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/57)

## [0.2.0] - 2026-11-21

### Added

- `xippios.usda.wasde.mcp.build()` returns the read-only tool set that
  `xippios-usda-wasde-mcp` serves, core's `ToolSet` with the caps of `tasks.MCP_CAPS`, so a
  host serves the eight WASDE tools beside other sources' in one server. `ENV_VARS`, beside
  `SOURCE`, names the variables the package reads: none, as the API is keyless.
  (https://github.com/xippios/sdk-core/issues/245,
  https://github.com/xippios/sdk-template/issues/81)

### Changed

- `docs/upstream/FETCHED.md` lists the pages that the snapshot's pages link and the
  snapshot does not request in a table `Not fetched`, each with its reason, where a
  paragraph named some of them: 147 rows, the folder of ESMIS's release files, the 72 data
  files of the historical data page and the files that Historical Changes & Revisions
  links among them. `scripts/refresh_upstream.py` writes the table from `NOT_FETCHED`, as
  sdk-core's conventions §3 ask, so that the next capture writes it too.
  (https://github.com/xippios/sdk-usda-wasde/issues/47)
- The packaged lists are the November 2026 release's (ESMIS release 796142), where they
  were October 2026's: `list_tables`, `list_commodities` and `list_regions` answer
  `meta.vintage` `November 2026`, `meta.endpoint` `wasde1126.xml` and `meta.retrieved_at`
  2026-11-20T18:03:38Z, every record's `report_month` is `November 2026`, and the
  descriptions of the tools `usda_wasde_list_tables`, `usda_wasde_list_commodities`,
  `usda_wasde_list_regions` and `usda_wasde_get_balance_sheet` name the November 2026
  release. Eight of the 30 tables state new footnotes, page 12's without its note on
  July's corn area and yield, page 35's on the November projection, and the titles of
  pages 35 to 37 read `Reliability of November Projections`. The 43 matrices, the 70
  regions and the 451 row labels keep their records but the month, and no record was
  added or removed. (https://github.com/xippios/sdk-usda-wasde/issues/43)
- The parsers' refusal of an XML attribute or an XLS cell that the known layout lacks names
  `docs/upstream/OBSERVED.md`, where it named `docs/upstream/layout.md`: the notes on what
  no upstream page documents, the layouts of a release's four files and ESMIS's list of
  WASDE releases, move there, each ending with the date and the release file or sample it
  was read from. The descriptions of the tools `usda_wasde_get_table`,
  `usda_wasde_get_balance_sheet` and `usda_wasde_read_report_text` no longer cite a
  decision by a name and a date. (https://github.com/xippios/sdk-usda-wasde/issues/13,
  https://github.com/xippios/sdk-usda-wasde/issues/12)
- `xippios-usda-wasde-mcp` names itself in its usage line and its errors, an unknown option
  ending `xippios-usda-wasde-mcp: error: unrecognized arguments: --bogus`, where they named
  the server, `xippios-usda-wasde`. Its help says that `--allow-remote` changes nothing on
  this read server, which is not held to loopback, where it spoke of a write server.
  (https://github.com/xippios/sdk-core/issues/167)
- A tool's error answer sets `isError` on its result beside the text
  `error: <ErrorClass>: <message>`, so a client tells `usda_wasde_get_balance_sheet`'s
  refusal of `"corn"` from data without reading the text.
  (https://github.com/xippios/sdk-core/issues/168)
- A refusal that names another task names its MCP tool too: `get_table`'s refusal of a page
  the packaged list lacks points to `list_tables` (over MCP, the tool
  `usda_wasde_list_tables`), `get_balance_sheet`'s of a commodity or a region to
  `list_commodities` or `list_regions` (`usda_wasde_list_commodities`,
  `usda_wasde_list_regions`), and its refusal of a month whose file lacks the matrices to
  `get_table` (`usda_wasde_get_table`). (https://github.com/xippios/sdk-core/issues/111)
- A route answers an argument that its schema refuses, a `get_table` without `table` or a
  `list_releases` whose `since` is no date, as problem details before the task runs: HTTP
  422, the title `InvalidRequestError` and the detail `<argument>: <message>`, such as
  `table: Field required`, where FastAPI's own 422 listed its error details with the
  input. (https://github.com/xippios/sdk-core/issues/66)
- The refusal of a page, a commodity or a region that the packaged lists lack ends with
  `If upstream added it since, the packaged list is out of date.`, where it named the
  maintainers' `/refresh-reference-data`, which an agent cannot run: `get_table("sr7")`
  names `sr37`, `sr27` and `sr17` and ends so. (https://github.com/xippios/sdk-core/issues/111)
- Adopts sdk-template v0.3.4, from v0.3.1, with conventions 1.27 and no new core minor: the
  floor stays `xippios-core~=0.3.0`, and no module or test changes. The README lists the
  documents a change follows under `## Documents`, and `CLAUDE.md` takes the place of
  `.claude/family.md`, which the update deletes, and cites sdk-core's records as
  `sdk-core ADR-NNNN`. (https://github.com/xippios/sdk-template/releases/tag/v0.3.4,
  https://github.com/xippios/sdk-usda-wasde/issues/10)
- Adopted sdk-template v0.3.1 (conventions §15), with no new core minor: the floor stays
  `xippios-core~=0.3.0`. `.github/CODEOWNERS` is rendered from the template's answers and
  names the code owner of the paths whose changes need one; `.gitignore` leaves copier's
  `*.rej` and `*.orig` out; `.claude/family.md`, `/adopt-release`, `/release-prep` and
  the PR template no longer describe how a pull request is merged.

### Breaking

- A tool refuses an argument that it does not declare before it runs, whatever its value,
  and names the ones it takes, where the argument was dropped and the tool ran without it:
  `usda_wasde_get_table` called with `year` answers
  `error: InvalidRequestError: year: Not an argument of this tool` with `table` and
  `month`, the arguments it takes, and downloads nothing, where it read the latest
  release's page. (https://github.com/xippios/sdk-core/issues/84)
- Adopts sdk-template v0.4.0, from v0.3.4, with `core_version=0.4.0`,
  `source_dependencies=[{name: usda-esmis, minor: "0.3", key_env: ""}]`: xippios-core 0.4.0
  and its conventions 1.28, and xippios-usda-esmis 0.3.0.
  (https://github.com/xippios/sdk-template/releases/tag/v0.4.0,
  https://github.com/xippios/sdk-usda-wasde/issues/39)
- Requires `xippios-core~=0.4.0`, from `~=0.3.0`, with its conventions 1.28, and
  `xippios-usda-esmis~=0.3.0`, from `~=0.1.0`. This package's tasks send the same requests
  and answer the same records through esmis 0.3. A caller that also calls esmis's own
  tasks takes esmis's changes since 0.1, among them `download_release_file` refusing a
  `dest` left out with `InvalidRequestError`.
  (https://github.com/xippios/sdk-core/releases/tag/v0.4.0,
  https://github.com/xippios/sdk-usda-esmis/releases/tag/v0.3.0)

## [0.1.1] - 2026-10-29

The first version on PyPI. 0.1.0 was tagged on 2026-10-28, on its release PR's merge,
but never published: the pending trusted publisher on PyPI named another project, and
a publish run whose tag exists cannot be re-run from the start, so the release is
re-done as a patch, as `publish.yml` prescribes. 0.1.1 ships 0.1.0 unchanged; what it
contains is listed under 0.1.0 in `CHANGELOG.md`.

## [0.1.0] - 2026-10-28

### Added

- Scaffold from [sdk-template](https://github.com/xippios/sdk-template): configured
  client for USDA WAOB World Agricultural Supply and Demand Estimates, MCP server and
  FastAPI router wired to the task layer, test harness with core's family check, CI,
  the nightly live tests and the release train, in which a release PR's merge tags and
  publishes.
- Depends on `xippios-usda-esmis` 0.1.0 (`~=0.1.0`), the package that finds and
  downloads USDA report files on ESMIS.
- Upstream documentation snapshot in `docs/upstream/`, captured by
  `scripts/refresh_upstream.py`: the ESMIS publication page and the page of the newest
  release, WAOB's WASDE page and the four pages its menu links (About WASDE, the FAQ,
  Historical Changes & Revisions, the historical data page), and WAOB's 2018 notice of
  the file names; a page www.usda.gov refuses to automated requests is kept from USDA's
  CDN origin, its www.usda.gov address recorded by status. `layout.md` describes the
  XML, XLS, TXT and PDF files as observed in the October 2026 release and the file kinds
  and names of every release ESMIS lists.
- `list_releases(since, until)` and `get_latest_release()`: WASDE's releases in ESMIS
  through `xippios-usda-esmis`'s tasks, each a `Release` with its id, its release time as
  printed, its files, its month (`"YYYY-MM"`) and its `revision` (`"v2"` for a month
  WAOB reposted); MCP tools `usda_wasde_list_releases` and `usda_wasde_get_latest_release`.
- `get_release(month)`, a bulk task, Python only: the XML of the latest release, or of
  the month's latest release that carries one, downloaded through esmis into a temporary
  directory and parsed into one `WasdeXmlCell` per value, 6543 for October 2026;
  `meta.vintage` is the file's `Report_Month`, `meta.endpoint` the file's name.
- `parse.parse_wasde_xml(path)`: the XML of pages 8 to 37 read with the standard
  library's ElementTree, labels as printed; `unit` is the subtitle of the pages that
  state their unit there and the reliability tables' label for their average, smallest
  and largest, `None` on the U.S. pages, whose unit rows the XML repeats in every row
  group; an attribute the parser does not know raises `ValidationError`.
- Six XML samples cut from the October 2026 file by `scripts/cut_sample.py`, the esmis
  catalog fixtures and the download's replay fixture, its body a sample; the live test
  fetches the latest XML once. `docs/upstream/layout.md` now says that the XML repeats
  each unit row in every row group, which unit a path carries, and which attributes on
  elements are layout text.
- `list_tables(search)`, `list_commodities(search)` and `list_regions(search)`, MCP tools
  `usda_wasde_list_tables`, `usda_wasde_list_commodities` and `usda_wasde_list_regions`:
  answered without a request from four lists packaged under `reference/`, read from the
  October 2026 release (`wasde1026.xml`, `wasde1026.xls`): its 30 table pages with
  their titles, subtitles, footnotes and matrices, the 43 supply-and-use matrices of
  pages 11 to 30, 32 and 33 with their commodity and region, its 70 region texts with
  their pages, and its 451 row labels by matrix (`reference/attribute.json`, for the
  tasks to come, no task yet).
  The XML names the commodity of no matrix as a whole: on pages 12 to 15 it is the XLS's
  block title of the same position, and the refresh refuses to write when a page's
  titles and matrices differ in number; elsewhere the title's words. Only page 32's
  records carry a `commodity`, one per row (e.g. `Beef`, `Pork`, `Broiler`, `Turkey`, `Red
  Meat & Poultry`), while the list names its matrix `Meats`, so
  `list_commodities(search="beef")` answers nothing. `meta.vintage` is the
  release's `Report_Month`. `scripts/refresh_reference.py` downloads the latest XML and
  XLS through esmis (five requests) and writes the lists, refreshed before each release;
  the nightly live test compares them with the latest release, the month word of the
  reliability titles masked and each table footer compared only for whether it is set,
  never its text, which changes every release.
- `xlrd` is a dependency, reading the XLS's block titles and its narrative sheet.
- `get_table(table, month)` and `get_balance_sheet(commodity, region, month)`, MCP tools
  `usda_wasde_get_table` and `usda_wasde_get_balance_sheet`: the values of one page of
  the month's XML, or of one commodity's supply-and-use matrix as the packaged commodity
  list names it, the U.S. or Mexico page for `"United States"` (the default) or
  `"Mexico"` where the commodity has one (page 11's by-class wheat table left to
  `get_table`), else the rows of its world pages whose region, without indent and
  footnote marker, is the one given (`"Argentina"`, `"World"`). Both read the XML as
  `get_release` does, one download per call, nothing kept, with its `meta`; a page,
  commodity or region the packaged lists lack is refused before anything is sent,
  naming the closest. Their records, `WasdeTableValue`, are `WasdeXmlCell` projected
  without the page's labels (page title, subtitle, footnotes, report month), which
  `list_tables` and `meta.vintage` state once. MCP caps of their own, each with a note
  that says how to see the rest: `get_table` 400 rows or 128 KB, `get_balance_sheet`
  300 rows or 128 KB; every page and balance sheet of October 2026 fits.
- `read_report_text(month)`, MCP tool `usda_wasde_read_report_text`: the release's
  narrative as text, from its XLS's sheet `WASDE Text` (25 paragraphs for October 2026,
  `meta.vintage` the month the first table sheet prints), or, for a release without an
  XLS or whose XLS holds no such sheet, from its PDF's narrative pages, up to the page
  headed Interagency Commodity Estimates Committees, `meta.vintage` the ESMIS release id
  (`"95659"`), since a PDF prints a date, not a month label; no figure is read from a
  PDF.
- `parse.parse_wasde_xls(path)` and `parse.parse_wasde_pdf(path)`, the narrative's
  parsers (`WasdeXlsText`, `WasdePdfPage`); `pypdf` is a dependency, `xlwt` a dev
  dependency that writes the XLS sample.
- `scripts/cut_sample.py` cuts XLS samples (sheets copied cell by cell with xlwt) and
  keeps PDF samples whole: an XLS sample of the October 2026 release's sheets `WASDE
  Text` and `Page 8`, the July 2010 PDF (release 95659) and their download fixtures, a
  second XML download fixture whose body is the sample of pages 11 and 24. The live
  tests fetch the latest release's PDF once beside its XML and XLS and run the new tasks
  on those files.
