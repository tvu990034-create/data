#!/usr/bin/env python3
"""Audit exact event-key overlap between PostLOBI monthly Parquet and Group7 CSVs.

Key: timestamp + contract symbol + price rounded to one VN30F tick (0.1).
This identifies likely shared events but is not an exchange execution ID.
Sources remain separate and are never merged or rewritten.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import duckdb


def sql_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def audit(postlobi_root: Path, candidate_root: Path, output: Path) -> dict[str, Any]:
    post_dir = postlobi_root / "HERMES_DATA_ROOT" / "merged" / "derivatives_matched"
    post_files = sorted(post_dir.glob("month=2021-*.parquet")) + sorted(post_dir.glob("month=2022-*.parquet"))
    if len(post_files) != 24:
        raise FileNotFoundError(f"Expected 24 PostLOBI monthly files for 2021-2022; found {len(post_files)}")

    con = duckdb.connect(database=":memory:")
    try:
        con.execute("SET threads=1")
        con.execute("SET preserve_insertion_order=false")
        con.execute("SET memory_limit='5GB'")
        con.execute("SET temp_directory='/tmp/duckdb-postlobi-group7-overlap'")
        con.execute("SET max_temp_directory_size='20GB'")

        results: list[dict[str, Any]] = []
        for post_file in post_files:
            month = post_file.stem.split("=", 1)[1]
            year, month_num = month.split("-", 1)
            group_file = candidate_root / year / "tick_candidates" / "group7" / f"GROUP7_{month}.csv.gz"
            if not group_file.is_file():
                results.append({
                    "month": month,
                    "postlobi_file_bytes": post_file.stat().st_size,
                    "group7_file_present": False,
                    "postlobi_rows": 0,
                    "group7_rows": 0,
                    "exact_shared_keys": 0,
                    "group7_unique_keys_not_in_postlobi": 0,
                    "postlobi_unique_keys_not_in_group7": 0,
                    "status": "group7_file_missing",
                })
                continue

            post_path = sql_string(str(post_file.resolve()))
            group_path = sql_string(str(group_file.resolve()))
            con.execute(
                f"""
                CREATE OR REPLACE TEMP TABLE post_keys AS
                SELECT
                  CAST(datetime AS TIMESTAMP) AS ts,
                  CAST(tickersymbol AS VARCHAR) AS symbol,
                  CAST(ROUND(TRY_CAST(matched_price AS DOUBLE) * 10) / 10 AS DECIMAL(18,1)) AS price
                FROM read_parquet({post_path})
                WHERE datetime IS NOT NULL AND tickersymbol IS NOT NULL
                  AND TRY_CAST(matched_price AS DOUBLE) IS NOT NULL
                """
            )
            con.execute(
                f"""
                CREATE OR REPLACE TEMP TABLE group_keys AS
                SELECT
                  TRY_CAST(datetime AS TIMESTAMP) AS ts,
                  CAST(tickersymbol AS VARCHAR) AS symbol,
                  CAST(ROUND(TRY_CAST(price AS DOUBLE) * 10) / 10 AS DECIMAL(18,1)) AS price
                FROM read_csv_auto({group_path}, compression='gzip', union_by_name=true)
                WHERE TRY_CAST(datetime AS TIMESTAMP) IS NOT NULL
                  AND tickersymbol IS NOT NULL
                  AND TRY_CAST(price AS DOUBLE) IS NOT NULL
                """
            )

            counts = con.execute(
                """
                SELECT
                  (SELECT COUNT(*) FROM post_keys),
                  (SELECT COUNT(*) FROM group_keys),
                  (SELECT COUNT(*) FROM (SELECT DISTINCT ts,symbol,price FROM post_keys)),
                  (SELECT COUNT(*) FROM (SELECT DISTINCT ts,symbol,price FROM group_keys)),
                  (SELECT COUNT(*) FROM (
                    SELECT DISTINCT ts,symbol,price FROM post_keys
                    INTERSECT
                    SELECT DISTINCT ts,symbol,price FROM group_keys
                  ))
                """
            ).fetchone()
            post_rows, group_rows, post_distinct, group_distinct, shared = map(int, counts)
            results.append({
                "month": month,
                "postlobi_file_bytes": post_file.stat().st_size,
                "group7_file_bytes": group_file.stat().st_size,
                "group7_file_present": True,
                "postlobi_rows": post_rows,
                "group7_rows": group_rows,
                "postlobi_distinct_keys": post_distinct,
                "group7_distinct_keys": group_distinct,
                "exact_shared_keys": shared,
                "group7_unique_keys_not_in_postlobi": group_distinct - shared,
                "postlobi_unique_keys_not_in_group7": post_distinct - shared,
                "shared_fraction_of_group7_keys": round(shared / group_distinct, 8) if group_distinct else None,
                "shared_fraction_of_postlobi_keys": round(shared / post_distinct, 8) if post_distinct else None,
                "status": "profiled",
            })

        by_year: dict[str, dict[str, int]] = {}
        for year in ("2021", "2022"):
            rows = [r for r in results if r["month"].startswith(year)]
            by_year[year] = {
                "postlobi_rows": sum(r["postlobi_rows"] for r in rows),
                "group7_rows": sum(r["group7_rows"] for r in rows),
                "postlobi_distinct_keys": sum(r.get("postlobi_distinct_keys", 0) for r in rows),
                "group7_distinct_keys": sum(r.get("group7_distinct_keys", 0) for r in rows),
                "exact_shared_keys": sum(r["exact_shared_keys"] for r in rows),
                "group7_unique_keys_not_in_postlobi": sum(r["group7_unique_keys_not_in_postlobi"] for r in rows),
                "postlobi_unique_keys_not_in_group7": sum(r["postlobi_unique_keys_not_in_group7"] for r in rows),
                "observed_months": sum(1 for r in rows if r["postlobi_rows"] > 0),
            }

        totals = {
            key: sum(item[key] for item in by_year.values())
            for key in (
                "postlobi_rows", "group7_rows", "postlobi_distinct_keys",
                "group7_distinct_keys", "exact_shared_keys",
                "group7_unique_keys_not_in_postlobi",
                "postlobi_unique_keys_not_in_group7",
            )
        }
        result = {
            "audit": "PostLOBI versus Group7 exact timestamp+contract+price overlap",
            "key_definition": [
                "timestamp cast to naive TIMESTAMP",
                "contract symbol string",
                "price rounded to one 0.1 VN30F tick",
            ],
            "postlobi_source": "algotrade-plutus/PostLOBI@a12ff80bada3f48dc251eaec37913d3d9f1f0dab",
            "group7_source": "candidate archive imported from public Google Drive",
            "period": ["2021-01", "2022-12"],
            "by_year": by_year,
            "totals": totals,
            "shared_fraction_of_group7_unique_keys": (
                round(totals["exact_shared_keys"] / totals["group7_distinct_keys"], 8)
                if totals["group7_distinct_keys"] else None
            ),
            "shared_fraction_of_postlobi_unique_keys": (
                round(totals["exact_shared_keys"] / totals["postlobi_distinct_keys"], 8)
                if totals["postlobi_distinct_keys"] else None
            ),
            "by_month": results,
            "caveats": [
                "Exact time+symbol+price matches are a duplicate indicator, not a unique exchange execution ID.",
                "Same-time same-price executions may be separate trades; conversely, timezone or timestamp precision differences may hide true overlap.",
                "The sources share similar first timestamps and likely have common HERMES/AlgoTrade provenance; keep original source records separate.",
                "Group7 quantity is missing for some rows; quantity is not part of the overlap key.",
                "No HNX calendar coverage percentage is inferred.",
            ],
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postlobi-root", type=Path, default=Path("staging/postlobi"))
    parser.add_argument("--candidate-root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("staging/postlobi-profile/POSTLOBI_GROUP7_OVERLAP_AUDIT.json"))
    args = parser.parse_args()
    result = audit(args.postlobi_root, args.candidate_root, args.output)
    print(json.dumps({"by_year": result["by_year"], "totals": result["totals"]}, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
