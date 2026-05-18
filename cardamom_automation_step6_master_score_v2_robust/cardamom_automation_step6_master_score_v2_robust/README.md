# NV Cardamom Market Intelligence - Step 6 Master Score Combiner v2 Robust

This version combines Step 1-5 outputs and is more flexible than v1.

It searches for these JSON files:

- `auction_summary_latest.json`
- `buyer_demand_summary.json`
- `crop_weather_summary.json`
- `export_demand_summary.json`
- `mandi_summary.json`

## Best folder setup

Keep all folders under one parent folder like this:

```text
NV_Cardamom_Tool/
  cardamom_automation_starter_step1_universal_windows/
  cardamom_automation_step2_buyer_parser_v2/
  cardamom_automation_step3_village_weather_10day/
  cardamom_automation_step4_export_demand_v4_fast_debug/
  cardamom_automation_step5_mandi_demand_v2_discovery/
  cardamom_automation_step6_master_score_v2_robust/
```

Then run:

```text
scripts/run_step6_master_score.bat
```

## Manual fallback

If Step 6 still shows all 50 scores, copy the 5 JSON files listed above into this folder:

```text
cardamom_automation_step6_master_score_v2_robust/inputs/
```

Then rerun the BAT file.

## Output files

- `outputs/master_market_summary.json`
- `outputs/master_daily_report.md`
- `outputs/module_score_breakdown.csv`
- `outputs/trend_driver_table.csv`
- `outputs/source_discovery_log.csv`
- `outputs/step6_errors.csv`

`source_discovery_log.csv` shows exactly where Step 6 searched and which candidate files it found.
