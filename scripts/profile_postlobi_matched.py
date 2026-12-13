#!/usr/bin/env python3
"""Profile pinned PostLOBI HERMES matched-trade Parquet files by year/month/day."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import duckdb


def sql_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def choose(columns: set[str], *names: str) -> str | None:
    for name in names:
        if name in columns:
            return name
    return None


def profile(root: Path, output_dir: Path, revision: str) -> dict[str, Any]:
    pattern = root / "HERMES_DATA_ROOT" / "merged" / "derivatives_matched" / "month=*.parquet"
    files = sorted(pattern.parent.glob("month=*.parquet"))
    if not files:
        raise FileNotFoundError(f"No matched-trade Parquet files found at {pattern}")

    con = duckdb.connect(database=":memory:")
    try:
        con.execute("SET threads=2")
        con.execute("SET preserve_insertion_order=false")
        con.execute("SET memory_limit='5GB'")
        con.execute("SET temp_directory='/tmp/duckdb-postlobi-profile'")
        file_list = "[" + ",".join(sql_string(str(path.resolve())) for path in files) + "]"
        columns_raw = con.execute(f"DESCRIBE SELECT * FROM read_parquet({file_list}, union_by_name=true)").fetchall()
        columns = [str(row[0]) for row in columns_raw]
        lookup = {name.lower() for name in columns}

        dt_col = choose(lookup, "datetime", "timestamp", "time")
        symbol_col = choose(lookup, "tickersymbol", "symbol", "contract")
        price_col = choose(lookup, "matched_price", "price", "matchprice")
        volume_col = choose(lookup, "matched_volume", "volume", "quantity", "matchqtty")
        missing = [
            field for field, value in (
                ("datetime", dt_col), ("tickersymbol", symbol_col), ("matched_price", price_col)
            ) if value is None
        ]
        if missing:
            raise ValueError(f"Could not identify required columns {missing}; schema={columns}")

        source_view = f"""
          SELECT
            CAST({dt_col} AS TIMESTAMP) AS ts,
            CAST({symbol_col} AS VARCHAR) AS symbol,
            TRY_CAST({price_col} AS DOUBLE) AS price,
            {f"TRY_CAST({volume_col} AS DOUBLE)" if volume_col else "NULL::DOUBLE"} AS volume
          FROM read_parquet({file_list}, union_by_name=true)
        """
        totals = con.execute(
            f"""
            SELECT COUNT(*),
                   COUNT(DISTINCT CAST(ts AS DATE)),
                   COUNT(DISTINCT symbol),
                   MIN(ts), MAX(ts),
                   COUNT(*) FILTER (WHERE ts IS NULL),
                   COUNT(*) FILTER (WHERE symbol IS NULL OR symbol = ''),
                   COUNT(*) FILTER (WHERE price IS NULL),
                   COUNT(*) FILTER (WHERE volume IS NULL)
            FROM ({source_view})
            """
        ).fetchone()

        year_rows = con.execute(
            f"""
            SELECT YEAR(ts), COUNT(*), COUNT(DISTINCT CAST(ts AS DATE)),
                   COUNT(DISTINCT symbol), MIN(ts), MAX(ts),
                   COUNT(*) FILTER (WHERE volume IS NULL)
            FROM ({source_view})
            GROUP BY 1 ORDER BY 1
            """
        ).fetchall()
        by_year = [
            {
                "year": int(r[0]), "rows": int(r[1]), "observed_dates": int(r[2]),
                "symbols": int(r[3]), "first_timestamp": str(r[4]),
                "last_timestamp": str(r[5]), "null_volume_rows": int(r[6]),
            }
            for r in year_rows
        ]

        month_rows = con.execute(
            f"""
            SELECT STRFTIME(CAST(ts AS DATE), '%Y-%m'), COUNT(*),
                   COUNT(DISTINCT CAST(ts AS DATE)), COUNT(DISTINCT symbol),
                   MIN(ts), MAX(ts)
            FROM ({source_view})
            GROUP BY 1 ORDER BY 1
            """
        ).fetchall()
        by_month = [
            {
                "month": str(r[0]), "rows": int(r[1]), "observed_dates": int(r[2]),
                "symbols": int(r[3]), "first_timestamp": str(r[4]), "last_timestamp": str(r[5]),
            }
            for r in month_rows
        ]

        day_rows = con.execute(
            f"""
            SELECT CAST(ts AS DATE), COUNT(*), COUNT(DISTINCT symbol),
                   MIN(ts), MAX(ts),
                   COUNT(*) FILTER (WHERE price IS NULL),
                   COUNT(*) FILTER (WHERE volume IS NULL)
            FROM ({source_view})
            GROUP BY 1 ORDER BY 1
            """
        ).fetchall()
        by_day = [
            {
                "date": str(r[0]), "rows": int(r[1]), "symbols": int(r[2]),
                "first_timestamp": str(r[3]), "last_timestamp": str(r[4]),
                "null_price_rows": int(r[5]), "null_volume_rows": int(r[6]),
            }
            for r in day_rows
        ]

        report = {
            "source_repository": "algotrade-plutus/PostLOBI",
            "source_revision": revision,
            "source_stream": "HERMES_DATA_ROOT/merged/derivatives_matched",
            "source_files": len(files),
            "source_file_bytes": sum(path.stat().st_size for path in files),
            "schema": columns,
            "identified_columns": {
                "datetime": dt_col, "symbol": symbol_col,
                "price": price_col, "volume": volume_col,
            },
            "overall": {
                "rows": int(totals[0]), "observed_dates": int(totals[1]),
                "symbols": int(totals[2]), "first_timestamp": str(totals[3]),
                "last_timestamp": str(totals[4]), "null_timestamp_rows": int(totals[5]),
                "empty_symbol_rows": int(totals[6]), "null_price_rows": int(totals[7]),
                "null_volume_rows": int(totals[8]),
            },
            "by_year": by_year,
            "by_month": by_month,
            "by_day": by_day,
            "coverage": {
                "calendar_coverage_verified": False,
                "coverage_percent": None,
                "note": (
                    "Observed trade dates only. Not an HNX session coverage percentage; "
                    "reconcile by-day dates with an authoritative HNX calendar."
                ),
            },
            "provenance_caveats": [
                "The upstream repository has no LICENSE file; redistribution rights are not verified.",
                "This is a separate source copy of HERMES matched data; it may overlap OBI/Hugging Face archives.",
                "Do not add its row counts to OBI counts until exact timestamp+contract+price overlap is measured.",
                "Source timestamps are timezone-naive; confirm Asia/Ho_Chi_Minh before use.",
            ],
        }

        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "POSTLOBI_MATCHED_TICK_PROFILE.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        with (output_dir / "POSTLOBI_MATCHED_TICK_BY_DAY.csv").open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            fields = ["date", "rows", "symbols", "first_timestamp", "last_timestamp", "null_price_rows", "null_volume_rows"]
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(by_day)
        return report
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("staging/postlobi"))
    parser.add_argument(
        "--manifest", type=Path,
        default=Path("sources/POSTLOBI_MATCHED_MANIFEST_2026-12-14.json"),
    )
    parser.add_argument("--output-dir", type=Path, default=Path("staging/postlobi-profile"))
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = profile(args.root, args.output_dir, manifest["source_revision"])
    print(json.dumps({
        "overall": report["overall"],
        "by_year": report["by_year"],
        "file_count": report["source_files"],
        "schema": report["schema"],
    }, indent=2))


if __name__ == "__main__":
    main()
