#!/usr/bin/env python3
"""Fetch XNO VN30F1M continuous-alias OHLCV bars and partition by year.

This is 1m/5m bar data, NOT trade-by-trade tick data or individual contracts.
XNO requires a separate API key. It is read only from XNO_API_KEY and never
written to disk or printed.

Example:
  export XNO_API_KEY="..."
  python scripts/fetch_xno_vn30f1m.py --frequency 1m

Outputs stay under staging/xno/ and are not committed automatically.
"""
from __future__ import annotations

import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests

API_BASE = "https://d16sdkoet71cxx.cloudfront.net"
API_PATH = "/data-derivates"
SOURCE = "xno_api_continuous_alias"
ALLOWED_FREQUENCIES = {"1m", "5m", "15m", "30m", "1H", "1D"}
NORMALIZED_FIELDS = ["datetime", "symbol", "open", "high", "low", "close", "volume", "source"]


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).strip().lower())


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_response(content: bytes, content_type: str) -> tuple[list[dict[str, str]], list[str]]:
    """Decode XNO JSON, including the SDK's base64+gzip CSV response format."""
    try:
        payload = json.loads(content.decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"XNO response is not valid JSON ({content_type}): {exc}") from exc

    if isinstance(payload, dict) and "base64" in payload:
        try:
            compressed = base64.b64decode(payload["base64"], validate=True)
            with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as zipped:
                csv_text = zipped.read().decode("utf-8-sig")
        except Exception as exc:
            raise RuntimeError(f"Could not decode XNO base64/gzip payload: {exc}") from exc
        reader = csv.DictReader(io.StringIO(csv_text))
        if not reader.fieldnames:
            raise RuntimeError("XNO compressed CSV is missing a header")
        return list(reader), list(reader.fieldnames)

    if isinstance(payload, dict):
        rows = payload.get("data")
        if rows is None and isinstance(payload.get("result"), list):
            rows = payload["result"]
        if rows is None and payload:
            # The current SDK also passes dict-of-columns responses to
            # pandas.DataFrame. Support the equivalent JSON shape here.
            values = list(payload.values())
            if all(isinstance(value, list) for value in values):
                lengths = {len(value) for value in values}
                if len(lengths) == 1:
                    keys = list(payload.keys())
                    rows = [
                        {key: payload[key][index] for key in keys}
                        for index in range(next(iter(lengths)))
                    ]
        if rows is None:
            raise RuntimeError("XNO response object has neither base64, data, nor column arrays")
    else:
        rows = payload

    if not isinstance(rows, list):
        raise RuntimeError(f"Unexpected XNO response shape: {type(rows).__name__}")
    if not rows:
        return [], []
    if not all(isinstance(row, dict) for row in rows):
        raise RuntimeError("XNO JSON data array must contain objects")
    fields = list(rows[0].keys())
    return [{str(k): "" if v is None else str(v) for k, v in row.items()} for row in rows], fields


def normalize_row(
    row: dict[str, str],
    column_map: dict[str, str],
    symbol: str,
) -> dict[str, str]:
    date_col = column_map.get("date")
    time_col = column_map.get("time")
    datetime_col = column_map.get("datetime") or column_map.get("timestamp")
    if datetime_col:
        timestamp = (row.get(datetime_col) or "").strip()
    elif date_col and time_col:
        timestamp = f"{(row.get(date_col) or '').strip()} {(row.get(time_col) or '').strip()}".strip()
    else:
        raise ValueError("XNO data needs a Datetime column or separate Date and time columns")

    if not timestamp:
        raise ValueError("Empty timestamp in XNO response row")

    required = ("open", "high", "low", "close", "volume")
    result = {"datetime": timestamp, "symbol": symbol, "source": SOURCE}
    for name in required:
        source_col = column_map.get(name) or (column_map.get("vol") if name == "volume" else None)
        if not source_col:
            raise ValueError(f"XNO data is missing required OHLCV field {name!r}")
        result[name] = (row.get(source_col) or "").strip()
    return result


def validate_bar(row: dict[str, str]) -> tuple[bool, str | None]:
    try:
        o, h, low, c, volume = (
            float(row[name]) for name in ("open", "high", "low", "close", "volume")
        )
    except (TypeError, ValueError):
        return False, "non_numeric_ohlcv"
    if any(not (float("-inf") < x < float("inf")) for x in (o, h, low, c, volume)):
        return False, "non_finite_ohlcv"
    if min(o, h, low, c) <= 0 or volume < 0:
        return False, "non_positive_price_or_negative_volume"
    if h < max(o, c, low) or low > min(o, c, h):
        return False, "invalid_ohlc_relationship"
    return True, None


