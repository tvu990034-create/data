#!/usr/bin/env python3
"""Profile pinned AlgoTrade OBI trade ticks by year/month/day.

Only metadata is written. The upstream archive and year partitions stay local
because redistribution rights have not been verified.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import duckdb


def q(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def locate_raw_root(path: Path) -> Path:
    """Accept either the raw root or an extraction directory containing it."""
    direct = path / "merged" / "derivatives_matched"
    if direct.exists() and any(direct.glob("*.parquet")):
        return path
    candidates = []
    if path.exists():
        for directory in path.rglob("derivatives_matched"):
            if directory.is_dir() and directory.parent.name == "merged" and any(directory.glob("*.parquet")):
                candidates.append(directory.parent.parent.resolve())
    unique = sorted(set(candidates))
    if len(unique) != 1:
        raise FileNotFoundError(
            f"Expected one OBI raw root under {path}, found: {[str(x) for x in unique]}"
        )
    return unique[0]


def profile(raw_root: Path, output_dir: Path) -> dict[str, Any]:
    raw_root = locate_raw_root(raw_root)
    print(f"Using OBI raw data root: {raw_root}")
    matched_glob = raw_root / "merged" / "derivatives_matched" / "*.parquet"
    if not matched_glob.parent.exists() or not list(matched_glob.parent.glob("*.parquet")):
        raise FileNotFoundError(f"No matched trade Parquet files at {matched_glob}")

    output_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(database=":memory:")
    try:
        source = q(str(matched_glob))
        overall = con.execute(
            f"""
            SELECT
              COUNT(*) AS rows,
              MIN(datetime) AS first_timestamp,
              MAX(datetime) AS last_timestamp,
              COUNT(DISTINCT CAST(datetime AS DATE)) AS distinct_dates,
              COUNT(DISTINCT tickersymbol) AS distinct_symbols,
              COUNT(*) FILTER (WHERE matched_price IS NULL) AS null_price_rows,
              COUNT(*) FILTER (WHERE matched_volume IS NULL) AS null_volume_rows
            FROM read_parquet({source})
            """
        ).fetchone()
        totals = {
            "rows": int(overall[0]),
            "first_timestamp": str(overall[1]),
            "last_timestamp": str(overall[2]),
            "distinct_dates": int(overall[3]),
            "distinct_symbols": int(overall[4]),
            "null_price_rows": int(overall[5]),
            "null_volume_rows": int(overall[6]),
        }

        by_year_raw = con.execute(
            f"""
            SELECT
              YEAR(datetime) AS year,
              COUNT(*) AS rows,
              COUNT(DISTINCT CAST(datetime AS DATE)) AS distinct_dates,
              MIN(datetime) AS first_timestamp,
              MAX(datetime) AS last_timestamp,
              COUNT(DISTINCT tickersymbol) AS distinct_symbols,
              COUNT(*) FILTER (WHERE matched_volume IS NULL) AS null_volume_rows
            FROM read_parquet({source})
            GROUP BY 1 ORDER BY 1
            """
        ).fetchall()
        by_year = [
            {
                "year": int(r[0]), "rows": int(r[1]), "distinct_dates": int(r[2]),
                "first_timestamp": str(r[3]), "last_timestamp": str(r[4]),
                "distinct_symbols": int(r[5]), "null_volume_rows": int(r[6]),
            }
            for r in by_year_raw
        ]

        by_month_raw = con.execute(
            f"""
            SELECT
              STRFTIME(CAST(datetime AS DATE), '%Y-%m') AS month,
              COUNT(*) AS rows,
              COUNT(DISTINCT CAST(datetime AS DATE)) AS distinct_dates,
              MIN(datetime) AS first_timestamp,
              MAX(datetime) AS last_timestamp
            FROM read_parquet({source})
            GROUP BY 1 ORDER BY 1
            """
        ).fetchall()
        by_month = [
            {
                "month": str(r[0]), "rows": int(r[1]), "distinct_dates": int(r[2]),
                "first_timestamp": str(r[3]), "last_timestamp": str(r[4]),
            }
            for r in by_month_raw
        ]

        daily_raw = con.execute(
            f"""
            SELECT
              CAST(datetime AS DATE) AS trading_date,
              COUNT(*) AS rows,
              MIN(datetime) AS first_timestamp,
              MAX(datetime) AS last_timestamp,
              COUNT(DISTINCT tickersymbol) AS distinct_symbols
            FROM read_parquet({source})
            GROUP BY 1 ORDER BY 1
            """
        ).fetchall()
        by_day = [
            {
                "trading_date": str(r[0]), "rows": int(r[1]),
                "first_timestamp": str(r[2]), "last_timestamp": str(r[3]),
                "distinct_symbols": int(r[4]),
            }
            for r in daily_raw
        ]

        gap = con.execute(
            f"""
            SELECT
              COUNT(*) AS rows,
              COUNT(DISTINCT CAST(datetime AS DATE)) AS distinct_dates,
              MIN(datetime) AS first_timestamp,
              MAX(datetime) AS last_timestamp,
              COUNT(DISTINCT tickersymbol) AS distinct_symbols
            FROM read_parquet({source})
            WHERE CAST(datetime AS DATE) BETWEEN DATE '2025-04-29' AND DATE '2025-09-14'
            """
        ).fetchone()
        gap_result = {
            "interval_inclusive": ["2025-04-29", "2025-09-14"],
            "rows": int(gap[0]),
            "distinct_dates": int(gap[1]),
            "first_timestamp": str(gap[2]) if gap[2] is not None else None,
            "last_timestamp": str(gap[3]) if gap[3] is not None else None,
            "distinct_symbols": int(gap[4]),
            "covered_months_with_rows": [
                item["month"] for item in by_month
                if "2025-04" <= item["month"] <= "2025-09"
            ],
        }

        report = {
            "source": "kotorii1/algotrade-obi-data",
            "revision": "5b7973e3bdbea1c599267ec77aa2dad934ed1242",
            "stream": "derivatives_matched",
            "overall": totals,
            "by_year": by_year,
            "by_month": by_month,
            "interval_audit": gap_result,
            "interpretation": {
                "calendar_coverage_percent": None,
                "calendar_coverage_verified": False,
                "note": (
                    "Counts reflect observed matched-trade dates only. They are not "
                    "an HNX calendar coverage percentage. Check the date-level file "
                    "against the official HNX session calendar before claiming 100%."
                ),
            },
            "source_quality": {
                "null_price_rows": totals["null_price_rows"],
                "null_volume_rows": totals["null_volume_rows"],
                "volume_semantics": "unresolved; do not infer or fill",
                "timezone": "source timestamps are timezone-naive; upstream project assumes Asia/Ho_Chi_Minh",
            },
        }
        (output_dir / "OBI_TICK_COVERAGE_PROFILE.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        write_csv(output_dir / "OBI_TICK_BY_YEAR.csv", by_year)
        write_csv(output_dir / "OBI_TICK_BY_MONTH.csv", by_month)
        write_csv(output_dir / "OBI_TICK_BY_DAY.csv", by_day)
        return report
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw-root", type=Path,
        default=Path("staging/algotrade-obi-data/unpacked"),
    )
    parser.add_argument("--output-dir", type=Path, default=Path("staging/obi-profile"))
    args = parser.parse_args()
    result = profile(args.raw_root, args.output_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
