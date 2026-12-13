#!/usr/bin/env python3
"""Partition small public VN30F trade-event sample CSVs by year.

The upstream repository has no stated licence. This utility writes local,
git-ignored partitions only and does not merge the sample into any other feed.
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
from typing import Any

EXPECTED_FIELDS = ["datetime", "tickersymbol", "price", "volume"]
OUTPUT_SUBDIR = Path("tick_candidates") / "hieuqcao_sample"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def partition_file(source: Path, output_root: Path, force: bool = False) -> list[dict[str, Any]]:
    source = source.expanduser().resolve()
    output_root = output_root.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)

    label = source.stem
    groups: dict[int, list[dict[str, str]]] = defaultdict(list)
    stats: dict[int, dict[str, Any]] = defaultdict(
        lambda: {
            "dates": set(),
            "first_timestamp": None,
            "last_timestamp": None,
            "duplicate_timestamps": 0,
            "symbols": set(),
            "rows": 0,
        }
    )
    previous: datetime | None = None
    seen: set[str] = set()

    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != EXPECTED_FIELDS:
            raise ValueError(f"Unexpected header in {source}: {reader.fieldnames!r}")
        for line_number, row in enumerate(reader, start=2):
            timestamp = (row.get("datetime") or "").strip()
            try:
                parsed = datetime.fromisoformat(timestamp)
            except ValueError as exc:
                raise ValueError(f"Invalid datetime at {source}:{line_number}") from exc
            if previous is not None and parsed < previous:
                raise ValueError(f"Non-chronological input at {source}:{line_number}")
            previous = parsed

            symbol = (row.get("tickersymbol") or "").strip()
            if not symbol:
                raise ValueError(f"Empty tickersymbol at {source}:{line_number}")
            try:
                price = float(row["price"])
                volume = float(row["volume"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid price/volume at {source}:{line_number}") from exc
            if price <= 0 or volume < 0:
                raise ValueError(f"Out-of-range price/volume at {source}:{line_number}")

            year = parsed.year
            item = stats[year]
            item["rows"] += 1
            item["dates"].add(parsed.date().isoformat())
            item["symbols"].add(symbol)
            item["first_timestamp"] = item["first_timestamp"] or timestamp
            item["last_timestamp"] = timestamp
            if timestamp in seen:
                item["duplicate_timestamps"] += 1
            seen.add(timestamp)
            groups[year].append(row)

    outputs = []
    for year in sorted(groups):
        directory = output_root / str(year) / OUTPUT_SUBDIR
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / f"VN30F_hieuqcao_{label}_{year}.csv.gz"
        if target.exists() and not force:
            raise FileExistsError(f"Output exists: {target}; use --force")
        temp = target.with_suffix(target.suffix + ".part")
        try:
            with gzip.open(temp, "wt", encoding="utf-8", newline="", compresslevel=6) as handle:
                writer = csv.DictWriter(handle, fieldnames=EXPECTED_FIELDS, lineterminator="\n")
                writer.writeheader()
                writer.writerows(groups[year])
            os.replace(temp, target)
        except Exception:
            temp.unlink(missing_ok=True)
            raise

        item = stats[year]
        outputs.append({
            "source_file": source.name,
            "source_sha256": sha256_file(source),
            "year": year,
            "rows": item["rows"],
            "unique_dates": len(item["dates"]),
            "symbols": sorted(item["symbols"]),
            "first_timestamp": item["first_timestamp"],
            "last_timestamp": item["last_timestamp"],
            "duplicate_timestamps": item["duplicate_timestamps"],
            "output_path": str(target.relative_to(output_root)),
            "output_bytes": target.stat().st_size,
            "output_sha256": sha256_file(target),
        })
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--output-root", type=Path, default=Path("data"))
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    results = []
    for source in args.input:
        results.extend(partition_file(source, args.output_root, force=args.force))

    manifest = args.manifest or (args.output_root / "MANIFEST_HIEUQCAO_SAMPLE_LOCAL.csv")
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", encoding="utf-8", newline="") as handle:
        fields = [
            "source_file", "source_sha256", "year", "rows", "unique_dates", "symbols",
            "first_timestamp", "last_timestamp", "duplicate_timestamps", "output_path",
            "output_bytes", "output_sha256",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in results:
            normalized = dict(row)
            normalized["symbols"] = "|".join(row["symbols"])
            writer.writerow(normalized)

    print(json.dumps({"partitions": results, "manifest": str(manifest)}, indent=2))


if __name__ == "__main__":
    main()
