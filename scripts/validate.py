#!/usr/bin/env python3
"""Validate archived daily gzip CSVs and write a transparent coverage report."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

FILE_RE = re.compile(r"^VN30F[0-9A-Z]{4}_(\d{8})\.csv\.gz$", re.IGNORECASE)


def filename_day(path: Path) -> date | None:
    match = FILE_RE.match(path.name)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y%m%d").date()
    except ValueError:
        return None


def parse_timestamp(value: str) -> datetime:
    value = value.strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def inspect_file(path: Path) -> dict:
    expected_day = filename_day(path)
    if expected_day is None:
        raise ValueError("filename does not contain a valid YYYYMMDD date")

    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError("CSV header is missing")
        columns = {name.strip().lower(): name for name in reader.fieldnames}
        dt_col = next((columns[name] for name in ("datetime", "timestamp", "time") if name in columns), None)
        price_col = next((columns[name] for name in ("price", "matchprice", "matchedprice") if name in columns), None)
        volume_col = next((columns[name] for name in ("volume", "matchqtty", "quantity", "qtty") if name in columns), None)
        if not dt_col or not price_col or not volume_col:
            raise ValueError(f"missing required columns; found {reader.fieldnames}")

        rows = 0
        min_ts = None
        max_ts = None
        wrong_date_rows = 0
        for row in reader:
            raw_ts = row.get(dt_col, "")
            if not raw_ts:
                raise ValueError(f"empty timestamp at data row {rows + 1}")
            ts = parse_timestamp(raw_ts)
            price = float(row[price_col])
            volume = float(row[volume_col])
            if price <= 0 or volume < 0:
                raise ValueError(f"invalid price/volume at data row {rows + 1}")
            rows += 1
            min_ts = ts if min_ts is None or ts < min_ts else min_ts
            max_ts = ts if max_ts is None or ts > max_ts else max_ts
            if ts.date() != expected_day:
                wrong_date_rows += 1

        if rows == 0:
            raise ValueError("file contains no data rows")
        if wrong_date_rows:
            raise ValueError(f"{wrong_date_rows} rows do not match filename date {expected_day}")

    return {
        "date": expected_day.isoformat(),
        "rows": rows,
        "min_timestamp": min_ts.isoformat(),
        "max_timestamp": max_ts.isoformat(),
        "bytes": path.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data"))
    args = parser.parse_args()

    by_year: dict[str, dict] = defaultdict(lambda: {"files": 0, "rows": 0, "dates": []})
    errors = []
    for path in sorted(args.root.glob("[0-9][0-9][0-9][0-9]/*.csv.gz")):
        year = path.parent.name
        try:
            result = inspect_file(path)
            by_year[year]["files"] += 1
            by_year[year]["rows"] += result["rows"]
            by_year[year]["dates"].append(result["date"])
        except Exception as exc:
            errors.append({"file": str(path), "error": str(exc)})

    years = {}
    for year in map(str, range(2020, 2027)):
        item = by_year.get(year, {"files": 0, "rows": 0, "dates": []})
        dates = sorted(set(item["dates"]))
        years[year] = {
            "files": item["files"],
            "rows": item["rows"],
            "unique_trading_dates": len(dates),
            "first_date": dates[0] if dates else None,
            "last_date": dates[-1] if dates else None,
            "status": "data_present" if dates else "missing",
        }

    report_path = args.root / "coverage_report.json"
    previous_report = {}
    if report_path.exists():
        try:
            previous_report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous_report = {}

    # Daily validation refreshes the committed archive counts but must not
    # erase independently profiled external candidates and licensing caveats.
    report = {
        "generated_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "validation": "passed" if not errors else "failed",
        "calendar_coverage_verified": False,
        "coverage_percent": None,
        "coverage_note": previous_report.get(
            "coverage_note",
            "No percentage is claimed until compared with an authoritative HNX session calendar.",
        ),
        "years": years,
        "errors": errors,
    }
    for key in ("external_sources", "profiles"):
        if key in previous_report:
            report[key] = previous_report[key]
    args.root.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
