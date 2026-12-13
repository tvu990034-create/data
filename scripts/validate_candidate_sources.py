#!/usr/bin/env python3
"""Validate candidate tick and quote-state monthly gzip CSVs."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def validate(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("missing CSV header")
        cols = {str(x).strip().lower(): x for x in reader.fieldnames}
        for field in ("datetime", "price", "tickersymbol"):
            if field not in cols:
                raise ValueError(f"missing {field}")
        n = 0
        min_ts = None
        max_ts = None
        invalid_price = 0
        for row in reader:
            ts = datetime.fromisoformat(row[cols["datetime"]].strip().replace("Z", "+00:00"))
            try:
                p = float(row[cols["price"]])
                if p <= 0:
                    invalid_price += 1
            except (TypeError, ValueError):
                invalid_price += 1
            n += 1
            min_ts = ts if min_ts is None or ts < min_ts else min_ts
            max_ts = ts if max_ts is None or ts > max_ts else max_ts
        if n == 0:
            raise ValueError("empty data file")
    return {
        "file": str(path),
        "rows": n,
        "first_timestamp": min_ts.isoformat(),
        "last_timestamp": max_ts.isoformat(),
        "invalid_price_rows": invalid_price,
        "bytes": path.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()
    results = []
    errors = []
    actual_paths = set()
    for pattern in (
        "[0-9][0-9][0-9][0-9]/tick_candidates/*/*.csv.gz",
        "[0-9][0-9][0-9][0-9]/quote_state/*/*.csv.gz",
    ):
        for path in sorted(args.root.glob(pattern)):
            relative = path.relative_to(args.root).as_posix()
            actual_paths.add(relative)
            try:
                results.append(validate(path))
            except Exception as exc:
                errors.append({"file": str(path), "error": f"{type(exc).__name__}: {exc}"})

    manifest_path = args.root / "CANDIDATE_MANIFEST.csv"
    manifest_paths = []
    manifest_rows = 0
    manifest_errors = []
    if manifest_path.exists():
        with manifest_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames or not {"file", "rows", "source_id"}.issubset(set(reader.fieldnames)):
                manifest_errors.append("manifest is missing required columns: file, rows, source_id")
            else:
                for row in reader:
                    try:
                        relative = Path(row["file"]).as_posix()
                        if relative.startswith("../") or Path(relative).is_absolute():
                            raise ValueError(f"unsafe manifest path: {relative}")
                        manifest_paths.append(relative)
                        manifest_rows += int(row["rows"])
                    except Exception as exc:
                        manifest_errors.append(str(exc))
    else:
        manifest_errors.append("CANDIDATE_MANIFEST.csv is missing")

    duplicate_manifest_paths = sorted({
        path for path in manifest_paths if manifest_paths.count(path) > 1
    })
    expected_paths = set(manifest_paths)
    untracked_files = sorted(actual_paths - expected_paths)
    missing_files = sorted(expected_paths - actual_paths)
    actual_rows = sum(x["rows"] for x in results)
    warnings = [
        {
            "file": item["file"],
            "invalid_price_rows": item["invalid_price_rows"],
            "note": "Retained in the candidate archive for audit; exclude these rows from price-based research until resolved.",
        }
        for item in results
        if item.get("invalid_price_rows", 0) > 0
    ]
    if untracked_files:
        manifest_errors.append(f"{len(untracked_files)} candidate file(s) are not in the manifest")
    if missing_files:
        manifest_errors.append(f"{len(missing_files)} manifest file(s) are missing on disk")
    if duplicate_manifest_paths:
        manifest_errors.append(f"{len(duplicate_manifest_paths)} duplicate path(s) in manifest")
    if manifest_rows != actual_rows:
        manifest_errors.append(
            f"manifest row total ({manifest_rows}) does not match validated file rows ({actual_rows})"
        )
    errors.extend({"file": "CANDIDATE_MANIFEST.csv", "error": issue} for issue in manifest_errors)

    rows_by_kind = defaultdict(int)
    files_by_year = defaultdict(int)
    for item in results:
        path = Path(item["file"])
        parts = path.parts
        if len(parts) >= 4:
            files_by_year[parts[1]] += 1
            rows_by_kind["quote_state" if "quote_state" in parts else "tick_candidate"] += item["rows"]

    report = {
        "validation": (
            "failed" if errors else
            "passed_with_warnings" if warnings else
            "passed"
        ),
        "candidate_file_count": len(results),
        "rows": actual_rows,
        "rows_with_valid_prices": actual_rows - sum(x["invalid_price_rows"] for x in results),
        "warnings": warnings,
        "manifest": {
            "path": str(manifest_path),
            "entries": len(manifest_paths),
            "rows": manifest_rows,
            "untracked_files": untracked_files,
            "missing_files": missing_files,
            "duplicate_paths": duplicate_manifest_paths,
        },
        "rows_by_kind": dict(rows_by_kind),
        "files_by_year": dict(files_by_year),
        "files": results,
        "errors": errors,
        "note": "Validation checks compression, schema, timestamps and positive prices, and requires one-to-one manifest/file agreement. It does not promote candidates to canonical trade ticks or verify an HNX calendar."
    }
    (args.root / "CANDIDATE_VALIDATION.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if errors or not results else 0


if __name__ == "__main__":
    raise SystemExit(main())
