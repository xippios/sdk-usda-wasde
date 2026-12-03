- `get_data`'s records of the U.S. pages, 11 to 17 and 31 to 34, carry the unit that the same
  release's XLS prints over each value, with `unit_source`, a new field, `"xls"`, where 0.3.0
  left `unit` empty, since the XML states none for a row; page 32's `Million Pounds /4` brings
  the note of its mark among the record's footnotes. A row whose label prints a unit of its
  own, a price, a ratio or a per-capita figure, keeps `unit` empty, as does every row of a page
  whose XLS cannot be read or does not print its values as its XML does, and a note says so.
  A call that keeps a record of those pages reads the XLS, within the 27 requests that its
  description states.
  (sdk-core ADR-0060; https://github.com/xippios/sdk-usda-wasde/issues/17)