def partition_rows(
    rows: list[dict[str, str]],
    fields: list[str],
    *,
    symbol: str,
    frequency: str,
    output_root: Path,
    force: bool,
) -> list[dict]:
    if not rows:
        raise RuntimeError("XNO returned zero historical bars")

    column_map = {norm(name): name for name in fields}
    stats: dict[int, dict] = defaultdict(
        lambda: {
            "rows": 0,
            "dates": set(),
            "first": None,
            "last": None,
            "duplicates_adjacent": 0,
            "out_of_order": 0,
            "invalid_ohlc": 0,
            "invalid_reasons": defaultdict(int),
        }
    )
    writers: dict[int, tuple] = {}
    previous_timestamp: dict[int, str] = {}

    def close_writers(commit: bool) -> None:
        for raw_file, text_file, final_path, temp_path, writer in writers.values():
            try:
                text_file.close()
            finally:
                raw_file.close()
            if commit:
                temp_path.replace(final_path)
            else:
                temp_path.unlink(missing_ok=True)

    try:
        for raw_row in rows:
            row = normalize_row(raw_row, column_map, symbol)
            stamp = row["datetime"]
            try:
                timestamp = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"Unparseable XNO timestamp {stamp!r}") from exc
            year = timestamp.year
            item = stats[year]

            if year not in writers:
                directory = output_root / frequency / str(year)
                directory.mkdir(parents=True, exist_ok=True)
                final_path = directory / f"{symbol}_{frequency}_{year}.csv.gz"
                if final_path.exists() and not force:
                    raise FileExistsError(f"{final_path} exists; pass --force to replace it")
                temp_path = final_path.with_name(final_path.name + ".part")
                temp_path.unlink(missing_ok=True)
                raw_file = temp_path.open("wb")
                compressed = gzip.GzipFile(fileobj=raw_file, mode="wb", filename="", mtime=0)
                text_file = io.TextIOWrapper(compressed, encoding="utf-8", newline="")
                writer = csv.DictWriter(
                    text_file,
                    fieldnames=NORMALIZED_FIELDS,
                    lineterminator="\n",
                )
                writer.writeheader()
                writers[year] = (raw_file, text_file, final_path, temp_path, writer)

            raw_file, text_file, final_path, temp_path, writer = writers[year]
            writer.writerow(row)

            item["rows"] += 1
            item["dates"].add(timestamp.date().isoformat())
            if item["first"] is None or stamp < item["first"]:
                item["first"] = stamp
            if item["last"] is None or stamp > item["last"]:
                item["last"] = stamp
            previous = previous_timestamp.get(year)
            if previous is not None:
                if stamp == previous:
                    item["duplicates_adjacent"] += 1
                elif stamp < previous:
                    item["out_of_order"] += 1
            previous_timestamp[year] = stamp

            valid, reason = validate_bar(row)
            if not valid:
                item["invalid_ohlc"] += 1
                item["invalid_reasons"][reason or "unknown"] += 1

        close_writers(commit=True)
    except Exception:
        close_writers(commit=False)
        raise

    records = []
    for year, item in sorted(stats.items()):
        final_path = output_root / frequency / str(year) / f"{symbol}_{frequency}_{year}.csv.gz"
        records.append(
            {
                "symbol": symbol,
                "series_type": "continuous_provider_alias",
                "frequency": frequency,
                "year": year,
                "rows": item["rows"],
                "distinct_dates": len(item["dates"]),
                "first_timestamp": item["first"],
                "last_timestamp": item["last"],
                "duplicate_adjacent_timestamps": item["duplicates_adjacent"],
                "out_of_order_rows": item["out_of_order"],
                "invalid_ohlc_rows": item["invalid_ohlc"],
                "invalid_reasons": json.dumps(dict(item["invalid_reasons"]), sort_keys=True),
                "bytes": final_path.stat().st_size,
                "sha256": sha256_file(final_path),
                "path": str(final_path),
                "source": SOURCE,
            }
        )
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", default="VN30F1M", choices=["VN30F1M", "VN30F2M"])
    parser.add_argument("--frequency", default="1m", choices=sorted(ALLOWED_FREQUENCIES))
    parser.add_argument("--root", type=Path, default=Path("staging/xno"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    api_key = os.getenv("XNO_API_KEY")
    if not api_key:
        parser.error("Set XNO_API_KEY in the local environment; do not put it in a tracked file")

    endpoint = urljoin(API_BASE.rstrip("/") + "/", API_PATH.lstrip("/"))
    response = requests.post(
        endpoint,
        json={"symbol": args.symbol, "frequency": args.frequency},
        headers={"x-api-key": api_key},
        timeout=(20, 300),
    )
    if response.status_code != 200:
        raise RuntimeError(
            f"XNO historical API returned HTTP {response.status_code}: {response.text[:1000]}"
        )

    rows, fields = parse_response(response.content, response.headers.get("content-type", ""))
    records = partition_rows(
        rows,
        fields,
        symbol=args.symbol,
        frequency=args.frequency,
        output_root=args.root,
        force=args.force,
    )

    args.root.mkdir(parents=True, exist_ok=True)
    manifest = args.root / f"MANIFEST_{args.symbol}_{args.frequency}.csv"
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    profile = {
        "status": "profiled",
        "symbol": args.symbol,
        "series_type": "continuous_provider_alias",
        "frequency": args.frequency,
        "source": SOURCE,
        "endpoint": endpoint,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "records": records,
        "important": (
            "This is continuous-alias OHLCV bar data, not raw matched trades, "
            "not order-book data, and not a concrete-contract execution series. "
            "Volume units and roll construction require independent verification."
        ),
    }
    metadata = args.root / f"PROFILE_{args.symbol}_{args.frequency}.json"
    metadata.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total_rows = sum(int(item["rows"]) for item in records)
    print(
        f"XNO {args.symbol} {args.frequency}: {total_rows:,} bars across {len(records)} years; "
        f"first={records[0]['first_timestamp']}; last={records[-1]['last_timestamp']}"
    )
    print(f"Manifest: {manifest}")
    print(f"Profile: {metadata}")

    if any(
        item["invalid_ohlc_rows"] or item["out_of_order_rows"] or item["duplicate_adjacent_timestamps"]
        for item in records
    ):
        raise RuntimeError("XNO archive has invalid, duplicate or out-of-order bars; inspect profile before use")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
