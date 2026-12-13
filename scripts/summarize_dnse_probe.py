#!/usr/bin/env python3
"""Summarize a bounded DNSE historical-trades probe without copying trade rows."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("staging/dnse"))
    args = parser.parse_args()

    manifests = sorted(args.root.glob("MANIFEST_DNSE_*.csv"))
    contracts_path = args.root / "dnse_vn30f_contracts.json"
    contracts = []
    if contracts_path.exists():
        try:
            contracts = json.loads(contracts_path.read_text(encoding="utf-8"))
        except Exception:
            contracts = []

    probes = []
    for path in manifests:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                probes.append({
                    "date": row.get("date"),
                    "symbol": row.get("symbol"),
                    "status": row.get("status"),
                    "rows": int(row.get("rows") or 0),
                    "pages": int(row.get("pages") or 0),
                    "first_trade_time": row.get("first_trade_time") or None,
                    "last_trade_time": row.get("last_trade_time") or None,
                    "error": row.get("error") or None,
                    "manifest": path.name,
                })

    summary = {
        "probe_type": "DNSE historical matched trades (bounded sample only)",
        "source_docs": "https://developers.dnse.com.vn/docs/dnse/get-history-trades/",
        "credentials_present": bool(probes or contracts),
        "probe_count": len(probes),
        "status_counts": {},
        "rows_by_symbol": {},
        "probes": probes,
        "instrument_count": len(contracts),
        "vn30f_instruments": [
            {
                "symbol": row.get("symbol"),
                "symbolType": row.get("symbolType"),
                "listedDate": row.get("listedDate"),
                "delistedDate": row.get("delistedDate") or row.get("expiryDate"),
            }
            for row in contracts
        ],
        "retention_conclusion": "inconclusive",
        "notes": [
            "A successful current-date probe does not prove old data retention.",
            "An empty date can mean no session, wrong/expired symbol, or no provider retention.",
            "No full 2020-2026 backfill was run by this bounded probe.",
            "Raw response pages remain in ignored staging/dnse/; only this metadata summary is suitable for an artifact."
        ],
    }
    for probe in probes:
        status = probe["status"] or "unknown"
        summary["status_counts"][status] = summary["status_counts"].get(status, 0) + 1
        symbol = probe["symbol"] or "unknown"
        item = summary["rows_by_symbol"].setdefault(symbol, {"probes": 0, "rows": 0})
        item["probes"] += 1
        item["rows"] += probe["rows"]

    successful = [p for p in probes if p["status"] == "downloaded" and p["rows"] > 0]
    years_with_data = sorted({(p["date"] or "")[:4] for p in successful})
    if any((p["date"] or "").startswith("2020") for p in successful):
        summary["retention_conclusion"] = "2020 data confirmed for at least one probed contract-day"
    elif successful:
        summary["retention_conclusion"] = (
            "trade data returned for selected days, but 2020 retention remains unconfirmed"
        )
    summary["years_with_nonempty_probes"] = years_with_data

    args.root.mkdir(parents=True, exist_ok=True)
    out = args.root / "DNSE_PROBE_SUMMARY.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
