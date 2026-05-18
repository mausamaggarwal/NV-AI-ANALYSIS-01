# Step 5 Domestic Mandi Demand Report v2

Generated at: 2026-05-14T17:36:12

Domestic Mandi Score: **65/100**
View: **Domestic Mandi Data Parsed with Priority Markets**

## Result

- Records parsed: **1**
- Broad records scanned: **420**
- Unique commodities discovered: **110**
- Latest arrival date: **14/05/2026**
- Markets found: **1**
- States found: **1**
- Priority market records: **1**
- Avg modal price: **260000.0**
- Latest avg modal price: **260000.0**
- Modal price range: **260000.0 to 260000.0**

## Finding

Cardamom/elaichi-like records were found in the mandi API.

## Interpretation

Domestic mandi data is useful as a secondary demand signal. For small cardamom, auction price, sold percentage, buyer concentration and crop-weather risk should remain the primary short-term market drivers.

If this module cannot locate cardamom records after broad discovery, the master score should keep this module at **neutral 50/100** instead of forcing a false bullish/bearish signal.

## Files to Review

- `mandi_commodity_inventory.csv` shows all commodity names discovered from the current API scan.
- `mandi_broad_scan_sample.csv` shows the raw mandi records scanned.
- `mandi_records_latest.csv` shows only cardamom/elaichi matching records, if any.

## Source

- https://www.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi
- API resource ID: 9ef84268-d588-465a-a308-a864a43d0070
