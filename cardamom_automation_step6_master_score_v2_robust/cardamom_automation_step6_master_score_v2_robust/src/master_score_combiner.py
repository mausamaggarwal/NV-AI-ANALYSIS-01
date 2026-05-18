import csv
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, Tuple, List

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT.parent
OUT = ROOT / "outputs"
INP = ROOT / "inputs"
OUT.mkdir(exist_ok=True)
INP.mkdir(exist_ok=True)

SUMMARY_FILES = {
    "auction": "auction_summary_latest.json",
    "buyer": "buyer_demand_summary.json",
    "weather": "crop_weather_summary.json",
    "export": "export_demand_summary.json",
    "mandi": "mandi_summary.json",
}

WEIGHTS = {
    "auction": 45,
    "buyer": 15,
    "weather_market_support": 20,
    "export": 15,
    "mandi": 5,
}

EXCLUDE_DIR_NAMES = {
    ".venv", "venv", "env", "__pycache__", "node_modules", ".git", "AppData",
    "Microsoft", "Windows", "Program Files", "Program Files (x86)", "Python", "Python312",
    "Python313", "Python314", "site-packages", "downloads", "auction_pdfs"
}


def safe_float(value, default=50.0):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def search_roots() -> List[Path]:
    roots = [INP, ROOT, PARENT]
    home = Path.home()
    for name in ["Downloads", "Desktop", "Documents"]:
        p = home / name
        if p.exists():
            roots.append(p)
    # De-duplicate while preserving order.
    seen = set()
    unique = []
    for r in roots:
        try:
            rp = r.resolve()
        except Exception:
            continue
        if rp not in seen and rp.exists():
            seen.add(rp)
            unique.append(rp)
    return unique


def candidate_json_files(root: Path, filename: str, max_depth: int = 8) -> List[Path]:
    candidates = []
    root_depth = len(root.parts)
    for dirpath, dirnames, filenames in os.walk(root):
        dpath = Path(dirpath)
        depth = len(dpath.parts) - root_depth
        if depth > max_depth:
            dirnames[:] = []
            continue
        # Prune noisy/heavy folders.
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIR_NAMES and not d.startswith(".")]
        if filename in filenames:
            candidates.append(dpath / filename)
    return candidates


def find_latest_file(filename: str) -> Tuple[Optional[Path], List[str]]:
    all_candidates = []
    discovery_rows = []
    for root in search_roots():
        try:
            cands = candidate_json_files(root, filename)
            for p in cands:
                if "__MACOSX" in str(p):
                    continue
                all_candidates.append(p)
                try:
                    mtime = datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
                except Exception:
                    mtime = "unknown"
                discovery_rows.append(f"{filename},{root},{p},{mtime}")
        except Exception as exc:
            discovery_rows.append(f"{filename},{root},SEARCH_ERROR:{exc},")
    if not all_candidates:
        return None, discovery_rows
    return max(all_candidates, key=lambda p: p.stat().st_mtime), discovery_rows


def load_json(path: Optional[Path]) -> Tuple[Dict[str, Any], str]:
    if not path:
        return {}, "missing"
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f), str(path)
    except Exception as exc:
        return {"_error": str(exc)}, str(path)


def get_first(data: Dict[str, Any], keys: List[str], default=None):
    for k in keys:
        if k in data:
            return data[k]
    return default


def trend_label(score: float) -> str:
    if score >= 75:
        return "Strong Uptrend"
    if score >= 60:
        return "Mild Uptrend"
    if score >= 45:
        return "Stable / Wait"
    if score >= 30:
        return "Mild Downtrend"
    return "Strong Downtrend"


def confidence_label(available_count: int, missing_count: int) -> str:
    if missing_count == 0 and available_count >= 5:
        return "High"
    if available_count >= 3:
        return "Medium"
    return "Low"


def score_driver(name: str, score: float) -> str:
    if score >= 70:
        return f"{name}: supportive / bullish"
    if score >= 55:
        return f"{name}: mildly supportive"
    if score >= 45:
        return f"{name}: neutral"
    if score >= 30:
        return f"{name}: mildly negative"
    return f"{name}: negative"


def recommendation(score: float) -> str:
    if score >= 75:
        return "Market firm. Buy selectively on dips and hold premium grades; avoid panic selling."
    if score >= 60:
        return "Mild firm view. Use staggered buying, hold good-quality stock, and watch next auction arrivals."
    if score >= 45:
        return "Wait-and-watch. Avoid aggressive buying unless auction sold percentage and buyer demand strengthen."
    if score >= 30:
        return "Caution. Reduce aggressive buying; sell partial stock if arrivals rise or buyer demand weakens."
    return "Bearish. Avoid fresh bulk buying until price, sold percentage, or buyer strength improves."


