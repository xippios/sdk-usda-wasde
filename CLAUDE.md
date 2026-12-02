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
| API base URL | `https://esmis.nal.usda.gov`, ESMIS, which catalogs WASDE's releases and serves their files; this package's tasks, and its scripts that fetch a release's file, reach it only through `xippios-usda-esmis`'s tasks (conventions §2; sdk-core ADR-0021), but for one request: where `scripts/cut_sample.py` records the download's fixture, it sends the file's GET through this package's own client by core's `send_once`, since core's recorder sends through the source's own client and returns the exchange, which esmis's `download_release_file` writes to a file and returns none of; the snapshot's two pages of that host, the publication page and its newest release's, are fetched by core's refresh frame through the client it builds (`scripts/refresh_upstream.py`; conventions §3) |
| Documentation | https://esmis.nal.usda.gov/publication/world-agricultural-supply-and-demand-estimates and WAOB's pages under https://www.usda.gov/oce/commodity/wasde, snapshotted in `docs/upstream/` by `scripts/refresh_upstream.py` (`/refresh-upstream`); a page www.usda.gov refuses to automated requests is declared twice, at www.usda.gov by its status and at USDA's CDN origin, usda.azureedge.us, which keeps its file; no page names an OpenAPI or Swagger document; the file layouts, as observed, in `docs/upstream/OBSERVED.md`, each note with the release file or sample it was read from |
| Credentials | none; the API is open |
| Rate limit | 30 requests per minute, burst 1, esmis's self-imposed pace (upstream documents no limit; sdk-core ADR-0033), kept by `xippios-usda-esmis`'s client, through which every request of a task goes and which keeps its answers in core's response cache for 300 seconds; `_client.py` configures the same pace for that one request of `scripts/cut_sample.py`; no hourly or daily quota documented |
| Write tools | no, this package is read-only |
| Files | a release carries XML, XLS, TXT and PDF since 2016-10 (`docs/upstream/OBSERVED.md`); parsed in `parse/`, one module per file kind: the XML with the standard library's `xml.etree.ElementTree` (`parse/wasde_xml.py`); the XLS's narrative, sheet `WASDE Text`, with xlrd, a dependency (`parse/wasde_xls.py`), and the block titles of pages 12 to 15 in its page sheets (`read_block_titles`); the PDF's narrative pages with pypdf, a dependency, text only (`parse/wasde_pdf.py`; sdk-core ADR-0020 decision 4); the TXT is not read; the parser tests read the samples under `tests/fixtures/files/`, their provenance in its `README.md` (sdk-core ADR-0020) |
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
- **A month's release** (`_releases`, `_carrying`). A task that reads a month walks esmis's
  list from the newest page to the first whose newest release is dated before the month,
  and reads the month's latest release by its printed date that carries the file kind: in
  2010-12 and 2014-01 a later release carries a TXT or an ASC only and the month answers
  the earlier one's XML. A month is the printed date's. Since 2024-12 a reposted month is
  one release whose files carry `v2` (`wasde0626v2.xml`) and the original is not
  catalogued, so such a month answers its revision. Release 95621 (2013-08) lists the
  original's XML, `ORIGwasde-08-12-2013.xml`, before the revision's,
  `wasde-08-12-2013.xml`, and esmis's `download_release_file`, given a format alone, takes
  the first file of that format, so `get_data(2013, 8)` takes the original, which the
  reader refuses today (`docs/upstream/OBSERVED.md`, "Older and revised files";
  https://github.com/xippios/sdk-usda-wasde/issues/20 asks for the revision); 2013-07
  (95622) lists `R1` and `ORIG` PDF and XLS files beside one XML without a prefix.
  `get_data` and the three lists refuse a month before July 2010 before anything is sent,
  since the first XML is that of 2010-07-09, release 95659 (`FIRST_XML`;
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
  record's texts carry. No record names a page's element or a matrix of the file (`sr12`,
  `matrix2`): `table` is the table's title, `page_title` the page's as printed and
  `page_title_number` beside it the report's number that it prints first, and
  `market_year_label` the year with its status, `Est.` or `Proj.`, left out, which
  `market_year` keeps (conventions §3). A page's titles,
  subtitles and footers go to its report items in document order, one to all, N to N
  (pages 9, 11, 16, 31, 33, 37 checked). October 2026 prints 6543 values: 6513 numbers,
  six with the asterisks that page 17 explains, and 24 footnote marks on pages 26 and 27 in
  place of a value. The parser knows the October 2026 layout; the live test checks it
  against the current release nightly, and a file with an attribute or a structure that it
  does not know raises `ValidationError` after its download, naming the file.
  `docs/upstream/OBSERVED.md`, "Older and revised files", lists the months read and
  refused (https://github.com/xippios/sdk-usda-wasde/issues/19).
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
  maintainer's decision of 2026-11-27). `get_data` downloads the XLS where its `table` and
  `region` keep a record of those pages, `list_commodities` always, and `list_tables` and
  `list_regions` never. An XLS that cannot be read leaves the layout's commodity, and
  `meta.request` names `xls_url` only where a record reads the XLS. Offline tests hold
  `LAYOUT` against the block titles that `docs/upstream/OBSERVED.md` lists and against the
  XLS sample, and the live suite against the latest XLS each night (conventions §10;
  sdk-core ADR-0061, decision 12).
- **Units.** `unit` carries only what the file states for the row or the page
  (https://github.com/xippios/sdk-usda-wasde/pull/3). On the reliability pages `average`,
  `smallest` and `largest` take the nearest `commodity_label` attribute of their table at
  or before them, as the page reads; the other four statistics stay `None`. On a page whose
  XML holds no unit attribute (pages 8 to 10, 18 to 30) a table value takes its table's
  `sub_report_subtitle` as printed. On the U.S. pages (11 to 17, 31 to 34) it is `None`:
  the XML carries no per-row unit for them, since it repeats every unit row in every row
  group of a matrix, each with its text, and keeps no trace of which the page prints, and
  a unit on a value's path is its column's share of a unit printed across columns. The XLS
  and the TXT print the unit rows in place, and
  https://github.com/xippios/sdk-usda-wasde/issues/17 asks for the XLS's.
- **The tasks.** `get_data` answers every record of the month, its filters compared by
  equality with the record's `_label` after the fetch (conventions §2); `list_tables`,
  `list_commodities` and `list_regions` answer one row per distinct text of the month's own
  records, with the tables that print it, `search` through core's `matches`. Each call
  downloads its files into a temporary directory and keeps nothing. No task slices a page
  or a commodity's matrix, answers a release in bulk or picks the latest release
  (conventions §14; sdk-core ADR-0060, decision 8): `get_data`'s `table` answers a page's
  tables, its `commodity` and `region` a commodity's rows, and the first row of
  `list_releases` the latest release. The package packages no list and builds none but
  `LAYOUT`, the fixed table of the report's layout, which it writes by hand and which is the
  one exception of conventions §3 (sdk-core ADR-0060, decision 7, amendment 2026-11-29), so
  no reference refresh runs before a release (conventions §12), and `.copier-answers.yml`
  records `has_reference_data: false`. `get_data` alone has a cap of its own over MCP
  (`MCP_CAPS`; sdk-core ADR-0038, decision 4): 640 rows or 655,360 bytes, which hold every
  table of a month whole, so one answer may pass 500,000 bytes. The measure is of the three
  files that `docs/upstream/OBSERVED.md` records as read whole, 2020-10, 2024-12 and
  2025-05: of their 34 tables the largest and the longest is `World Cotton Supply and Use`,
  whose title heads pages 26 and 27, 588 records of at most 525,895 bytes, with room for
  one more region of 28 records; the nine samples' largest, page 35's, is 333,403 bytes.
  The files are not committed, so `tests/test_tasks.py` holds the rows against
  `OBSERVED.md`'s count of the pages' values and the bytes as measured. It is unpaged,
  since a continuation would run the task again and download the month's file again
  (sdk-core ADR-0061, decision 9), and its note names `table`, `commodity` and `region`
  with the tools that list their values (sdk-core ADR-0038, decisions 2 and 3). Every other
  tool keeps core's default, 200 rows or 64 KB.
- **The narrative.** `get_report_text(year, month)` reads the release's XLS, sheet
  `WASDE Text` (`parse/wasde_xls.py`): one string per row with text, verbatim (25 for
  October 2026, the first `WASDE - 676\r`). A release without an XLS, or whose XLS has no
  such sheet or no text in it while it has a PDF, is read from the PDF
  (`parse/wasde_pdf.py`, pypdf): one string per page from page 1 up to the first page that
  prints `Interagency Commodity Estimates Committees` on a line of its own, after its
  running header (`WASDE-484-6`, `WASDE-676-6`): pages 1 to 5 in July 2010 and October
  2026; no later page is read, and no figure comes from a PDF (sdk-core ADR-0020
  decision 4). `meta.vintage` is the ESMIS release id, as on every task that reads a file.
  The release is the month's latest that carries an XLS or a PDF; a month whose releases
  carry neither is refused naming their formats. The task refuses no month before July
  2010. ESMIS lists revision workbooks as the XLS of some releases of 2001 to 2008, and
  which older report workbooks hold the sheet is unknown: hence the fallback.
- **Samples and fixtures.** Nine samples under `tests/fixtures/files/wasde_xml/`, each a
  verbatim cut of whole pages of the October 2026 file under 256 KiB, one under
  `wasde_xls/`, the October 2026 XLS's sheets `WASDE Text`, `Page 8` and `Page 12` to
  `Page 15` copied cell by cell with xlwt (a dev dependency), and one under `wasde_pdf/`,
  the July 2010 PDF whole (release 95659), all written by `scripts/cut_sample.py`, one
  download each, provenance in its `README.md`. The download's replay fixtures under
  `download_release_file/` are the recorded exchanges, `wasde1026_xml.json` with the
  sample `sr08_sr35_sr36.xml` as its body, `wasde1026_xml_sr11_sr24.json` with
  `sr11_sr24.xml`, `wasde1026_xml_sr14.json` with `sr14.xml` and `wasde1026_xls.json` with
  the XLS sample (base64), each marked `sample` with the whole file's `original_bytes` and
  `sha256`, rewritten in the script's own step and written with core's `write_fixture`
  (sdk-core ADR-0020, amendment 2026-11-18, point a; sdk-core ADR-0042, decision 4), and
  `wasde-07-09-2010_pdf.json` with the whole PDF (base64); the secret scan skips their
  `sha256` lines and reads the two base64 bodies, the XLS's and the PDF's, as secrets,
  which `.secrets.baseline` holds audited, `is_secret: false`: no line rule tells a base64
  body from a token (https://github.com/xippios/sdk-usda-wasde/pull/5). Release 95659
  carries an XLS too, so the PDF path replays it with its XLS left out. `.gitattributes`
  marks `tests/fixtures/files/**` `-text`, so no checkout converts the samples' CRLF
  (https://github.com/xippios/sdk-usda-wasde/pull/3). The catalog fixtures are esmis's
  answers recorded here through core's recorder with esmis's client (sdk-core ADR-0021),
  but `release_find_by_identifier/wasde_page1.json`, xippios-usda-esmis's own recording of
  WASDE's release page 1, byte for byte
  (https://github.com/xippios/sdk-usda-wasde/pull/64, decision 4).
- **Live budget.** The nightly run reads the latest release only, each file kind once,
  through one session fixture, `latest` (https://github.com/xippios/sdk-usda-wasde/pull/3
  and https://github.com/xippios/sdk-usda-wasde/pull/5): `list_releases` finds the latest
  release's month, `get_data` runs once for it and downloads the XML and the XLS through
  xippios-usda-esmis, a copy of both kept for the live parser tests, and the release's PDF
  is downloaded once through esmis's `download_release_file`. The fixed table is held
  against the latest XLS's block titles. The three list tasks and `get_report_text` run
  live through the fixture `served`, which hands their downloads the session's copy, their
  lookups live unless esmis's cache answers them. The requests are keyless, three of them
  downloads: 25 without a hit of esmis's cache, as counted from the code, 2 for
  `test_list_releases_live`, 10 in `latest` (the walk of `list_releases` and of `get_data`,
  2 pages each, then the release and the file for the XML, the XLS and the PDF), then 3,
  4, 3 and 3 for the lookups of `list_tables`, `list_commodities`, `list_regions` and
  `get_report_text`, and about 6 where the cache answers the repeated reads. Core's testing
  plugin prints the count of a run, `requests sent by the live run: <n>`. The bytes and
  the line layout of the November 2026 XML are
  https://github.com/xippios/sdk-usda-wasde/issues/42's to record.
