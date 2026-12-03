- `get_data`'s records of pages 11 to 17 and 31 to 34, those of the United States, carry the
  unit that the same release's XLS prints over each value, with a new field, `unit_source`,
  `"xls"`, where 0.3.0 left `unit` empty. A row whose label prints a unit of its own, a price,
  a ratio or a per-capita figure, keeps `unit` empty, as does every row of a page whose XLS
  cannot be read or does not print its values as its XML does, and a note says so. Page 32's
  `Million Pounds /4` brings the note of its mark among the record's footnotes, and a call that
  keeps a record of those pages reads the XLS within the 27 requests that its description
  states.
  (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/17)
