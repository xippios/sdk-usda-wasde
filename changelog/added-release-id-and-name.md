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
