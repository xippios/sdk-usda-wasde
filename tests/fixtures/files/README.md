# Sample files

A sample of each file kind the parsers read, `<file_kind>/<case>.<ext>`: a small real
file, or the first rows of one as conventions §10 allows, never typed in by hand
(sdk-core ADR-0020). A binary file carries no comment, so each sample's provenance is one row
here: the release id, the URL, the bytes and sha256 of the full file as upstream serves
it, and the UTC time it was fetched, with `Z`.

Every sample is written by `scripts/cut_sample.py` from one download of the file, which
prints its row below; Kept says what of the file it holds. The download is
xippios-usda-esmis's `download_release_file`. Earlier runs that recorded a download's fixture
sent one GET by core's `send_once` through this package's own client after
xippios-usda-esmis's `get_release` read the release; the script records no fixture now, and
those fixtures stand as recorded. `--file` cuts a file that was downloaded before, and its row
gives the URL, the sha256 and the time of that download.

- `wasde_xml/` holds verbatim cuts of a release's XML: the file's leading bytes up to and
  including the root's opening tag, the pages kept (`<srNN>` to `</srNN>`, each with the
  line break and indent before it), the root's closing tag, all as the file has them. A
  sample is named after the pages it keeps, and each but the cut of each table's first
  groups below parses to the same records as those pages of the whole file. Nine are
  October 2026's. Three hold the three older forms, which differ on pages 35 to 37
  (`docs/upstream/OBSERVED.md`, "Older and revised files"), behind their month:
  `2010_07_...` (July 2010) and `2014_10_...` (October 2014) with page 18, and
  `2011_04_...` (April 2011). They are cut from files that
  `scripts/probe_releases.py` downloaded on 2026-11-27 and on 2026-12-03. `2013_08_sr37.xml`
  is page 37 of August 2013's file without a prefix, `wasde-08-12-2013.xml`.
- `wasde_xml/2024_12_sr10_sr18_sr19_sr20_sr21_sr22_sr23_sr25_sr26_sr27_sr28_sr29_sr30_sr33_first2.xml`
  holds the 14 pages that no sample of October 2026 holds, so that the samples of today's form
  hold all 30. It is cut from December 2024's file, `wasde1224v2.xml`, a month whose file is
  a `v2`, downloaded on 2026-11-27 beside July 2010's: those 14 pages whole are 1 MB.
  Each table keeps its first two groups, a region, a commodity, a year or a row label each,
  with all it nests, byte for byte; each later group is left out with the bytes before it.
  So the sample gives the records of each table's first two groups, each of them one of the
  file's, in the file's order, which `scripts/cut_sample.py --groups` checks before it writes
  the sample.
- `wasde_xls/` holds the October 2026 release's XLS cut to six sheets, `WASDE Text` (the
  narrative), `Page 8` (whose first cell prints the report month) and `Page 12` to
  `Page 15` (whose block titles name the tables' commodities): a binary workbook
  cannot be cut by bytes, so the script copies every cell that holds a value, at its row
  and column, with its type and value as xlrd reads them, into a workbook written with
  xlwt, and reads the copy back to compare it with the original, cell for cell. No
  formatting is kept, and a text cell holding no character is left empty, as xlwt writes
  it. `page_11_page_16_page_17_page_31_page_32_page_33_page_34.xls` is the same file cut
  alike to the sheets of the other U.S. pages, whose units the XML states for no row,
  from a second download on 2026-12-03. `2010_07_wasde_text.xls` is July 2010's workbook
  cut to its sheet `WASDE Text`, whose
  one row is a placeholder sentence in place of the narrative, from the file that
  `scripts/probe_releases.py` downloaded on 2026-11-27.
- `wasde_pdf/` holds the July 2010 release's PDF whole (release 95659, the first with an
  XML file), the PDF sample under 256 KiB whose download fixture stays under the cap as
  well (base64 adds a third).

The download's replay fixtures under `../download_release_file/` are the recorded GET
exchanges of the files: `wasde1026_xml.json` carries `wasde_xml/sr08_sr35_sr36.xml` as its
body, `wasde1026_xml_sr11_sr24.json` `wasde_xml/sr11_sr24.xml`, `wasde1026_xml_sr14.json`
`wasde_xml/sr14.xml`, `wasde-08-12-2013_xml.json` `wasde_xml/2013_08_sr37.xml` and
`wasde1026_xls.json`
`wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls` (base64) and
`wasde1026_xls_us_pages.json`
`wasde_xls/page_11_page_16_page_17_page_31_page_32_page_33_page_34.xls` (base64), each marked
`sample` with the whole file's bytes and sha256 (sdk-core ADR-0020, amendment 2026-11-18,
point a);
`wasde-07-09-2010_pdf.json` carries the whole PDF (base64), unmarked.

