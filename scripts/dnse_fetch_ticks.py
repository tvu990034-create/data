#!/usr/bin/env python3
"""Fetch DNSE historical matched trades one day at a time.

Credentials are read only from environment variables:
  DNSE_API_KEY
  DNSE_API_SECRET

Nothing is sent to GitHub. Files are written under ignored staging/dnse/.
The API documents a maximum one-day query interval; historical retention for
2020 onward and availability of a VN30F1M alias are not guaranteed.
"""
from __future__ import annotations

import argparse
import base64
import csv
import gzip
import hashlib
import json
import os
import re
import time
import uuid
from datetime import date, datetime, time as dt_time, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

BASE_URL = "https://openapi.dnse.com.vn"
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
DATE_HEADER = os.getenv("DNSE_DATE_HEADER", "Date")
DEFAULT_API_VERSION = "2026-07-23"


def sign_request(api_key: str, api_secret: str, method: str, path: str) -> dict[str, str]:
    date_value = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S %z")
    nonce = uuid.uuid4().hex
    date_key = DATE_HEADER.lower()
    signing_string = (
        f"(request-target): {method.lower()} {path}\n"
        f"{date_key}: {date_value}\n"
        f"nonce: {nonce}"
    )
    digest = __import__("hmac").new(
        api_secret.encode("utf-8"),
        signing_string.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    encoded = quote(base64.b64encode(digest).decode("ascii"), safe="")
    signature = (
        f'Signature keyId="{api_key}",algorithm="hmac-sha256",'
        f'headers="(request-target) {date_key}",'
        f'signature="{encoded}",nonce="{nonce}"'
    )
    headers = {
        "x-api-key": api_key,
        DATE_HEADER: date_value,
        "X-Signature": signature,
        "version": os.getenv("DNSE_API_VERSION") or DEFAULT_API_VERSION,
        "Accept": "application/json",
    }
    return headers


def day_bounds(day: date) -> tuple[int, int]:
    start_local = datetime.combine(day, dt_time.min, tzinfo=TZ)
    start_ts = int(start_local.timestamp())
    return start_ts, start_ts + 86_399


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_one_day(
    session: requests.Session,
    api_key: str,
    api_secret: str,
    symbol: str,
    board_id: str,
    day: date,
    output_root: Path,
    limit: int,
    delay: float,
    force: bool,
) -> dict:
    safe_symbol = re.sub(r"[^A-Za-z0-9_.-]", "_", symbol)
    target_dir = output_root / str(day.year) / safe_symbol
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{day:%Y%m%d}.jsonl.gz"

    if target.exists() and not force:
        return {
            "date": day.isoformat(),
            "symbol": symbol,
            "status": "existing_skipped",
            "rows": "",
            "pages": "",
            "file": str(target),
            "bytes": target.stat().st_size,
            "sha256": sha256_file(target),
            "first_trade_time": "",
            "last_trade_time": "",
            "error": "",
        }

    start_ts, end_ts = day_bounds(day)
    if end_ts - start_ts > 86_399:
        raise AssertionError("DNSE trade-history request exceeds its one-day limit")

    url_path = f"/price/{quote(symbol, safe='')}/trades"
    url = BASE_URL + url_path
    token = None
    seen_tokens: set[str] = set()
    total_rows = 0
    pages = 0
    first_time = None
    last_time = None
    temp = target.with_suffix(".jsonl.gz.part")
    temp.unlink(missing_ok=True)

    try:
        with gzip.open(temp, "wt", encoding="utf-8", newline="") as out:
            while True:
                params = {
                    "boardId": board_id,
                    "from": start_ts,
                    "to": end_ts,
                    "limit": limit,
                }
                if token:
                    params["nextPageToken"] = token
                for attempt in range(5):
                    headers = sign_request(api_key, api_secret, "GET", url_path)
                    response = session.get(
                        url,
                        params=params,
                        headers=headers,
                        timeout=(15, 45),
                    )
                    if response.status_code == 429:
                        retry_after = float(response.headers.get("Retry-After", "2"))
                        time.sleep(max(retry_after, 1.0))
                        continue
                    if response.status_code in (500, 502, 503, 504) and attempt < 4:
                        time.sleep(min(2 ** attempt, 10))
                        continue
                    break
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict):
                    raise RuntimeError("DNSE returned a non-object JSON response")

                trades = payload.get("trades") or []
                if not isinstance(trades, list):
                    raise RuntimeError("DNSE response field 'trades' is not a list")

                # Preserve the raw page envelope exactly as returned by the API.
                out.write(response.text.replace("\n", " ") + "\n")
                pages += 1
                total_rows += len(trades)
                for trade in trades:
                    stamp = trade.get("time") if isinstance(trade, dict) else None
                    if stamp:
                        first_time = stamp if first_time is None or stamp < first_time else first_time
                        last_time = stamp if last_time is None or stamp > last_time else last_time

                next_token = payload.get("nextPageToken")
                if not next_token:
                    break
                next_token = str(next_token)
                if next_token in seen_tokens:
                    raise RuntimeError("DNSE repeated a nextPageToken; stopping pagination")
                seen_tokens.add(next_token)
                token = next_token
                time.sleep(delay)

        temp.replace(target)
        return {
            "date": day.isoformat(),
            "symbol": symbol,
            "status": "downloaded" if total_rows else "empty",
            "rows": total_rows,
            "pages": pages,
            "file": str(target),
            "bytes": target.stat().st_size,
            "sha256": sha256_file(target),
            "first_trade_time": first_time or "",
            "last_trade_time": last_time or "",
            "error": "",
        }
    except Exception as exc:
        temp.unlink(missing_ok=True)
        return {
            "date": day.isoformat(),
            "symbol": symbol,
            "status": "error",
            "rows": 0,
            "pages": pages,
            "file": "",
            "bytes": 0,
            "sha256": "",
            "first_trade_time": first_time or "",
            "last_trade_time": last_time or "",
            "error": f"{type(exc).__name__}: {exc}",
        }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch DNSE matched trades with a maximum one-day request interval."
    )
    parser.add_argument("--symbol", required=True, help="DNSE market symbol/contract code accepted by the trades endpoint")
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--end", required=True, type=date.fromisoformat, help="Inclusive end date")
    parser.add_argument("--board-id", default="G1")
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument("--delay", type=float, default=0.25, help="Delay between pages and days")
    parser.add_argument("--root", type=Path, default=Path("staging/dnse"))
    parser.add_argument("--include-weekends", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    api_key = os.getenv("DNSE_API_KEY")
    api_secret = os.getenv("DNSE_API_SECRET")
    if not api_key or not api_secret:
        parser.error("Set DNSE_API_KEY and DNSE_API_SECRET in the local environment first")
    if args.end < args.start:
        parser.error("--end must not be earlier than --start")
    if args.limit < 1 or args.limit > 10_000:
        parser.error("--limit must be between 1 and 10000")
    if args.delay < 0:
        parser.error("--delay must be non-negative")

    args.root.mkdir(parents=True, exist_ok=True)
    manifest_rows = []
    session = requests.Session()
    day = args.start
    total_days = 0
    while day <= args.end:
        if args.include_weekends or day.weekday() < 5:
            result = fetch_one_day(
                session=session,
                api_key=api_key,
                api_secret=api_secret,
                symbol=args.symbol,
                board_id=args.board_id,
                day=day,
                output_root=args.root,
                limit=args.limit,
                delay=args.delay,
                force=args.force,
            )
            manifest_rows.append(result)
            total_days += 1
            print(
                f"{day} {result['status']} rows={result['rows']} "
                f"pages={result['pages']} {result['error']}"
            )
            time.sleep(args.delay)
        day += timedelta(days=1)

    manifest = args.root / f"MANIFEST_DNSE_{re.sub(r'[^A-Za-z0-9_.-]', '_', args.symbol)}.csv"
    fieldnames = [
        "date", "symbol", "status", "rows", "pages", "file", "bytes",
        "sha256", "first_trade_time", "last_trade_time", "error",
    ]
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(manifest_rows)

    downloaded_rows = sum(
        int(row["rows"] or 0) for row in manifest_rows if row["status"] == "downloaded"
    )
    failed = sum(1 for row in manifest_rows if row["status"] == "error")
    print(
        f"Queried {total_days} weekdays; saved {downloaded_rows:,} trade rows; "
        f"failed days={failed}; manifest={manifest}"
    )
    print(
        "Important: a no-trade response can mean the queried symbol did not exist "
        "on that date or the API has no retained history. Validate actual contract "
        "symbols and exchange-session coverage before treating empty days as missing data."
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
