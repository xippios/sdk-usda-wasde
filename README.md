# xippios-usda-wasde

Typed Python client, MCP server and FastAPI routes for
[USDA WAOB World Agricultural Supply and Demand Estimates](https://www.usda.gov/oce/commodity/wasde), part of the
[xippios SDK family](https://github.com/xippios). Names and semantics follow the
upstream documentation; every response carries its metadata (source, endpoint,
retrieved_at, request).

## Scope

Of WASDE the package reads what ESMIS catalogs (`docs/upstream/`): the list of WASDE's releases
with their files, and of a month's release its XML, its XLS and its PDF. The XML's tables,
printed pages 8 to 37, are read as one record per value from July 2010 on, in four forms, which
the files read of each year from 2010 to 2026 have (`docs/upstream/OBSERVED.md`, "Older and
revised files"). A file of another form is refused whole, with `ValidationError` after its
download. A task also refuses a month's file that lacks a page, states a value outside an
attribute or gives a row of pages 35 to 37 other statistics, since it asks the reader for pages
8 to 37; `parse_wasde_xml` refuses these where it is asked for pages, and else reads what the
file holds. A value or a label under a name of the layout's own texts, or a row left out, is not
noticed. On pages 12 to 15, whose XML names no table's commodity,
the record reads the block titles of the same release's XLS, and where the XLS does not give
one for each table a fixed table of the report's layout, which the package writes by hand
(sdk-core ADR-0060, decision 7, amendment 2026-11-29). On the U.S. pages, whose XML states no
unit for a row, the record reads the unit that the same XLS prints over its value
(https://github.com/xippios/sdk-usda-wasde/issues/17). The narrative is read from the XLS's
sheet `WASDE Text`, and from the PDF's narrative pages, text only, where the release has no
XLS, or its XLS has no such sheet, no text in it or only its placeholder, as July 2010's has;
where such a PDF cannot be read, the placeholder answers, with a note. A task reads the month's
latest release that carries the file kind, and of its files of that kind the first that ESMIS
lists whose name marks no original, revision or special report, else the first: a name that
starts with `ORIG` or `R1`, or that runs on after `wasde-MM-DD-YYYY` before its extension. So in
August 2013 it reads the revision's XML, `wasde-08-12-2013.xml`, the same bytes as the
original's `ORIGwasde-08-12-2013.xml`, and in May 2001 the report's PDF, `wasde-05-10-2001.pdf`,
listed after `wasde-05-10-2001_wheat-revision.pdf`, though where the report's PDF cannot be
read, the PDF listed before it answers, with a note; `release_id` and `name` name another
release or file. A documented
choice that a caller cannot make yet stands here with its public issue (sdk-core ADR-0060,
decision 8):

- The TXT tables of the releases before July 2010, the first month whose WASDE has an XML
  file: `get_data` and the four lists refuse an earlier month before anything is sent
  (https://github.com/xippios/sdk-usda-wasde/issues/31).
- WAOB's archive of report data on www.usda.gov, monthly CSV files and two ZIP files of the
  months from April 2010 to December 2020
  (https://github.com/xippios/sdk-usda-wasde/issues/30).
- The release dates that WAOB's WASDE page prints for this year and the next
  (https://github.com/xippios/sdk-usda-wasde/issues/34).

What the package adds is filters after the fetch, since ESMIS serves a month's file whole:
`get_data`'s `commodity`, `region`, `table` and `attribute`, each compared by equality with a
record's `_label`, and `search` on the four lists, which answer the distinct labels of the
month's own records. It packages no list, builds no name or grouping of its own but the fixed table
of the report's layout above, and picks no latest release for the caller: `list_releases`
answers WASDE's releases newest first.

## Install

```bash
uv add xippios-usda-wasde            # client only
uv add "xippios-usda-wasde[mcp]"     # + MCP server
uv add "xippios-usda-wasde[http]"    # + FastAPI router
```

It depends on `xippios-usda-esmis`, installed with it, to list WASDE's releases in ESMIS's
catalog and to download their files; this package's server serves its own tools only.

No API key is needed.

## 30-second example

```python
from datetime import date

from xippios.usda.wasde import (
    get_data,
    get_report_text,
    list_commodities,
    list_releases,
)

releases = list_releases(since=date(2026, 1, 1))  # bound it: without since, refused
releases.data[0].id, releases.data[0].release_datetime  # "796142", 2026-11-10 12:00:00+00:00

corn = get_data(2026, 10, commodity="CORN")  # page 12's U.S. corn, from the XML and the XLS
corn.meta.endpoint, corn.meta.vintage  # "wasde1026.xml", "796099": the ESMIS release id
row = corn.data[0]
row.table_label, row.commodity_source  # "U.S. Feed Grain and Corn Supply and Use", "xls"
row.attribute_label, row.market_year_label, row.value  # "Area Planted", "2024/25", "90.9"
row.unit, row.unit_source  # "Million Acres", "xls": the XLS prints it over the row
[note.text for note in row.footnotes]  # the table's note and its 1/, as printed

list_commodities(2026, 10, search="rice")  # the month's own commodities: "TOTAL RICE", "Rice"
narrative = get_report_text(2026, 10)  # the XLS's sheet WASDE Text, one string a paragraph
narrative.data[1][:6]  # "WHEAT:"
```

`get_data` answers one record per value of a month's tables, pages 8 to 37 of the
release's XML, complete in itself (`WasdeRecord`; sdk-core ADR-0060, decision 7): the
page's title (`" WASDE - 676 - 12"`) with the report's number beside it
(`page_title_number`, `676`), the report's month, the table's title, the commodity, the
region, the market year with its status, the forecast month, the row label with its class
and statistic, the unit, `value` as printed (`"10.45 *"`) with `value_number` beside it
(`10.45`), and the footnotes with their texts. Each label stands as printed and beside it
its `_label`, the text with its line breaks, runs of spaces and footnote marks left out,
which the filters `commodity`, `region`, `table` and `attribute` compare; a market year's leaves its
status out too (`"2025/26"` for `"2025/26 (Est.) "`). Where the XML names the commodity or
the region only in the table's title, the record reads it there, and `commodity_source`
and `region_source` say `title`; on pages 12 to 15, whose
XML names no table's commodity, it reads the block title of the same release's XLS, or
where the XLS does not give one for each table a fixed table of the report's layout (sdk-core
ADR-0060, decision 7, amendment 2026-11-29), and `commodity_source` says which: `title`, `xls` or
`layout`. `unit` is what the file
states: the subtitle of the world and summary pages (8 to 10, 18 to 30), the label of a
reliability table for its average, smallest and largest, and in the oldest files for its
average difference and its largest below and above. On the U.S. pages (11 to 17, 31 to
34) the XML does not say which of its repeated unit rows the page shows, so the record
reads the unit that the same release's XLS prints over its value, `Million Acres` over
page 12's `Area Planted`, and `unit_source` says `xls`; a row whose label prints a unit of
its own, a price, a ratio or a per-capita figure (`Avg. Farm Price ($/bu)`), has none, and so
has every value of a U.S. page where the XLS cannot be read or does not print the page's
values as its XML does, with a note that says so
(https://github.com/xippios/sdk-usda-wasde/issues/17). A subtitle that
is no unit stands as the last of the record's footnotes, a note without a mark, followed by
the note of each mark it carries: page 14's `(Rough Equivalent of Rough and Milled Rice)`,
the basis of its rice figures, and on pages 35 to 37 from July 2010 to April 2011 the years
that the reliability statistics cover
(https://github.com/xippios/sdk-usda-wasde/issues/76,
https://github.com/xippios/sdk-usda-wasde/issues/85).

`list_tables`, `list_commodities`, `list_regions` and `list_attributes` answer the distinct
labels of the month's own records, read from its file, so every label and footnote is the
month's: `list_attributes` the row labels, 110 to 138 texts as printed in each month that
`docs/upstream/OBSERVED.md` records, each with its `attribute_label`, which `get_data`'s `attribute` compares, and the tables that print it.
`get_data` and the four lists refuse a month before July 2010, the first whose WASDE has
an XML file, before anything is sent: the TXT tables before it are
https://github.com/xippios/sdk-usda-wasde/issues/31. On the reliability pages 35 to 37 the
`statistic` names differ with the year: until April 2011 at least they are `average_percent`,
`average_difference`, `max_below`, `max_above`, `below_final` and `above_final`, as upstream
names them. A file of a form that the reader does not know raises `ValidationError` after its
download, naming the file. A task finds the month's release in
ESMIS's list of releases through xippios-usda-esmis, from the newest page to the first page
whose newest release is dated before the month, at most 24 pages, which reach back to about
1982: a month further back is refused after them. A past month without a WASDE answers the
empty list with a note, and a month after the latest release raises `NotFoundError` naming
it. xippios-usda-esmis's client keeps ESMIS's answers for 300 seconds, so a second call of
the month within that time reads only its files. Each call downloads the month's file and
keeps nothing. The six tasks of a month take `release_id` and `name`, keyword-only, the words
of xippios-usda-esmis's `download_release_file`: `release_id`, an id that `list_releases`
gives, reads that release by its id and walks no list, 3 requests at most where the walk may
take 27 (`get_report_text` 4 and 28, where a refused report PDF gives way to the PDF listed
before it), and an id of another month or of another publication is refused with both dates;
`name` reads the file of that name, `get_data(2013, 8, name="ORIGwasde-08-12-2013.xml")` the
original of August 2013, and a name the release lacks is refused with its files. Where the walk
finds several releases in the month with a file of the kind read, as on 2019-11-08, or the
release several files of that kind, `meta.notes` names those not read, and `meta.endpoint`
names the file that answered.
`get_report_text` answers the narrative as text, from the XLS's sheet `WASDE Text`, or from the
PDF's narrative pages for a release without an XLS or whose XLS has no such sheet, no text in it
or only its placeholder; no figure is ever read from a PDF. `meta.vintage` of every
task that reads a file is the ESMIS release id. Task functions are listed in the status
table below.

## MCP

```json
{
  "mcpServers": {
    "usda-wasde": {
      "command": "uvx",
      "args": ["--from", "xippios-usda-wasde[mcp]", "xippios-usda-wasde-mcp"]
    }
  }
}
```

Tools are read-only and named `usda_wasde_<verb>_<noun>`. Results are capped, at
200 rows or 64 KB unless a tool has a cap of its own, with a note on how to see the rest.
`--http` serves streamable HTTP instead of stdio.

## Status

<!-- Core's family check (tests/test_family.py) reads this table: keep the "## Status"
heading and the "Task function" column. Each row's Task function cell starts with the
task's name in backticks, alone or as its call (`get_data(code, year)`); several tasks in
one row are backticked names separated by commas; prose may follow. The tables list
exactly tasks.__all__, and tasks_write.__all__ where the package has write tasks. -->

| Upstream operation | Task function | MCP tool | Status |
| --- | --- | --- | --- |
| ESMIS `esmis_api_release_findByIdentifier` for `wasde`, through xippios-usda-esmis's `list_releases`, pages walked newest first | `list_releases(*, since=None, until=None)` | `usda_wasde_list_releases` | alpha |
| the month's XML, downloaded through xippios-usda-esmis's `download_release_file`, parsed by `parse_wasde_xml`, and its XLS for the block titles of pages 12 to 15 and the units of the U.S. pages | `get_data(year, month, *, commodity=None, region=None, table=None, attribute=None, release_id=None, name=None)` | `usda_wasde_get_data` | alpha |
| the month's XML, its tables' titles | `list_tables(year, month, *, search=None, release_id=None, name=None)` | `usda_wasde_list_tables` | alpha |
| the month's XML and XLS, its records' commodities | `list_commodities(year, month, *, search=None, release_id=None, name=None)` | `usda_wasde_list_commodities` | alpha |
| the month's XML, its records' regions | `list_regions(year, month, *, search=None, release_id=None, name=None)` | `usda_wasde_list_regions` | alpha |
| the month's XML, its records' row labels | `list_attributes(year, month, *, search=None, release_id=None, name=None)` | `usda_wasde_list_attributes` | alpha |
| the month's narrative: its XLS's sheet `WASDE Text` read with xlrd, else its PDF's narrative pages read with pypdf, text only | `get_report_text(year, month, *, release_id=None, name=None)` | `usda_wasde_get_report_text` | alpha |

## Upstream terms and attribution

Data comes from USDA WAOB World Agricultural Supply and Demand Estimates (https://www.usda.gov/oce/commodity/wasde), on whatever terms upstream
states for it, if any; this package adds no rights to it. Documentation snapshot and its
attribution: `docs/upstream/FETCHED.md`.

## Workflows

`ci.yml` runs ruff, its format check, mypy, pytest and pre-commit on Python 3.12, 3.13 and
3.14, requires a changelog entry of every pull request but Dependabot's and refuses a
fixture file over 256 KiB that a pull request adds or changes. It runs on every pull request and,
called by `publish.yml`, once for a release, and its job `ci` is the check the
organization's ruleset requires. It is handed no secret, and no variable switches it off.

`publish.yml` is the release train (conventions §12): on a push to `main` whose
`pyproject.toml` names a version that has no tag yet and has its section in `CHANGELOG.md`,
it runs `ci.yml`, refuses a core pinned to git, tags the merge commit, builds the package
and, once a reviewer of the environment `pypi` approves the run, publishes it to PyPI by
trusted publishing. Every push to `main` and a dispatch start it, and a push that brings no
release ends quietly. It is handed no secret: the step that tells a release is handed the
job's token as `GH_TOKEN`, the tag goes with the job's token and PyPI trusts the workflow
itself. Its job `tag` holds the one checkout of the repository that keeps its credentials,
since it pushes the tag with the job's token; every other checkout sets
`persist-credentials: false` (conventions §13). No variable switches it off.

`live.yml` runs every `live` test against the upstream with `--tb=short --assert=plain`, so
its public log holds neither a failing test's arguments nor the values an assertion compared.
It runs every night at 02:26 UTC and on demand, never on a pull request.
Its pytest step alone is handed `XIPPIOS_LIVE_TESTS`, and no secret.
A variable `WORKFLOW_LIVE` of `off`, the repository's over the organization's, switches it off.

`conventions.yml` calls the organization's review of a pull request against the documents
listed under Documents below, the check `conventions / conventions`, when a pull request
opens, is pushed to, reopens or is edited, and on a push to `main` or a dispatch the review
of the range of commits, `range / range`. It hands the review the organization's
secret of the model's key, by name. A variable `WORKFLOW_CONVENTIONS` of `off`, the
repository's over the organization's, switches both off.

`adr-index.yml` calls the organization's check of the ADR index, `adr-index / adr-index`,
which runs `scripts/adr_index.py --check`, when a pull request opens, is pushed to or
reopens. It hands over nothing, and the called workflow reads its switch itself: a variable
`WORKFLOW_ADR_INDEX` of `off`, the repository's over the organization's, skips the check.

`siblings.yml` runs `.github/scripts/check-siblings.sh`, which installs the wheel beside
every sibling on PyPI under the same provider namespace that shares its core minor and
beside the source packages it depends on, and proves that the namespace levels stay portions
(sdk-core ADR-0006, sdk-core ADR-0021). It runs on every pull request and push to `main`, a
check the ruleset does not require, in a workflow of its own, since `ci.yml` is core's file,
which `publish.yml` calls for a release. It hands the script the job's read-only token as
`GITHUB_TOKEN`, for the listing of the organization's repositories, since GitHub limits the
calls of a runner without one. A variable `WORKFLOW_SIBLINGS` of `off`, the repository's
over the organization's, switches it off.

## Documents

- sdk-core: [docs/conventions.md](https://github.com/xippios/sdk-core/blob/main/docs/conventions.md) — the conventions every xippios source package follows: its layout, names, results, tests and releases.
- sdk-core: [docs/adr.md](https://github.com/xippios/sdk-core/blob/main/docs/adr.md) — the index of the family's architecture decisions, which the conventions cite.
- sdk-core: [docs/definition-of-done.md](https://github.com/xippios/sdk-core/blob/main/docs/definition-of-done.md) — what a change satisfies before its pull request is opened.
- sdk-core: [docs/review-checklist.md](https://github.com/xippios/sdk-core/blob/main/docs/review-checklist.md) — what the review of a pull request checks, in order.
- sdk-usda-wasde: [docs/adr.md](https://github.com/xippios/sdk-usda-wasde/blob/main/docs/adr.md) — the index of this package's own decisions, generated from the records in `docs/adr/`.
- sdk-usda-wasde: [docs/upstream/FETCHED.md](https://github.com/xippios/sdk-usda-wasde/blob/main/docs/upstream/FETCHED.md) — the snapshot of the upstream documentation, the reference for names, parameters and semantics.
- sdk-usda-wasde: [docs/upstream/OBSERVED.md](https://github.com/xippios/sdk-usda-wasde/blob/main/docs/upstream/OBSERVED.md) — what no upstream page documents: the layouts of a release's XML, XLS, TXT and PDF and ESMIS's list of releases, as observed, each note with the file it was read from.

## Licence

Apache-2.0. See [LICENSE](https://github.com/xippios/sdk-usda-wasde/blob/main/LICENSE).
