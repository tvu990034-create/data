#!/usr/bin/env python3
"""List DNSE derivative contract symbols, dates and symbol types.

Reads credentials from DNSE_API_KEY and DNSE_API_SECRET. This helps determine
whether the API exposes expired VN30F contracts before querying historical
trades. It does not assume VN30F1M is an accepted trade-history symbol.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

from dnse_fetch_ticks import BASE_URL, sign_request


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("staging/dnse"))
    parser.add_argument("--market-id", default="DVX")
    parser.add_argument("--security-group-id", default="FU")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--delay", type=float, default=0.25)
    args = parser.parse_args()

    api_key = os.getenv("DNSE_API_KEY")
    api_secret = os.getenv("DNSE_API_SECRET")
    if not api_key or not api_secret:
        parser.error("Set DNSE_API_KEY and DNSE_API_SECRET locally first")
    if not 1 <= args.limit <= 1000:
        parser.error("--limit must be between 1 and 1000")

    path = "/market/instruments"
    session = requests.Session()
    all_rows = []
    page = 1
    while True:
        params = {
            "marketId": args.market_id,
            "securityGroupId": args.security_group_id,
            "limit": args.limit,
            "page": page,
        }
        response = session.get(
            BASE_URL + path,
            params=params,
            headers=sign_request(api_key, api_secret, "GET", path),
            timeout=(15, 45),
        )
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("data") or []
        if not isinstance(rows, list):
            raise RuntimeError("DNSE instruments response has no data array")
        all_rows.extend(row for row in rows if isinstance(row, dict))

        total = int(payload.get("total") or 0)
        page_size = int(payload.get("pageSize") or args.limit)
        if not rows or (total and len(all_rows) >= total) or len(rows) < page_size:
            break
        page += 1
        time.sleep(args.delay)

    vn30f = [
        row for row in all_rows
        if str(row.get("symbolType") or "").upper().startswith("VN30F")
        or str(row.get("symbol") or "").upper().startswith("VN30F")
    ]
    vn30f.sort(key=lambda row: (
        str(row.get("listedDate") or ""),
        str(row.get("symbol") or ""),
    ))

    args.root.mkdir(parents=True, exist_ok=True)
    raw_path = args.root / "dnse_instruments_DVX_FU.json"
    raw_path.write_text(
        json.dumps({"pages": page, "total_rows": len(all_rows), "data": all_rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    filtered_path = args.root / "dnse_vn30f_contracts.json"
    filtered_path.write_text(
        json.dumps(vn30f, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Rows returned: {len(all_rows):,}; VN30F candidates: {len(vn30f):,}")
    for row in vn30f:
        print(json.dumps({
            "symbol": row.get("symbol"),
            "symbolType": row.get("symbolType"),
            "listedDate": row.get("listedDate"),
            "delistedDate": row.get("delistedDate") or row.get("expiryDate"),
            "marketId": row.get("marketId"),
        }, ensure_ascii=False))
    print(f"Raw response: {raw_path}")
    print(f"VN30F contract candidates: {filtered_path}")
    print(
        "If the API returns only currently listed contracts, expired historical "
        "contract codes must be obtained from another source."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
