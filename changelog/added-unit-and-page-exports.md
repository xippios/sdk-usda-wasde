- `parse.read_units(path, records)` answers the unit that a release's XLS prints over each value
  of the U.S. pages, by printed page, as `get_data` reads it, and `parse.wasde_xls` exports it
  with `unit_pages`, the pages of `UNIT_PAGES` that the records hold, `UNIT_PAGES`, the printed
  pages 11 to 17 and 31 to 34, and `PLACEHOLDER`, the text that July 2010's sheet `WASDE Text`
  prints in place of the narrative. `parse.wasde_xml` exports `PAGES`, the printed pages 8 to 37
  that the tasks ask a month's file for, and `models` exports `UnitSource`, the type of
  `WasdeRecord.unit_source`.
  (https://github.com/xippios/sdk-usda-wasde/issues/93)
