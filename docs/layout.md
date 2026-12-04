# Layout

The files that every source of the family holds are laid out once, in the tree of
sdk-template's README,
[What gets generated](https://github.com/xippios/sdk-template/blob/main/README.md#what-gets-generated).
This file holds what `xippios-usda-wasde` adds to that tree, a module, a task file, a
script or a test of its own, each with what it holds, and the change that adds one updates it.

The import path is `xippios.usda.wasde` (sdk-core ADR-0006); `src/xippios/` is a
namespace package, and so is `src/xippios/usda/`, the provider level.
Where the API's operation ids repeat across its services, `api/` keeps one module per service
instead, named after the service, and this file says so (conventions §2).

```
src/xippios/usda/wasde/
  _client.py       the client of the scripts' recorded requests alone: no task sends through
                   it, since every request of a task goes through xippios-usda-esmis's tasks
                   (sdk-core ADR-0021), and by core's send_once scripts/cut_sample.py sends
                   through it the file's GET whose exchange it records as the download
                   fixture, and scripts/probe_releases.py the answers that stay as fixtures;
                   the package holds no errors.py, since it refuses with core's errors
  models.py        also Release, esmis's release projected; WasdeRecord with WasdeFootnote,
                   one value of a release's XML, complete in itself; WasdeTable,
                   WasdeCommodity, WasdeRegion and WasdeAttribute, the rows of the four list
                   tasks; and WasdeXlsText and WasdePdfPage, a paragraph of the XLS's
                   narrative and a narrative page of the PDF
  api/             empty: the package wraps no endpoint of its own; ESMIS's catalog and the
                   download are xippios-usda-esmis's tasks (sdk-core ADR-0021)
  parse/           wasde_xml.py, parse_wasde_xml, the records of a release's XML with
                   LAYOUT, the fixed table of pages 12 to 15; wasde_xls.py, parse_wasde_xls,
                   the narrative sheet WASDE Text, read_block_titles, the block titles of
                   pages 12 to 15, and read_units, the units of the U.S. pages, with xlrd;
                   wasde_pdf.py, parse_wasde_pdf, the narrative pages of a PDF, with pypdf
scripts/
  cut_sample.py    downloads one file of one release once (--format xml, xls or pdf, --name
                   for one of several) by xippios-usda-esmis's download_release_file, or by
                   core's send_once where it records the download fixture, or takes a file
                   downloaded before (--file), and writes its samples under
                   tests/fixtures/files/wasde_<format>/ (XML pages cut verbatim, with --groups
                   each table to its first groups, XLS sheets copied cell by cell with xlwt, a
                   PDF whole) and, if asked, that fixture
  probe_releases.py  one run of at most 38 requests: a page of WASDE's list, nine older and
                   revised files, and by bisection the two months in which the form of the
                   XML changes, at most four files each; it keeps every answer, records four
                   as fixtures and prints a line a file, the evidence of OBSERVED.md's note
                   "Older and revised files"; --from reads the kept files again
  compare_month.py  lays a month's XML beside its XLS, both downloaded before, and prints each
                   page's values, labels and notes compared, equal and different, the
                   evidence of OBSERVED.md's note "November 2026, cell by cell"; no request
tests/
  fixtures/        esmis's answers under esmis's wrapper names: release_find_by_identifier/,
                   WASDE's release pages 0, 1 and 8, and pages 0 to 7 of 2026-11-27,
                   release_find_by_id/, and the XML, XLS and PDF downloads under the task
                   that sends them, download_release_file/
  fixtures/files/  wasde_xml/, wasde_xls/ and wasde_pdf/, the samples of each file kind
  test_parse.py    the XML reader on the samples, which hold all 30 pages of today's form:
                   the record, its readings, where a commodity and a region come from, and the
                   fixed table against the block titles OBSERVED.md lists and against the XLS
                   sample
  test_parse_xls.py, test_parse_pdf.py  the narrative readers on the XLS and PDF samples,
                   and their refusals on workbooks and PDFs written in the test
  test_units.py    the units of the U.S. pages: read_units on the two XLS samples beside the
                   XML samples, its rules and refusals on workbooks written in the test, and
                   the units parse_wasde_xml gives
  test_cut_sample.py  cut_sample.py's download, its fixture, its cut of a file on disk and
                   its cut of each table to its first groups, offline
  test_probe_releases.py  probe_releases.py's limit, its bisection, its run answered from
                   memory and its reading of kept files, offline
  test_compare_month.py  compare_month.py on the pages that the XML and XLS samples both
                   hold, and OBSERVED.md's table of what it printed
  test_refresh_upstream.py  the snapshot's declaration and its hooks, offline
  test_observed.py docs/upstream/OBSERVED.md as committed: the release files it was written
                   from and what each note names as observed in
  test_readme.py   the README's Scope: its place before Install, and the public issue of
                   each choice it leaves out
docs/upstream/
  pages/           the ESMIS publication page and its newest release, WAOB's WASDE page and
                   the four pages its menu links, converted to Markdown
  New_WASDE_Filename_Format.pdf  WAOB's notice of the file names (2018), byte for byte
  OBSERVED.md      the notes written by hand: the release files' layouts and ESMIS's list
                   of WASDE's releases, as observed
```