def main():
    errors = []
    sources = {}
    raw = {}
    discovery_log = ["expected_filename,search_root,candidate_path,modified_at"]

    for module, filename in SUMMARY_FILES.items():
        path, rows = find_latest_file(filename)
        discovery_log.extend(rows)
        data, source = load_json(path)
        sources[module] = source
        raw[module] = data
        if source == "missing":
            errors.append({"module": module, "issue": f"Missing {filename}; using neutral 50 score. Put this file in the inputs folder or keep Step 1-5 folders under the same parent folder."})
        elif data.get("_error"):
            errors.append({"module": module, "issue": data.get("_error")})

    (OUT / "source_discovery_log.csv").write_text("\n".join(discovery_log), encoding="utf-8")

    auction_score = safe_float(get_first(raw["auction"], ["auction_signal_score", "auction_score", "score"], 50))
    buyer_score = safe_float(get_first(raw["buyer"], ["buyer_demand_score", "score"], 50))
    weather_health_score = safe_float(get_first(raw["weather"], ["overall_crop_weather_score", "crop_weather_score", "weather_score", "score"], 50))
    weather_market_support_score = round(100 - weather_health_score, 2)
    export_score = safe_float(get_first(raw["export"], ["export_demand_score", "score"], 50))
    mandi_score = safe_float(get_first(raw["mandi"], ["domestic_mandi_score", "mandi_score", "score"], 50))

    weighted = round((
        auction_score * WEIGHTS["auction"]
        + buyer_score * WEIGHTS["buyer"]
        + weather_market_support_score * WEIGHTS["weather_market_support"]
        + export_score * WEIGHTS["export"]
        + mandi_score * WEIGHTS["mandi"]
    ) / 100, 2)

    missing_count = sum(1 for v in sources.values() if v == "missing")
    available_count = len(sources) - missing_count
    confidence = confidence_label(available_count, missing_count)
    view = trend_label(weighted)

    module_rows = [
        {"module": "Auction Price + Arrivals + Sold %", "source_file": sources["auction"], "raw_score": auction_score, "market_score_used": auction_score, "weight_percent": WEIGHTS["auction"]},
        {"module": "Buyer Strength", "source_file": sources["buyer"], "raw_score": buyer_score, "market_score_used": buyer_score, "weight_percent": WEIGHTS["buyer"]},
        {"module": "Village Weather / Crop Risk", "source_file": sources["weather"], "raw_score": weather_health_score, "market_score_used": weather_market_support_score, "weight_percent": WEIGHTS["weather_market_support"]},
        {"module": "Government Export Demand", "source_file": sources["export"], "raw_score": export_score, "market_score_used": export_score, "weight_percent": WEIGHTS["export"]},
        {"module": "Domestic Mandi Demand", "source_file": sources["mandi"], "raw_score": mandi_score, "market_score_used": mandi_score, "weight_percent": WEIGHTS["mandi"]},
    ]

    with (OUT / "module_score_breakdown.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(module_rows[0].keys()))
        writer.writeheader()
        writer.writerows(module_rows)

    driver_rows = [
        {"driver": "Auction", "score": auction_score, "interpretation": score_driver("Auction", auction_score)},
        {"driver": "Buyer", "score": buyer_score, "interpretation": score_driver("Buyer", buyer_score)},
        {"driver": "Crop-weather price support", "score": weather_market_support_score, "interpretation": score_driver("Crop-weather price support", weather_market_support_score)},
        {"driver": "Export", "score": export_score, "interpretation": score_driver("Export", export_score)},
        {"driver": "Domestic mandi", "score": mandi_score, "interpretation": score_driver("Domestic mandi", mandi_score)},
    ]
    with (OUT / "trend_driver_table.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(driver_rows[0].keys()))
        writer.writeheader()
        writer.writerows(driver_rows)

    with (OUT / "step6_errors.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["module", "issue"])
        writer.writeheader()
        writer.writerows(errors)

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "master_market_score": weighted,
        "master_market_view": view,
        "confidence": confidence,
        "recommended_action": recommendation(weighted),
        "module_weights": WEIGHTS,
        "scores_used": {
            "auction_score": auction_score,
            "buyer_demand_score": buyer_score,
            "weather_health_score_raw": weather_health_score,
            "weather_market_support_score_used": weather_market_support_score,
            "export_demand_score": export_score,
            "domestic_mandi_score": mandi_score,
        },
        "source_files_used": sources,
        "notes": [
            "Auction score is weighted highest because it captures actual price, arrivals and sold percentage.",
            "Weather/crop score is inverted for market direction because crop stress can support prices.",
            "Export is treated as a slower monthly macro-demand signal.",
            "Domestic mandi is kept low weight because small cardamom auction data is more reliable for short-term trading.",
            "If all scores show 50, Step 6 did not find Step 1-5 JSON outputs. Check source_discovery_log.csv and copy JSON files into the inputs folder."
        ]
    }

    with (OUT / "master_market_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    report = []
    report.append("# NV Cardamom Market Intelligence - Master Daily Report")
    report.append("")
    report.append(f"Generated at: {summary['generated_at']}")
    report.append("")
    report.append(f"## Market Direction: {view}")
    report.append(f"Master Market Score: **{weighted}/100**")
    report.append(f"Confidence: **{confidence}**")
    report.append("")
    report.append("## Recommended Action")
    report.append(recommendation(weighted))
    report.append("")
    report.append("## Module Score Breakdown")
    report.append("| Module | Raw Score | Market Score Used | Weight |")
    report.append("|---|---:|---:|---:|")
    for r in module_rows:
        report.append(f"| {r['module']} | {r['raw_score']} | {r['market_score_used']} | {r['weight_percent']}% |")
    report.append("")
    report.append("## Key Drivers")
    for d in driver_rows:
        report.append(f"- {d['interpretation']}")
    report.append("")
    report.append("## Source Files Used")
    for module, source in sources.items():
        report.append(f"- {module}: `{source}`")
    report.append("")
    if errors:
        report.append("## Warnings")
        for e in errors:
            report.append(f"- {e['module']}: {e['issue']}")
        report.append("")
    report.append("## Interpretation Logic")
    report.append("Auction and buyer data are the strongest short-term demand signals. Weather/crop risk is converted into price-support logic because crop stress can support prices. Export data is macro and lagged. Domestic mandi is useful as a secondary reference only.")

    (OUT / "master_daily_report.md").write_text("\n".join(report), encoding="utf-8")


if __name__ == "__main__":
    main()
