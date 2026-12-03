- `get_report_text(2010, 7)` answers the narrative of the release's PDF, pages 1 to 5: its
  workbook's sheet `WASDE Text` holds only a placeholder sentence, which 0.3.0 answered as the
  narrative, and the task now reads a sheet that holds it alone as one without a narrative.
  Where the release's PDF cannot be read, or it has none, the placeholder still answers, with a
  note, and `parse_wasde_xls` answers it as before.
  (https://github.com/xippios/sdk-usda-wasde/issues/62)
