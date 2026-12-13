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
    for pattern in (
        "[0-9][0-9][0-9][0-9]/tick_candidates/*/*.csv.gz",
        "[0-9][0-9][0-9][0-9]/quote_state/*/*.csv.gz",
    ):
        for path in sorted(args.root.glob(pattern)):
            try:
                results.append(validate(path))
            except Exception as exc:
                errors.append({"file": str(path), "error": f"{type(exc).__name__}: {exc}"})
    report = {
        "validation": "passed" if not errors else "failed",
        "candidate_file_count": len(results),
        "rows": sum(x["rows"] for x in results),
        "files": results,
        "errors": errors,
        "note": "Validation checks compression, schema, timestamps and positive prices; it does not promote candidates to canonical trade ticks or verify an HNX calendar."
    }
    (args.root / "CANDIDATE_VALIDATION.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if errors or not results else 0


if __name__ == "__main__":
    raise SystemExit(main())
