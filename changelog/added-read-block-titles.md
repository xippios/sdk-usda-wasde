- `parse.read_block_titles(path)` reads the block titles of pages 12 to 15 from a release's XLS,
  and `parse.parse_wasde_xml` takes them by keyword as `block_titles`. Without them its records
  of those pages take their commodity from the fixed table of the report's layout,
  `parse.wasde_xml.LAYOUT`. (sdk-core ADR-0060, https://github.com/xippios/sdk-usda-wasde/issues/57)
