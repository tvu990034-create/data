"""Probe/download DNSE market-index history (e.g. the VN30 spot index).

The derivatives market-index endpoint returns index snapshots, not trades —
there is no Volume/MarketOrderType. This script fetches raw pages into
gitignored staging and prints granularity stats so we can decide whether
the resolution supports 1-second modelling.

Usage:
    DNSE_API_KEY=... DNSE_API_SECRET=... python scripts/dnse_fetch_index.py \
        --index-name VN30 --start 2026-12-15 --end 2026-12-15
"""

import argparse
import gzip
import json
import os
import time
from datetime import date, datetime, timedelta, timezone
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


def sign_request(api_key: str, api_secret: str, method: str, path: str) -> dict:
    import base64
    import hashlib
    import hmac
    import uuid

    date_value = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S %z")
    nonce = uuid.uuid4().hex
    date_key = DATE_HEADER.lower()
    signing_string = (
        f"(request-target): {method.lower()} {path}\n"
        f"{date_key}: {date_value}\n"
        f"nonce: {nonce}"
    )
    digest = hmac.new(
        api_secret.encode(), signing_string.encode(), hashlib.sha256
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
        "version": os.getenv("DNSE_API_VERSION", "2026-07-23"),
        "Accept": "application/json",
    }
    return headers


def day_epoch_range(day: date) -> tuple[int, int]:
    start = datetime.combine(day, datetime.min.time(), tzinfo=TZ)
    end = start + timedelta(days=1) - timedelta(seconds=1)
    return int(start.timestamp()), int(end.timestamp())


def fetch_range(session, api_key, api_secret, index_name, start_ts, end_ts,
                limit, delay, out) -> tuple[int, int]:
    url_path = f"/price/{quote(index_name, safe='')}/market-index"
    url = BASE_URL + url_path
    token, seen, rows, pages = None, set(), 0, 0
    while True:
        params = {"from": start_ts, "to": end_ts, "limit": limit}
        if token:
            params["nextPageToken"] = token
        headers = sign_request(api_key, api_secret, "GET", url_path)
        resp = session.get(url, params=params, headers=headers, timeout=(15, 45))
        if resp.status_code == 429:
            time.sleep(max(float(resp.headers.get("Retry-After", "2")), 1.0))
            continue
        resp.raise_for_status()
        payload = resp.json()
        batch = payload.get("marketIndex") or payload.get("data") or payload.get("indexes") or []
        if not isinstance(batch, list):
            batch = []
        out.write(resp.text.replace("\n", " ") + "\n")
        pages += 1
        rows += len(batch)
        nxt = payload.get("nextPageToken")
        if not nxt:
            break
        nxt = str(nxt)
        if nxt in seen:
            raise RuntimeError("repeated nextPageToken")
        seen.add(nxt)
        token = nxt
        time.sleep(delay)
    return rows, pages


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index-name", default="VN30")
    p.add_argument("--start", required=True, type=date.fromisoformat)
    p.add_argument("--end", required=True, type=date.fromisoformat)
    p.add_argument("--limit", type=int, default=1000)
    p.add_argument("--delay", type=float, default=0.3)
    p.add_argument("--root", type=Path, default=Path("staging/dnse_index"))
    args = p.parse_args()

    api_key = os.getenv("DNSE_API_KEY")
    api_secret = os.getenv("DNSE_API_SECRET")
    if not api_key or not api_secret:
        p.error("Set DNSE_API_KEY and DNSE_API_SECRET")

    session = requests.Session()
    day = args.start
    while day <= args.end:
        if day.weekday() >= 5:
            day += timedelta(days=1)
            continue
        target_dir = args.root / str(day.year) / args.index_name
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{day:%Y%m%d}.jsonl.gz"
        start_ts, end_ts = day_epoch_range(day)
        rows = pages = 0
        try:
            with gzip.open(target, "wt", encoding="utf-8") as out:
                rows, pages = fetch_range(
                    session, api_key, api_secret, args.index_name,
                    start_ts, end_ts, args.limit, args.delay, out)
            print(f"{day}: rows={rows} pages={pages} -> {target}")
        except Exception as exc:
            target.unlink(missing_ok=True)
            print(f"{day}: ERROR {exc}")
        day += timedelta(days=1)
        time.sleep(args.delay)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
