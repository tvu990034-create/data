#!/usr/bin/env python3
"""Profile downloaded CSV/TSV/ZIP candidates without treating minute bars as ticks.

Usage:
  python scripts/profile_staging.py --root staging --out staging/profile.json

The profiler is deliberately read-only. It reports schema, row count, date range,
distinct sessions/symbols, and timestamp-gap statistics for CSV files. It never
copies files to the public archive.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import statistics
import zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import TextIO

DATE_COLUMNS = ("datetime", "timestamp", "time", "date", "tradingdate", "dt")
PRICE_COLUMNS = ("price", "matched_price", "matchprice", "close", "lastprice", "tradeprice")
SYMBOL_COLUMNS = ("tickersymbol", "symbol", "ticker", "contract", "code")
VOLUME_COLUMNS = ("volume", "matched_volume", "matchvolume", "quantity", "qty", "qtty")
OHLC_COLUMNS = {"open", "high", "low", "close"}


def norm(value: str) -> str:
    return value.strip().lower().replace("_", "").replace("-", "").replace(" ", "")


def choose(columns: list[str], options: tuple[str, ...]) -> str | None:
    normalized = {norm(column): column for column in columns}
    for option in options:
        if norm(option) in normalized:
            return normalized[norm(option)]
    return None


def parse_datetime(value: str) -> datetime | None:
    value = value.strip()
    if not value:
        return None
    try:
        if value.isdigit() and len(value) == 8:
            return datetime.strptime(value, "%Y%m%d")
        if value.isdigit() and len(value) == 14:
            return datetime.strptime(value, "%Y%m%d%H%M%S")
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        return datetime.fromisoformat(value)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                pass
    return None


def profile_stream(stream: TextIO, source_name: str) -> dict:
    reader = csv.DictReader(stream, delimiter=None)
    # Delimiter sniffing is performed from header line when DictReader doesn't
    # expose a safe delimiter. The caller passes a CSV stream; default comma.
    if not reader.fieldnames:
        return {"source": source_name, "error": "missing CSV header"}
    columns = reader.fieldnames
    dt_col = choose(columns, DATE_COLUMNS)
    price_col = choose(columns, PRICE_COLUMNS)
    symbol_col = choose(columns, SYMBOL_COLUMNS)
    volume_col = choose(columns, VOLUME_COLUMNS)
    norm_cols = {norm(c) for c in columns}
    has_ohlc = OHLC_COLUMNS.issubset(norm_cols)

    rows = 0
    bad_datetime = 0
    min_ts = max_ts = None
    sessions: set[date] = set()
    symbols: set[str] = set()
    gap_samples: list[float] = []
    previous_ts: datetime | None = None

    for row in reader:
        rows += 1
        ts = parse_datetime(row.get(dt_col, "")) if dt_col else None
        if ts is None:
            bad_datetime += 1
        else:
            min_ts = ts if min_ts is None or ts < min_ts else min_ts
            max_ts = ts if max_ts is None or ts > max_ts else max_ts
            sessions.add(ts.date())
            if previous_ts is not None and ts >= previous_ts and len(gap_samples) < 100_000:
                gap_samples.append((ts - previous_ts).total_seconds())
            previous_ts = ts
        if symbol_col and row.get(symbol_col):
            symbols.add(row[symbol_col].strip())

    positive_gaps = [gap for gap in gap_samples if gap > 0]
    median_gap = statistics.median(positive_gaps) if positive_gaps else None

    if not dt_col or not price_col:
        classification = "unknown_or_not_price_data"
    elif has_ohlc:
        classification = "ohlc_bars_not_raw_ticks"
    elif median_gap is not None and median_gap >= 50:
        classification = "possibly_sparse_or_bar_data_review_required"
    elif median_gap is not None and median_gap < 50:
        classification = "trade_or_quote_event_data_candidate"
    else:
        classification = "price_data_granularity_unresolved"

    return {
        "source": source_name,
        "rows": rows,
        "columns": columns,
        "datetime_column": dt_col,
        "price_column": price_col,
        "symbol_column": symbol_col,
        "volume_column": volume_col,
        "has_ohlc_columns": has_ohlc,
        "first_timestamp": min_ts.isoformat() if min_ts else None,
        "last_timestamp": max_ts.isoformat() if max_ts else None,
        "distinct_dates": len(sessions),
        "distinct_symbols": len(symbols),
        "symbols": sorted(symbols)[:100],
        "bad_datetime_rows": bad_datetime,
        "median_positive_timestamp_gap_seconds_sample": median_gap,
        "classification": classification,
    }


def profile_path(path: Path) -> list[dict]:
    results = []
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            if bad:
                return [{"source": str(path), "error": f"ZIP CRC failed: {bad}"}]
            for name in archive.namelist():
                if name.lower().endswith((".csv", ".tsv")):
                    with archive.open(name) as binary:
                        text = (line.decode("utf-8-sig", errors="replace") for line in binary)
                        import io
                        content = io.StringIO("".join(text))
                        first = content.readline()
                        try:
                            delimiter = csv.Sniffer().sniff(first, delimiters=",;\t|").delimiter
                        except csv.Error:
                            delimiter = ","
                        content.seek(0)
                        result = profile_stream(csv.DictReader(content, delimiter=delimiter), f"{path}!{name}")
                        results.append(result)
        return results

    if path.suffix.lower() == ".gz":
        opener = gzip.open
    else:
        opener = open

    with opener(path, "rt", encoding="utf-8-sig", errors="replace", newline="") as stream:
        first = stream.readline()
        try:
            delimiter = csv.Sniffer().sniff(first, delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
        stream.seek(0)
        reader = csv.DictReader(stream, delimiter=delimiter)
        results.append(profile_stream(reader, str(path)))
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("staging"))
    parser.add_argument("--out", type=Path, default=Path("staging/profile.json"))
    args = parser.parse_args()

    results = []
    for path in sorted(args.root.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".csv", ".tsv", ".gz", ".zip"}:
            try:
                results.extend(profile_path(path))
            except Exception as exc:
                results.append({"source": str(path), "error": str(exc)})

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Profiled {len(results)} file(s); report saved to {args.out}")
    print(json.dumps(results, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