| File | Release | URL | Bytes | sha256 | Kept | Fetched |
| --- | --- | --- | --- | --- | --- | --- |
| `wasde_xml/sr08_sr35_sr36.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr08, sr35, sr36 | 2026-10-28T15:06:18Z |
| `wasde_xml/sr09_sr16.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr09, sr16 | 2026-10-28T15:06:18Z |
| `wasde_xml/sr11_sr24.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr11, sr24 | 2026-10-28T15:06:18Z |
| `wasde_xml/sr12_sr37.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr12, sr37 | 2026-10-28T15:06:18Z |
| `wasde_xml/sr13_sr34.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr13, sr34 | 2026-10-28T15:06:18Z |
| `wasde_xml/sr31_sr32.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr31, sr32 | 2026-10-28T15:06:18Z |
| `wasde_xml/sr14.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr14 | 2026-11-27T07:44:38Z |
| `wasde_xml/sr15.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr15 | 2026-11-27T07:44:38Z |
| `wasde_xml/sr17.xml` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xml | 3569419 | 85e67ec8e8ec8eb98462596a4e784c170534630108cd51f4f42037756a9e50b9 | sr17 | 2026-11-27T07:44:38Z |
| `wasde_xml/2010_07_sr18_sr35_sr36_sr37.xml` | 95659 | https://esmis.nal.usda.gov/sites/default/release-files/3t945q76s/3n203z415/6t053g38w/wasde-07-09-2010.xml | 3719364 | e32c2378a008cf9fe5f6ba2861863c0cd78f5e89587a2abb56caa57c577908ed | sr18, sr35, sr36, sr37 | 2026-11-27T07:53:09Z |
| `wasde_xml/2011_04_sr35_sr36_sr37.xml` | 95649 | https://esmis.nal.usda.gov/sites/default/release-files/3t945q76s/z890rt626/dn39x192v/wasde-04-08-2011.xml | 2112947 | 6efb60f1937d05e26be6f86f43194c96de71d0cae89159cad6a45048a7293129 | sr35, sr36, sr37 | 2026-12-03T09:41:46Z |
| `wasde_xml/2013_08_sr37.xml` | 95621 | https://esmis.nal.usda.gov/sites/default/release-files/3t945q76s/bk128b299/wm117p338/wasde-08-12-2013.xml | 2129780 | 072337623d4242742abb994af4abfe73021089ee0bfa7de0f883f3ebae90cd15 | sr37 | 2026-12-03T09:40:53Z |
| `wasde_xml/2014_10_sr18_sr35_sr36_sr37.xml` | 95607 | https://esmis.nal.usda.gov/sites/default/release-files/3t945q76s/vh53ww03h/t435gd24k/wasde-10-10-2014.xml | 2082761 | db9cea77ef6a98b434bb6a09ee71698a24b68b66af28bf27787f622c51308e68 | sr18, sr35, sr36, sr37 | 2026-11-27T07:53:28Z |
| `wasde_xml/2024_12_sr10_sr18_sr19_sr20_sr21_sr22_sr23_sr25_sr26_sr27_sr28_sr29_sr30_sr33_first2.xml` | 95483 | https://esmis.nal.usda.gov/sites/default/release-files/3t945q76s/rb690665c/db78w722w/wasde1224v2.xml | 2052263 | 71bc46339a77ceca168ee97b0d37db5d1411ab8b2387b7aecfe7f991d324977c | sr10, sr18, sr19, sr20, sr21, sr22, sr23, sr25, sr26, sr27, sr28, sr29, sr30, sr33, each table's first 2 groups | 2026-11-27T07:53:36Z |
| `wasde_xls/wasde_text_page_8_page_12_page_13_page_14_page_15.xls` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xls | 354304 | 5beb5732b587807d10a12fddf58c1c1120a08891bef4f361a346ab68a7906025 | sheets WASDE Text, Page 8, Page 12, Page 13, Page 14, Page 15, copied cell by cell (values and types, no formatting) into a workbook written with xlwt | 2026-11-27T07:44:26Z |
| `wasde_xls/page_11_page_16_page_17_page_31_page_32_page_33_page_34.xls` | 796099 | https://esmis.nal.usda.gov/sites/default/release-files/796099/wasde1026.xls | 354304 | 5beb5732b587807d10a12fddf58c1c1120a08891bef4f361a346ab68a7906025 | sheets Page 11, Page 16, Page 17, Page 31, Page 32, Page 33, Page 34, copied cell by cell (values and types, no formatting) into a workbook written with xlwt | 2026-12-03T14:34:02Z |
| `wasde_xls/2010_07_wasde_text.xls` | 95659 | https://esmis.nal.usda.gov/sites/default/release-files/3t945q76s/3n203z415/jh343s72z/wasde-07-09-2010.xls | 304128 | baddad70943d2e72f3ad2c0178de13bccea903685b57ad0e6ed756581b538fd5 | sheets WASDE Text, copied cell by cell (values and types, no formatting) into a workbook written with xlwt | 2026-11-27T07:53:14Z |
| `wasde_pdf/wasde-07-09-2010.pdf` | 95659 | https://esmis.nal.usda.gov/sites/default/release-files/3t945q76s/3n203z415/8c97kq758/wasde-07-09-2010.pdf | 152211 | 8a4f13b3cd90e2ba92ddf368d6966691f9bcde94ae6705282f2cdac6161ce18e | the whole file | 2026-10-28T19:29:27Z |
