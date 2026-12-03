- A release that lists an original, a revision or a special report beside the report's own file
  of a kind answers from the report's, which `meta.endpoint` names: a file named `ORIG…` or
  `R1…`, or whose name runs on after `wasde-MM-DD-YYYY`, is passed over. So `get_data(2013, 8)`
  reads `wasde-08-12-2013.xml`, the same bytes as the original that 0.3.0 downloaded,
  `get_report_text` of July and August 2013 reads the workbook without a prefix, whose
  narrative in July 2013 is the last revision's, and in six months from May 2001 to July 2006
  it reads the report's PDF, where 0.3.0 read a revision listed before it. Where the report's
  PDF cannot be read, that revision answers as in 0.3.0, with a note.
  (https://github.com/xippios/sdk-usda-wasde/issues/20)
