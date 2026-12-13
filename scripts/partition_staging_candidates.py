#!/usr/bin/env python3
"""Partition profiled Google Drive CSV candidates into local year folders.

This keeps each source separate, preserves all original fields and contract
codes, and never resamples or merges datasets. Outputs stay under staging/
because the source licences / market-data redistribution rights are unknown.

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
from datetime import datetime
from pathlib import Path
from typing import TextIO


DEFAULT_ROOT = Path("staging")
SOURCE_PATHS = {
    "group7": [
        ("group7", DEFAULT_ROOT / "algotrade_group7" / "data.csv"),
    ],
    "protomarketmaker-f1m": [
        ("protomarketmaker_f1m_is", DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "is" / "VN30F1M_data.csv"),
        ("protomarketmaker_f1m_os", DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "os" / "VN30F1M_data.csv"),
    ],
    "protomarketmaker-f2m": [
        ("protomarketmaker_f2m_is", DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "is" / "VN30F2M_data.csv"),
        ("protomarketmaker_f2m_os", DEFAULT_ROOT / "algotrade_protomarketmaker_drive" / "os" / "VN30F2M_data.csv"),
    ],
    "deepmm-drive": [
        ("deepmm_train", DEFAULT_ROOT / "algotrade_deepmm_public_drive" / "datasetATDB.zip!datasetATDB/train.csv"),
        ("deepmm_val", DEFAULT_ROOT / "algotrade_deepmm_public_drive" / "datasetATDB.zip!datasetATDB/val.csv"),
    ],
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_year(value: str) -> int:
    value = value.strip()
    if len(value) < 4 or not value[:4].isdigit():
        raise ValueError(f"Cannot derive year from datetime value: {value!r}")
    return int(value[:4])


def open_source(spec: str):
    """Yield a text CSV stream for a plain file or a member in a ZIP."""
    if "!". not in spec:
        raise ValueError("Invalid ZIP member specification")
    if ".zip!" not in spec:
        path = Path(spec)
        if not path.exists():
            raise FileNotFoundError(path)
        return path.open("r", encoding="utf-8-sig", newline="")

    archive_name, member_name = spec.split("!", 1)
    import zipfile
    archive = zipfile.ZipFile(archive_name, "r")
    binary = archive.open(member_name, "r")
    text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
    return _ArchiveTextStream(text, archive)


class _ArchiveTextStream:
    def __init__(self, stream: TextIO, archive) -> None:
        self.stream = stream
        self.archive = archive

    def __enter__(self):
        return self.stream

    def __exit__(self, exc_type, exc, tb):
        self.stream.close()
        self.archive.close()


def partition_one(source_name: str, source_path: Path, output_root: Path, force: bool) -> list[dict]:
    if not source_path.exists():
        raise FileNotFoundError(source_path)

    with source_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError(f"Missing CSV header: {source_path}")
        fields = reader.fieldnames
        normalized = {field.strip().lower().replace("_", "").replace("-", ""): field for field in fields}
        dt_col = next((normalized[k] for k in ("datetime", "timestamp", "time") if k in normalized), None)
        if dt_col is None:
            raise ValueError(f"No datetime/timestamp column in {source_path}; found {fields}")

        writers: dict[int, tuple[TextIO, csv.DictWriter, Path, object]] = {}
        stats: dict[int, dict] = defaultdict(lambda: {
            "rows": 0, "first_timestamp": None, "last_timestamp": None,
            "dates": set(), "symbols": set()
        })

        try:
            for row in reader:
                stamp = (row.get(dt_col) or "").strip()
                year = parse_year(stamp)
                if year < 2020 or year > 2035:
                    raise ValueError(f"Unexpected year {year} in row {stamp!r}")

                if year not in writers:
                    out_dir = output_root / str(year)
                    out_dir.mkdir(parents=True, exist_ok=True)
                    out_path = out_dir / f"{source_name}.csv.gz"
                    if out_path.exists() and not force:
                        raise FileExistsError(
                            f"{out_path} exists. Use --force to replace this local partition."
                        )
                    tmp_path = out_path.with_suffix(".csv.gz.part")
                    raw = tmp_path.open("wb")
                    gz = gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0)
                    text = io.TextIOWrapper(gz, encoding="utf-8", newline="")
                    writer = csv.DictWriter(text, fieldnames=fields, lineterminator="\n")
                    writer.writeheader()
                    writers[year] = (text, writer, out_path, tmp_path)

                text, writer, out_path, tmp_path = writers[year]
                writer.writerow(row)
                item = stats[year]
                item["rows"] += 1
                item["dates"].add(stamp[:10])
                symbol_col = next((normalized[k] for k in ("tickersymbol", "symbol", "ticker") if k in normalized), None)
                if symbol_col and row.get(symbol_col):
                    item["symbols"].add(row[symbol_col].strip())
                item["first_timestamp"] = stamp if item["first_timestamp"] is None or stamp < item["first_timestamp"] else item["first_timestamp"]
                item["last_timestamp"] = stamp if item["last_timestamp"] is None or stamp > item["last_timestamp"] else item["last_timestamp"]
        finally:
            for text, writer, out_path, tmp_path in writers.values():
                text.close()
                tmp_path.replace(out_path)

    records = []
    for year, item in sorted(stats.items()):
        path = output_root / str(year) / f"{source_name}.csv.gz"
        records.append({
            "year": year,
            "source": source_name,
            "rows": item["rows"],
            "distinct_dates": len(item["dates"]),
            "distinct_symbols": len(item["symbols"]),
            "first_timestamp": item["first_timestamp"],
            "last_timestamp": item["last_timestamp"],
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "path": str(path),
            "source_file": str(source_path),
            "fields": ";".join(fields),
        })
    return records


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        choices=["group7", "protomarketmaker-f1m", "protomarketmaker-f2m", "deepmm-drive", "all"],
        default="all",
    )
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--output", type=Path, default=Path("staging/yearly"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    selected = list(SOURCE_PATHS) if args.source == "all" else [args.source]
    records = []
    for key in selected:
        for source_name, original_path in SOURCE_PATHS[key]:
            # Allow overriding the root while retaining the canonical layout.
            relative = original_path.relative_to(DEFAULT_ROOT)
            source_path = args.root / relative
            print(f"Partitioning {source_name}: {source_path}")
            records.extend(partition_one(source_name, source_path, args.output, args.force))

    args.output.mkdir(parents=True, exist_ok=True)
    manifest = args.output / "MANIFEST.csv"
    fields = [
        "year", "source", "rows", "distinct_dates", "distinct_symbols",
        "first_timestamp", "last_timestamp", "bytes", "sha256", "path",
        "source_file", "fields",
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
