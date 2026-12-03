- `get_data` takes `attribute`, compared by equality with each record's `attribute_label` after
  the download: `attribute="Ending Stocks"` keeps page 14's `  Ending Stocks` and the world
  pages' `Ending\r\nStocks` alike. The note of `get_data`'s cap over MCP names it with
  `usda_wasde_list_attributes`, which lists its values.
  (sdk-core ADR-0061, https://github.com/xippios/sdk-usda-wasde/issues/32)
