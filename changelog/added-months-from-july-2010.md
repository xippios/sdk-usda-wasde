- `get_data`, `list_tables`, `list_commodities` and `list_regions` answer the months from July
  2010 to July 2015, all 30 pages, which 0.3.0 refused with `ValidationError` after the
  download. Twelve of these months were read whole, and a file of yet another form, or one that
  lacks a page, is still refused whole, since the tasks ask `parse_wasde_xml` for pages 8 to 37
  by its new `pages`. On the reliability pages 35 to 37 the files from July 2010 to April 2011
  at least print `average_percent`, `average_difference`, `max_below` and `max_above` in place
  of the first five of today's statistics.
  (https://github.com/xippios/sdk-usda-wasde/issues/19)
