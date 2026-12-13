#!/usr/bin/env python3
"""Partition the pinned SearchingTA VN30F1M CSV into local year files.

The upstream repository has no stated licence. This utility keeps the upstream
CSV in its own submodule and writes git-ignored local partitions only. It never
merges this source with other tick/event feeds.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data" / "external" / "algotrade-searchingta" / "2018-01-01-2025-01-10.csv"
DEFAULT_OUTPUT_ROOT = ROOT / "data"
EXPECTED_FIELDS = ["datetime", "price", "bid_price", "ask_price", "volume"]
OUTPUT_SUBDIR = Path("tick_candidates") / "searchingta"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def finite_number(
    value: str, field: str, line_number: int, allow_blank: bool = False
) -> float | None:
    if allow_blank and (value is None or value.strip() == ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {field} at CSV line {line_number}: {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"Non-finite {field} at CSV line {line_number}: {value!r}")
    return number


def partition_file(
    source: Path,
    output_root: Path,
    force: bool = False,
) -> dict[str, Any]:
    source = source.expanduser().resolve()
    output_root = output_root.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(
            f"SearchingTA source CSV not found: {source}\n"
            "Run: git submodule update --init data/external/algotrade-searchingta"
        )

    source_hash = sha256_file(source)
    source_bytes = source.stat().st_size
    temporary_files: dict[int, Path] = {}
    output_files: dict[int, Path] = {}
    writers: dict[int, csv.DictWriter] = {}
    handles: dict[int, Any] = {}
    summaries: dict[int, dict[str, Any]] = defaultdict(
        lambda: {
            "rows": 0,
            "dates": set(),
            "first_timestamp": None,
            "last_timestamp": None,
            "duplicate_timestamps": 0,
            "missing_bid_rows": 0,
            "missing_ask_rows": 0,
            "missing_volume_rows": 0,
        }
    )
    seen_timestamps: set[str] = set()
    previous_timestamp: datetime | None = None
    duplicate_timestamps = 0
    row_count = 0

    try:
        with source.open("r", encoding="utf-8-sig", newline="") as input_handle:
            reader = csv.DictReader(input_handle)
            if reader.fieldnames != EXPECTED_FIELDS:
                raise ValueError(
                    f"Unexpected header {reader.fieldnames!r}; expected {EXPECTED_FIELDS!r}"
                )

            for line_number, row in enumerate(reader, start=2):
                if None in row:
                    raise ValueError(f"Unexpected extra CSV columns at line {line_number}")
                timestamp = (row.get("datetime") or "").strip()
                try:
                    parsed = datetime.fromisoformat(timestamp)
                except ValueError as exc:
                    raise ValueError(
                        f"Invalid datetime at CSV line {line_number}: {timestamp!r}"
                    ) from exc

                if previous_timestamp is not None and parsed < previous_timestamp:
                    raise ValueError(
                        f"CSV is not chronological at line {line_number}: {timestamp}"
                    )
                previous_timestamp = parsed

                finite_number(row["price"], "price", line_number)
                for field in ("bid_price", "ask_price", "volume"):
                    value = finite_number(row[field], field, line_number, allow_blank=True)
                    if value is None:
                        summaries[parsed.year][f"missing_{field.replace('_price', '')}_rows"] += 1

                is_duplicate_timestamp = timestamp in seen_timestamps
                if is_duplicate_timestamp:
                    duplicate_timestamps += 1
                else:
                    seen_timestamps.add(timestamp)

                year = parsed.year
                summary = summaries[year]
                summary["rows"] += 1
                summary["dates"].add(parsed.date().isoformat())
                summary["first_timestamp"] = summary["first_timestamp"] or timestamp
                summary["last_timestamp"] = timestamp
                summary["duplicate_timestamps"] += int(is_duplicate_timestamp)
                row_count += 1

                if year not in writers:
                    directory = output_root / str(year) / OUTPUT_SUBDIR
                    directory.mkdir(parents=True, exist_ok=True)
                    target = directory / f"VN30F1M_searchingta_{year}.csv.gz"
                    if target.exists() and not force:
                        raise FileExistsError(
                            f"Output exists: {target}. Use --force to replace it."
                        )
                    temp = target.with_suffix(target.suffix + ".part")
                    temporary_files[year] = temp
                    output_files[year] = target
                    handles[year] = gzip.open(
                        temp, "wt", encoding="utf-8", newline="", compresslevel=6
                    )
                    writers[year] = csv.DictWriter(
                        handles[year], fieldnames=EXPECTED_FIELDS, lineterminator="\n"
                    )
                    writers[year].writeheader()

                writers[year].writerow(row)

        for handle in handles.values():
            handle.close()
        handles.clear()

        manifest_rows = []
        for year in sorted(output_files):
            temp = temporary_files[year]
            target = output_files[year]
            os.replace(temp, target)
            summary = summaries[year]
            manifest_rows.append(
                {
                    "year": year,
                    "rows": summary["rows"],
                    "unique_dates": len(summary["dates"]),
                    "first_timestamp": summary["first_timestamp"],
                    "last_timestamp": summary["last_timestamp"],
                    "duplicate_timestamps": summary["duplicate_timestamps"],
                    "missing_bid_rows": summary["missing_bid_rows"],
                    "missing_ask_rows": summary["missing_ask_rows"],
                    "missing_volume_rows": summary["missing_volume_rows"],
                    "output_path": str(target.relative_to(output_root)),
                    "output_bytes": target.stat().st_size,
                    "output_sha256": sha256_file(target),
                }
            )

        manifest_path = output_root / "MANIFEST_SEARCHINGTA_LOCAL.csv"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with manifest_path.open("w", encoding="utf-8", newline="") as handle:
            fields = [
                "year", "rows", "unique_dates", "first_timestamp", "last_timestamp",
                "duplicate_timestamps", "missing_bid_rows", "missing_ask_rows",
                "missing_volume_rows", "output_path", "output_bytes", "output_sha256",
            ]
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(manifest_rows)

        return {
            "source": str(source),
            "source_bytes": source_bytes,
            "source_sha256": source_hash,
            "rows": row_count,
            "duplicate_timestamps": duplicate_timestamps,
            "missing_bid_rows": sum(item["missing_bid_rows"] for item in manifest_rows),
            "missing_ask_rows": sum(item["missing_ask_rows"] for item in manifest_rows),
            "missing_volume_rows": sum(item["missing_volume_rows"] for item in manifest_rows),
            "years": manifest_rows,
            "manifest": str(manifest_path),
            "warning": (
                "Upstream licence is not stated. Keep these partitions local until "
                "redistribution rights are confirmed. Volume is quote.total, not "
                "matchedvolume; monthly contract symbols are not retained."
            ),
        }
    except Exception:
        for handle in handles.values():
            try:
                handle.close()
            except Exception:
                pass
        for temp in temporary_files.values():
            try:
                temp.unlink(missing_ok=True)
            except Exception:
                pass
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--force", action="store_true", help="Replace existing year partitions")
    args = parser.parse_args()
    result = partition_file(args.source, args.output_root, force=args.force)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
