#!/usr/bin/env python3
"""Partition profiled public Drive candidates into local year folders.

Keeps sources separate and preserves the original fields / actual contract
codes. Outputs remain under staging/ because source licences and market-data
redistribution rights are not verified. Nothing is merged, resampled or pushed.

Examples:
  python scripts/partition_staging_candidates.py --source group7
  python scripts/partition_staging_candidates.py --source protomarketmaker-f1m
  python scripts/partition_staging_candidates.py --source all
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
from collections import defaultdict
from pathlib import Path


DEFAULT_ROOT = Path("staging")
SOURCE_PATHS = {
    "group7": [
        ("group7", DEFAULT_ROOT / "algotrade_group7" / "data.csv"),
    ],
    "protomarketmaker-f1m": [
        (
            "protomarketmaker_f1m_is",
            DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "is" / "VN30F1M_data.csv",
        ),
        (
            "protomarketmaker_f1m_os",
            DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "os" / "VN30F1M_data.csv",
        ),
    ],
    "protomarketmaker-f2m": [
        (
            "protomarketmaker_f2m_is",
            DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "is" / "VN30F2M_data.csv",
        ),
        (
            "protomarketmaker_f2m_os",
            DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "os" / "VN30F2M_data.csv",
        ),
    ],
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_year(timestamp: str) -> int:
    value = timestamp.strip()
    if len(value) < 4 or not value[:4].isdigit():
        raise ValueError(f"Cannot derive year from datetime value: {timestamp!r}")
    year = int(value[:4])
    if not 2020 <= year <= 2035:
        raise ValueError(f"Unexpected year {year} in timestamp {timestamp!r}")
    return year


def close_writers(writers: dict, commit: bool) -> None:
    for raw, text, output_path, temp_path, writer in writers.values():
        try:
            text.close()
        finally:
            raw.close()
        if commit:
            temp_path.replace(output_path)
        else:
            temp_path.unlink(missing_ok=True)


def partition_one(
    source_name: str,
    source_path: Path,
    output_root: Path,
    force: bool,
) -> list[dict]:
    if not source_path.exists():
        raise FileNotFoundError(source_path)

    stats: dict[int, dict] = defaultdict(
        lambda: {
            "rows": 0,
            "dates": set(),
            "symbols": set(),
            "first_timestamp": None,
            "last_timestamp": None,
        }
    )
    writers: dict[int, tuple] = {}
    normalized: dict[str, str] = {}

    try:
        with source_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames:
                raise ValueError(f"Missing CSV header: {source_path}")
            fieldnames = reader.fieldnames
            normalized = {
                field.strip().lower().replace("_", "").replace("-", ""): field
                for field in fieldnames
            }
            datetime_col = next(
                (
                    normalized[name]
                    for name in ("datetime", "timestamp", "time")
                    if name in normalized
                ),
                None,
            )
            symbol_col = next(
                (
                    normalized[name]
                    for name in ("tickersymbol", "symbol", "ticker")
                    if name in normalized
                ),
                None,
            )
            if datetime_col is None:
                raise ValueError(
                    f"No datetime/timestamp column in {source_path}; found {fieldnames}"
                )

            for row in reader:
                timestamp = (row.get(datetime_col) or "").strip()
                year = parse_year(timestamp)

                if year not in writers:
                    output_dir = output_root / str(year)
                    output_dir.mkdir(parents=True, exist_ok=True)
                    output_path = output_dir / f"{source_name}.csv.gz"
                    if output_path.exists() and not force:
                        raise FileExistsError(
                            f"{output_path} exists; pass --force to replace it."
                        )
                    temp_path = output_path.with_name(output_path.name + ".part")
                    temp_path.unlink(missing_ok=True)
                    raw = temp_path.open("wb")
                    compressed = gzip.GzipFile(
                        filename="",
                        mode="wb",
                        fileobj=raw,
                        mtime=0,
                    )
                    text = io.TextIOWrapper(
                        compressed,
                        encoding="utf-8",
                        newline="",
                    )
                    writer = csv.DictWriter(
                        text,
                        fieldnames=fieldnames,
                        lineterminator="\n",
                    )
                    writer.writeheader()
                    writers[year] = (raw, text, output_path, temp_path, writer)

                raw, text, output_path, temp_path, writer = writers[year]
                writer.writerow(row)

                item = stats[year]
                item["rows"] += 1
                item["dates"].add(timestamp[:10])
                if symbol_col and row.get(symbol_col):
                    item["symbols"].add(row[symbol_col].strip())
                if item["first_timestamp"] is None or timestamp < item["first_timestamp"]:
                    item["first_timestamp"] = timestamp
                if item["last_timestamp"] is None or timestamp > item["last_timestamp"]:
                    item["last_timestamp"] = timestamp

        close_writers(writers, commit=True)
    except Exception:
        close_writers(writers, commit=False)
        raise

    records = []
    for year, item in sorted(stats.items()):
        output_path = output_root / str(year) / f"{source_name}.csv.gz"
        records.append(
            {
                "year": year,
                "source": source_name,
                "rows": item["rows"],
                "distinct_dates": len(item["dates"]),
                "distinct_symbols": len(item["symbols"]),
                "first_timestamp": item["first_timestamp"],
                "last_timestamp": item["last_timestamp"],
                "bytes": output_path.stat().st_size,
                "sha256": sha256_file(output_path),
                "path": str(output_path),
                "source_file": str(source_path),
                "fields": ";".join(fieldnames),
            }
        )
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        choices=["group7", "protomarketmaker-f1m", "protomarketmaker-f2m", "all"],
        default="all",
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output", type=Path, default=Path("staging/yearly"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    selected = list(SOURCE_PATHS) if args.source == "all" else [args.source]
    records = []
    for key in selected:
        for source_name, relative_path in SOURCE_PATHS[key]:
            source_path = (
                relative_path
                if args.root == DEFAULT_ROOT
                else args.root / relative_path.relative_to(DEFAULT_ROOT)
            )
            print(f"Partitioning {source_name}: {source_path}")
            records.extend(
                partition_one(
                    source_name=source_name,
                    source_path=source_path,
                    output_root=args.output,
                    force=args.force,
                )
            )

    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / "MANIFEST.csv"
    fields = [
        "year",
        "source",
        "rows",
        "distinct_dates",
        "distinct_symbols",
        "first_timestamp",
        "last_timestamp",
        "bytes",
        "sha256",
        "path",
        "source_file",
        "fields",
    ]
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    print(f"Wrote {len(records)} local year partition(s); manifest: {manifest}")
    print("No sources were merged, resampled, or uploaded to Git.")
    print("Do not redistribute these partitions until the source licence is confirmed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
