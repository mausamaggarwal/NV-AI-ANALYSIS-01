#!/usr/bin/env python3
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import urlencode

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
OUT.mkdir(parents=True, exist_ok=True)
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SRC = CONFIG["source"]
API_BASE = SRC["api_base"]
API_KEY = SRC.get("default_api_key", "")
TIMEOUT = int(CONFIG.get("request_timeout_seconds", 20))
LIMIT = int(CONFIG.get("page_limit", 100))
MAX_FILTERED_PAGES = int(CONFIG.get("max_filtered_pages", 20))
MAX_BROAD_PAGES = int(CONFIG.get("max_broad_pages", 250))
TERMS = CONFIG.get("commodity_search_terms", ["Cardamoms", "Cardamom"])
PRIORITY_MARKETS = [m.upper() for m in CONFIG.get("priority_markets", [])]

HEADERS = {"User-Agent": "NV-Cardamom-Market-Intelligence/1.0"}


def now_iso() -> str:
    return dt.datetime.now().replace(microsecond=0).isoformat()


def write_csv(path: Path, rows: List[Dict[str, Any]], fieldnames: List[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def norm_key(k: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(k).strip().lower()).strip("_")


def normalize_record(r: Dict[str, Any]) -> Dict[str, Any]:
    nr = {norm_key(k): v for k, v in r.items()}
    aliases = {
        "state": ["state", "state_name"],
        "district": ["district", "district_name"],
        "market": ["market", "market_name", "mandi", "market_center"],
        "commodity": ["commodity", "commodity_name"],
        "variety": ["variety", "variety_name"],
        "grade": ["grade", "grade_name"],
        "arrival_date": ["arrival_date", "arrival_date_", "arrival_dt", "date", "price_date"],
        "min_price": ["min_price", "minimum_price", "min_x0020_price", "minimum_x0020_price"],
        "max_price": ["max_price", "maximum_price", "max_x0020_price", "maximum_x0020_price"],
        "modal_price": ["modal_price", "modal_x0020_price", "modal"],
    }
    out: Dict[str, Any] = {}
    for out_key, keys in aliases.items():
        out[out_key] = ""
        for k in keys:
            if k in nr and nr[k] not in (None, ""):
                out[out_key] = nr[k]
                break
    out["raw_json"] = json.dumps(r, ensure_ascii=False)
    return out


def to_float(x: Any) -> float:
    try:
        return float(str(x).replace(",", "").strip())
    except Exception:
        return 0.0


def fetch_page(params: Dict[str, Any]) -> Tuple[int, Dict[str, Any], str]:
    url = API_BASE + "?" + urlencode(params, doseq=True)
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    try:
        data = resp.json()
    except Exception:
        data = {"raw_text": resp.text[:2000]}
    return resp.status_code, data, url


def get_total(data: Dict[str, Any]) -> int:
    for key in ["total", "count", "total_records", "recordsTotal"]:
        try:
            if key in data:
                return int(str(data[key]).replace(",", ""))
        except Exception:
            pass
    return 0


def is_cardamom_like(nr: Dict[str, Any], terms: List[str]) -> bool:
    hay = " ".join([
        str(nr.get("commodity", "")),
        str(nr.get("variety", "")),
        str(nr.get("grade", "")),
        str(nr.get("market", "")),
        str(nr.get("raw_json", "")),
    ]).upper()
    needles = [t.upper() for t in terms] + ["CARDAMOM", "CARDAMOMS", "ELAICHI", "ELACHI", "ILACHI", "ILAYCHI"]
    return any(n in hay for n in needles)


def run() -> None:
    print("Starting Step 5 v2 mandi demand discovery fetcher...", flush=True)
    attempts: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    all_records: List[Dict[str, Any]] = []
    broad_records: List[Dict[str, Any]] = []

    # 1) Exact filtered requests.
    for term in TERMS:
        for filter_field in ["commodity", "Commodity", "commodity_name", "Commodity Name"]:
            offset = 0
            for page in range(MAX_FILTERED_PAGES):
                params = {
                    "api-key": API_KEY,
                    "format": "json",
                    "limit": LIMIT,
                    "offset": offset,
                    f"filters[{filter_field}]": term,
                }
                try:
                    status, data, url = fetch_page(params)
                    records = data.get("records", []) if isinstance(data, dict) else []
                    total = get_total(data) if isinstance(data, dict) else 0
                    attempts.append({
                        "attempt_type": "filtered_commodity",
                        "filter_field": filter_field,
                        "term": term,
                        "offset": offset,
                        "status_code": status,
                        "records_returned": len(records),
                        "reported_total": total,
                        "url": url,
                    })
                    print(f"FILTER {term} / {filter_field} / offset {offset}: HTTP {status}, records {len(records)}, total {total}", flush=True)
                    for rec in records:
                        nr = normalize_record(rec)
                        if is_cardamom_like(nr, TERMS):
                            all_records.append(nr)
                    if not records:
                        break
                    # If total is known and we've reached it, stop. Otherwise keep moving by actual records returned.
                    offset += len(records)
                    if total and offset >= total:
                        break
                except Exception as e:
                    errors.append({"attempt_type": "filtered_commodity", "term": term, "offset": offset, "error": repr(e)})
                    break

    # 2) Broad discovery scan to identify commodity spellings and find Cardamom if the filtered API does not work.
    offset = 0
    seen_page_keys = set()
    for page in range(MAX_BROAD_PAGES):
        params = {"api-key": API_KEY, "format": "json", "limit": LIMIT, "offset": offset}
        try:
            status, data, url = fetch_page(params)
            records = data.get("records", []) if isinstance(data, dict) else []
            total = get_total(data) if isinstance(data, dict) else 0
            attempts.append({
                "attempt_type": "broad_discovery_scan",
                "filter_field": "",
                "term": "",
                "offset": offset,
                "status_code": status,
                "records_returned": len(records),
                "reported_total": total,
                "url": url,
            })
            print(f"BROAD offset {offset}: HTTP {status}, records {len(records)}, total {total}", flush=True)
            if not records:
                break
            # avoid infinite loop if API ignores offset
            page_key = json.dumps(records[0], sort_keys=True, ensure_ascii=False)[:300]
            if page_key in seen_page_keys:
                print("Detected repeated page; stopping broad scan to avoid loop.", flush=True)
                break
            seen_page_keys.add(page_key)
            for rec in records:
                nr = normalize_record(rec)
                broad_records.append(nr)
                if is_cardamom_like(nr, TERMS):
                    all_records.append(nr)
            offset += len(records)
            if total and offset >= total:
                break
        except Exception as e:
            errors.append({"attempt_type": "broad_discovery_scan", "term": "", "offset": offset, "error": repr(e)})
            break

    # Deduplicate cardamom records.
    seen = set()
    records: List[Dict[str, Any]] = []
    for r in all_records:
        key = (r.get("state"), r.get("district"), r.get("market"), r.get("commodity"), r.get("variety"), r.get("grade"), r.get("arrival_date"), r.get("modal_price"))
        if key not in seen:
            seen.add(key)
            records.append(r)

    # Commodity inventory from broad scan.
    commodity_counter: Counter = Counter()
    for r in broad_records:
        c = str(r.get("commodity", "")).strip()
        if c:
            commodity_counter[c] += 1
    inventory = [{"commodity": c, "records_seen": n} for c, n in commodity_counter.most_common()]

    prices = [to_float(r.get("modal_price")) for r in records if to_float(r.get("modal_price")) > 0]
    latest_dates = sorted(set(str(r.get("arrival_date", "")) for r in records if r.get("arrival_date")), reverse=True)
    latest_date = latest_dates[0] if latest_dates else ""
    latest_records = [r for r in records if str(r.get("arrival_date", "")) == latest_date] if latest_date else records
    latest_prices = [to_float(r.get("modal_price")) for r in latest_records if to_float(r.get("modal_price")) > 0]

    priority_records = []
    for r in records:
        combined = " ".join([str(r.get("state", "")), str(r.get("district", "")), str(r.get("market", ""))]).upper()
        if any(m in combined for m in PRIORITY_MARKETS):
            priority_records.append(r)

    avg_modal = round(sum(prices) / len(prices), 2) if prices else 0
    latest_avg_modal = round(sum(latest_prices) / len(latest_prices), 2) if latest_prices else 0
    min_modal = min(prices) if prices else 0
    max_modal = max(prices) if prices else 0

    score = 50
    view = "Neutral / No Cardamom Mandi Data Parsed"
    finding = "No cardamom/elaichi records were found in the scanned current mandi API pages."
    if records:
        score = 60
        view = "Domestic Mandi Data Parsed"
        finding = "Cardamom/elaichi-like records were found in the mandi API."
        if priority_records:
            score = 65
            view = "Domestic Mandi Data Parsed with Priority Markets"

    summary = {
        "generated_at": now_iso(),
        "source_name": SRC["name"],
        "resource_id": SRC["resource_id"],
        "records_parsed": len(records),
        "broad_records_scanned": len(broad_records),
        "unique_commodities_seen": len(inventory),
        "latest_arrival_date": latest_date,
        "markets_count": len(set(r.get("market", "") for r in records if r.get("market"))),
        "states_count": len(set(r.get("state", "") for r in records if r.get("state"))),
        "priority_market_records": len(priority_records),
        "avg_modal_price": avg_modal,
        "latest_avg_modal_price": latest_avg_modal,
        "min_modal_price": min_modal,
        "max_modal_price": max_modal,
        "domestic_mandi_score": score,
        "domestic_mandi_view": view,
        "finding": finding,
        "notes": [
            "Use this as a domestic demand/price reference, not as the only trading trigger.",
            "Auction price and buyer strength remain more important for small cardamom short-term trend.",
            "If no records are parsed but broad_records_scanned is high, it means this current data.gov.in resource is not exposing cardamom data in the scanned pages."
        ]
    }

    fields = ["state", "district", "market", "commodity", "variety", "grade", "arrival_date", "min_price", "max_price", "modal_price", "raw_json"]
    write_csv(OUT / "mandi_records_latest.csv", records, fields)
    write_csv(OUT / "mandi_broad_scan_sample.csv", broad_records[:500], fields)
    write_csv(OUT / "mandi_commodity_inventory.csv", inventory, ["commodity", "records_seen"])
    write_csv(OUT / "mandi_fetch_attempts.csv", attempts, ["attempt_type", "filter_field", "term", "offset", "status_code", "records_returned", "reported_total", "url"])
    write_csv(OUT / "step5_errors.csv", errors, ["attempt_type", "term", "offset", "error"])
    (OUT / "mandi_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    report = f"""# Step 5 Domestic Mandi Demand Report v2\n\nGenerated at: {summary['generated_at']}\n\nDomestic Mandi Score: **{score}/100**\nView: **{view}**\n\n## Result\n\n- Records parsed: **{len(records)}**\n- Broad records scanned: **{len(broad_records)}**\n- Unique commodities discovered: **{len(inventory)}**\n- Latest arrival date: **{latest_date or 'Not detected'}**\n- Markets found: **{summary['markets_count']}**\n- States found: **{summary['states_count']}**\n- Priority market records: **{len(priority_records)}**\n- Avg modal price: **{avg_modal}**\n- Latest avg modal price: **{latest_avg_modal}**\n- Modal price range: **{min_modal} to {max_modal}**\n\n## Finding\n\n{finding}\n\n## Interpretation\n\nDomestic mandi data is useful as a secondary demand signal. For small cardamom, auction price, sold percentage, buyer concentration and crop-weather risk should remain the primary short-term market drivers.\n\nIf this module cannot locate cardamom records after broad discovery, the master score should keep this module at **neutral 50/100** instead of forcing a false bullish/bearish signal.\n\n## Files to Review\n\n- `mandi_commodity_inventory.csv` shows all commodity names discovered from the current API scan.\n- `mandi_broad_scan_sample.csv` shows the raw mandi records scanned.\n- `mandi_records_latest.csv` shows only cardamom/elaichi matching records, if any.\n\n## Source\n\n- {SRC['resource_page']}\n- API resource ID: {SRC['resource_id']}\n"""
    (OUT / "mandi_report.md").write_text(report, encoding="utf-8")
    print("Step 5 v2 complete.", flush=True)
    print(f"Cardamom records parsed: {len(records)}", flush=True)
    print(f"Broad records scanned: {len(broad_records)}", flush=True)
    print(f"Unique commodities discovered: {len(inventory)}", flush=True)


if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        (OUT / "step5_fatal_error.txt").write_text(repr(e), encoding="utf-8")
        print(f"FATAL ERROR: {e!r}", file=sys.stderr)
        raise
