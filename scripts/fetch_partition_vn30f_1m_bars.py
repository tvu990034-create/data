#!/usr/bin/env python3
"""Fetch and partition the public VN30F1M one-minute OHLCV supplement.

This is minute bars, not matched-trade ticks. The source has no declared licence,
so the downloaded original and yearly partitions are local-only (git-ignored).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import requests

SOURCE_REPO = "tempusoneps/vn-stock-data"
SOURCE_REVISION = "68f03b8398516b57414a18da5aebe8ae7c079a82"
SOURCE_PATH = "datasets/VN30F1M/VN30F1M_1m.csv"
SOURCE_URL = (
    f"https://raw.githubusercontent.com/{SOURCE_REPO}/"
    f"{SOURCE_REVISION}/{SOURCE_PATH}"
)
EXPECTED_BYTES = 16_316_112
EXPECTED_ROWS = 323_942
EXPECTED_FIRST = "2018-08-13 09:00:00"
EXPECTED_LAST = "2024-06-24 14:45:00"
FIELDNAMES = ["Date", "Open", "High", "Low", "Close", "Volume"]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_source(destination: Path, force: bool) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not force:
        if destination.stat().st_size == EXPECTED_BYTES:
            return
        raise RuntimeError(
            f"{destination} exists with unexpected size; remove it or pass --force"
        )

    partial = destination.with_suffix(destination.suffix + ".part")
    partial.unlink(missing_ok=True)
    total = 0
    try:
        with requests.get(SOURCE_URL, stream=True, timeout=(30, 180)) as response:
            response.raise_for_status()
            with partial.open("wb") as output:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        output.write(chunk)
                        total += len(chunk)
        if total != EXPECTED_BYTES:
            raise RuntimeError(
                f"Source byte count changed: expected {EXPECTED_BYTES}, got {total}"
            )
        os.replace(partial, destination)
    except Exception:
        partial.unlink(missing_ok=True)
        raise


def valid_bar(row: dict[str, str]) -> bool:
    try:
        values = {name: float(row[name]) for name in ("Open", "High", "Low", "Close", "Volume")}
    except (TypeError, ValueError, KeyError):
        return False
    return (
        all(values[name] > 0 for name in ("Open", "High", "Low", "Close"))
        and values["Volume"] >= 0
        and values["High"] >= max(values["Open"], values["Close"])
        and values["Low"] <= min(values["Open"], values["Close"])
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("data/external/vn-stock-data"),
        help="Git-ignored source cache directory",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data"),
        help="Year-partition root (bars_1m output remains git-ignored)",
    )
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    source_file = args.root / "VN30F1M_1m.csv"
    download_source(source_file, args.force)
    digest = sha256_file(source_file)

    handles = {}
    writers = {}
    counts = defaultdict(int)
    min_dates = {}
    max_dates = {}
    seen_timestamps = set()
    invalid_rows = 0
    duplicate_timestamps = 0
    first_timestamp = None
    last_timestamp = None

    try:
        with source_file.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != FIELDNAMES:
                raise ValueError(
                    f"Unexpected source schema {reader.fieldnames}; expected {FIELDNAMES}"
                )

            for line_no, row in enumerate(reader, start=2):
                timestamp = row["Date"].strip()
                try:
                    parsed = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
                except ValueError as exc:
                    invalid_rows += 1
                    raise ValueError(f"Invalid timestamp at line {line_no}: {timestamp}") from exc

                if not valid_bar(row):
                    invalid_rows += 1
                    continue

                if timestamp in seen_timestamps:
                    duplicate_timestamps += 1
                    continue
                seen_timestamps.add(timestamp)

                year = parsed.year
                if first_timestamp is None or timestamp < first_timestamp:
                    first_timestamp = timestamp
                if last_timestamp is None or timestamp > last_timestamp:
                    last_timestamp = timestamp

                if year not in writers:
                    target_dir = args.output_root / str(year) / "bars_1m" / "tempusoneps"
                    target_dir.mkdir(parents=True, exist_ok=True)
                    target = target_dir / f"VN30F1M_1m_{year}.csv.gz"
                    raw = target.open("wb")
                    gz = gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0)
                    text = __import__("io").TextIOWrapper(gz, encoding="utf-8", newline="")
                    writer = csv.DictWriter(text, fieldnames=FIELDNAMES)
                    writer.writeheader()
                    handles[year] = (raw, text)
                    writers[year] = writer

                writers[year].writerow(row)
                counts[year] += 1
                min_dates[year] = min(min_dates.get(year, parsed.date()), parsed.date())
                max_dates[year] = max(max_dates.get(year, parsed.date()), parsed.date())
    finally:
        for raw, text in handles.values():
            try:
                text.flush()
                text.close()
            finally:
                raw.close()

    total_rows = sum(counts.values())
    if total_rows != EXPECTED_ROWS:
        raise RuntimeError(
            f"Source row count changed: expected {EXPECTED_ROWS}, got {total_rows}"
        )
    if first_timestamp != EXPECTED_FIRST or last_timestamp != EXPECTED_LAST:
        raise RuntimeError(
            f"Source date range changed: {first_timestamp} -> {last_timestamp}"
        )

    manifest = {
        "source_repo": SOURCE_REPO,
        "source_revision": SOURCE_REVISION,
        "source_path": SOURCE_PATH,
        "source_url": SOURCE_URL,
        "source_bytes": source_file.stat().st_size,
        "source_sha256": digest,
        "licence": "not declared in source repository",
        "data_kind": "1-minute OHLCV bars; not raw tick/trade prints",
        "source_rows": total_rows,
        "first_timestamp": first_timestamp,
        "last_timestamp": last_timestamp,
        "invalid_ohlcv_rows": invalid_rows,
        "duplicate_timestamps_dropped": duplicate_timestamps,
        "year_partitions": {
            str(year): {
                "rows": counts[year],
                "first_date": min_dates[year].isoformat(),
                "last_date": max_dates[year].isoformat(),
                "file": str(
                    args.output_root
                    / str(year)
                    / "bars_1m"
                    / "tempusoneps"
                    / f"VN30F1M_1m_{year}.csv.gz"
                ),
            }
            for year in sorted(counts)
        },
        "coverage_note": (
            "Observed bars only. 2023 and 2024 are partial years in this source; "
            "no HNX session-calendar coverage percentage is claimed."
        ),
    }
    report_path = args.output_root / "VN30F1M_1M_BARS_SOURCE_MANIFEST.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
