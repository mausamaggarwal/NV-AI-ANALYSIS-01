# NV Cardamom Market Intelligence - Step 5 v2 Mandi Demand Discovery Fetcher

This version improves the Step 5 domestic mandi fetcher.

## What changed vs v1
- v1 stopped too early when the API returned only 10 records despite requesting 1000.
- v2 scans multiple offsets and builds a commodity inventory.
- v2 searches locally for Cardamom/Elaichi variants across scanned records.
- v2 outputs clear proof if cardamom is absent from the current dataset.

## Run on Windows
Double-click:

`scripts/run_step5_mandi_demand.bat`

## Outputs
- `outputs/mandi_records_latest.csv` — cardamom/elaichi matching records only
- `outputs/mandi_commodity_inventory.csv` — discovered commodities and counts
- `outputs/mandi_broad_scan_sample.csv` — sample of broad scan records
- `outputs/mandi_fetch_attempts.csv` — all requests and record counts
- `outputs/mandi_summary.json`
- `outputs/mandi_report.md`
- `outputs/step5_errors.csv`

## Interpretation
If no cardamom records are parsed but the commodity inventory is populated, it means the data source is reachable but current daily mandi API does not expose cardamom records in scanned pages. In that case, this module should remain optional/secondary and auction + buyer data should remain the primary domestic signal.
