#!/usr/bin/env python3
"""Memory-bounded daily overlap audit: OBI matched events vs HF daily CSV files.

Reads one compressed HF contract-day file at a time and compares it with OBI
rows for the same date and contract. Exact keys are duplicate indicators only,
not proof of a common exchange execution ID. Raw files are never modified.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import duckdb

try:
    from scripts.profile_algotrade_obi_coverage import locate_raw_root
except ImportError:
    from profile_algotrade_obi_coverage import locate_raw_root


FILE_RE = re.compile(r"^(?P<symbol>[A-Za-z0-9]+)_(?P<day>\d{8})\.csv\.gz$")


def sql_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def audit(
    raw_root: Path,
    hf_root: Path,
    output: Path,
    start_day: date = date(2025, 9, 15),
    end_day: date = date(2026, 6, 23),
) -> dict[str, Any]:
    raw_root = locate_raw_root(raw_root)
    matched_glob = raw_root / "merged" / "derivatives_matched" / "*.parquet"
    if not list(matched_glob.parent.glob("*.parquet")):
        raise FileNotFoundError(f"No OBI matched Parquet files at {matched_glob}")

    hf_files = []
    for year_dir in (hf_root / "2025", hf_root / "2026"):
        if not year_dir.exists():
            continue
        for path in year_dir.glob("*.csv.gz"):
            match = FILE_RE.match(path.name)
            if not match:
                continue
            day = datetime.strptime(match.group("day"), "%Y%m%d").date()
            if start_day <= day <= end_day:
                hf_files.append((day, match.group("symbol"), path))
    hf_files.sort(key=lambda item: (item[0], item[1]))
    if not hf_files:
        raise FileNotFoundError(
            f"No daily HF CSV.GZ files between {start_day} and {end_day}"
        )

    con = duckdb.connect(database=":memory:")
    try:
        con.execute("SET threads=1")
        con.execute("SET preserve_insertion_order=false")
        con.execute("SET memory_limit='5GB'")
        con.execute("SET temp_directory='/tmp/duckdb-obi-hf-overlap'")
        con.execute("SET max_temp_directory_size='30GB'")

        obi_pattern = sql_string(str(matched_glob))
        con.execute(
            f"""
            CREATE TEMP TABLE obi_overlap AS
            SELECT
              CAST(datetime AS TIMESTAMP) AS ts,
              CAST(tickersymbol AS VARCHAR) AS symbol,
              TRY_CAST(matched_price AS DOUBLE) AS price,
              TRY_CAST(matched_volume AS DOUBLE) AS volume
            FROM read_parquet({obi_pattern})
            WHERE CAST(datetime AS DATE) BETWEEN DATE '{start_day.isoformat()}'
                                             AND DATE '{end_day.isoformat()}'
            """
        )
        obi_totals = con.execute(
            """
            SELECT COUNT(*),
                   COUNT(DISTINCT CAST(ts AS DATE)),
                   MIN(ts), MAX(ts),
                   COUNT(*) FILTER (WHERE price IS NULL),
                   COUNT(*) FILTER (WHERE volume IS NULL),
                   COUNT(DISTINCT symbol)
            FROM obi_overlap
            """
        ).fetchone()

        by_year: dict[str, dict[str, int]] = defaultdict(
            lambda: {
                "hf_files": 0,
                "hf_rows": 0,
                "obi_rows_for_matched_contract_days": 0,
                "exact_timestamp_symbol_price_keys": 0,
                "exact_timestamp_symbol_price_volume_keys": 0,
            }
        )
        seen_hf_dates: set[str] = set()
        shared_dates: set[str] = set()
        exact_price_keys = 0
        exact_full_keys = 0
        hf_rows_total = 0
        hf_null_timestamp = 0
        hf_null_price = 0
        hf_null_volume = 0
        hf_empty_symbol = 0
        hf_unique_keys = 0
        obi_unique_keys_for_hf_contract_days = 0
        hf_first = None
        hf_last = None
        per_file: list[dict[str, Any]] = []

        for day, symbol, path in hf_files:
            day_s = day.isoformat()
            year = str(day.year)
            seen_hf_dates.add(day_s)
            target = sql_string(str(path.resolve()))
            symbol_sql = sql_string(symbol)
            date_sql = f"DATE '{day_s}'"

            con.execute(
                f"""
                CREATE OR REPLACE TEMP TABLE hf_day AS
                SELECT
                  TRY_CAST(DateTime AS TIMESTAMP) AS ts,
                  {symbol_sql}::VARCHAR AS symbol,
                  TRY_CAST(Price AS DOUBLE) AS price,
                  TRY_CAST(Volume AS DOUBLE) AS volume
                FROM read_csv_auto({target}, union_by_name=true)
                """
            )
            hf_stats = con.execute(
                """
                SELECT COUNT(*), MIN(ts), MAX(ts),
                       COUNT(*) FILTER (WHERE ts IS NULL),
                       COUNT(*) FILTER (WHERE price IS NULL),
                       COUNT(*) FILTER (WHERE volume IS NULL),
                       COUNT(*) FILTER (WHERE symbol = '')
                FROM hf_day
                """
            ).fetchone()

            hf_file_rows = int(hf_stats[0])
            hf_unique = int(con.execute(
                """
                SELECT COUNT(*) FROM (
                  SELECT DISTINCT ts, symbol, price
                  FROM hf_day WHERE ts IS NOT NULL AND price IS NOT NULL
                )
                """
            ).fetchone()[0])
            obi_day_rows = int(con.execute(
                f"""
                SELECT COUNT(*) FROM obi_overlap
                WHERE CAST(ts AS DATE) = {date_sql} AND symbol = {symbol_sql}
                """
            ).fetchone()[0])
            obi_unique = int(con.execute(
                f"""
                SELECT COUNT(*) FROM (
                  SELECT DISTINCT ts, symbol, price
                  FROM obi_overlap
                  WHERE CAST(ts AS DATE) = {date_sql}
                    AND symbol = {symbol_sql} AND price IS NOT NULL
                )
                """
            ).fetchone()[0])

            match_price = int(con.execute(
                f"""
                SELECT COUNT(*) FROM (
                  SELECT DISTINCT ts, symbol, price
                  FROM hf_day WHERE ts IS NOT NULL AND price IS NOT NULL
                ) h
                INNER JOIN (
                  SELECT DISTINCT ts, symbol, price
                  FROM obi_overlap
                  WHERE CAST(ts AS DATE) = {date_sql}
                    AND symbol = {symbol_sql} AND price IS NOT NULL
                ) o USING (ts, symbol, price)
                """
            ).fetchone()[0])
            match_full = int(con.execute(
                f"""
                SELECT COUNT(*) FROM (
                  SELECT DISTINCT ts, symbol, price, volume
                  FROM hf_day
                  WHERE ts IS NOT NULL AND price IS NOT NULL AND volume IS NOT NULL
                ) h
                INNER JOIN (
                  SELECT DISTINCT ts, symbol, price, volume
                  FROM obi_overlap
                  WHERE CAST(ts AS DATE) = {date_sql}
                    AND symbol = {symbol_sql}
                    AND price IS NOT NULL AND volume IS NOT NULL
                ) o USING (ts, symbol, price, volume)
                """
            ).fetchone()[0])

            if obi_day_rows:
                shared_dates.add(day_s)
            hf_rows_total += hf_file_rows
            hf_null_timestamp += int(hf_stats[3])
            hf_null_price += int(hf_stats[4])
            hf_null_volume += int(hf_stats[5])
            hf_empty_symbol += int(hf_stats[6])
            hf_unique_keys += hf_unique
            obi_unique_keys_for_hf_contract_days += obi_unique
            exact_price_keys += match_price
            exact_full_keys += match_full
            hf_first = min(hf_first, hf_stats[1]) if hf_first is not None else hf_stats[1]
            hf_last = max(hf_last, hf_stats[2]) if hf_last is not None else hf_stats[2]

            year_stats = by_year[year]
            year_stats["hf_files"] += 1
            year_stats["hf_rows"] += hf_file_rows
            year_stats["obi_rows_for_matched_contract_days"] += obi_day_rows
            year_stats["exact_timestamp_symbol_price_keys"] += match_price
            year_stats["exact_timestamp_symbol_price_volume_keys"] += match_full
            per_file.append({
                "date": day_s,
                "symbol": symbol,
                "hf_rows": hf_file_rows,
                "obi_rows": obi_day_rows,
                "hf_unique_timestamp_symbol_price_keys": hf_unique,
                "obi_unique_timestamp_symbol_price_keys": obi_unique,
                "exact_timestamp_symbol_price_keys": match_price,
                "exact_timestamp_symbol_price_volume_keys": match_full,
            })
            con.execute("DROP TABLE hf_day")

        hf_obi_contract_day_rows = sum(
            x["obi_rows_for_matched_contract_days"] for x in by_year.values()
        )
        result = {
            "audit": "memory-bounded daily exact-key overlap diagnostic",
            "hf_root": str(hf_root),
            "obi_raw_root": str(raw_root),
            "overlap_period": [start_day.isoformat(), end_day.isoformat()],
            "hf_files": len(hf_files),
            "hf": {
                "rows": hf_rows_total,
                "distinct_dates": len(seen_hf_dates),
                "first_timestamp": str(hf_first),
                "last_timestamp": str(hf_last),
                "null_or_unparsed_timestamp_rows": hf_null_timestamp,
                "empty_symbol_rows": hf_empty_symbol,
                "null_price_rows": hf_null_price,
                "null_volume_rows": hf_null_volume,
                "unique_timestamp_symbol_price_keys": hf_unique_keys,
            },
            "obi": {
                "rows": int(obi_totals[0]),
                "distinct_dates": int(obi_totals[1]),
                "first_timestamp": str(obi_totals[2]),
                "last_timestamp": str(obi_totals[3]),
                "null_price_rows": int(obi_totals[4]),
                "null_volume_rows": int(obi_totals[5]),
                "distinct_symbols": int(obi_totals[6]),
                "rows_for_HF_observed_contract_days": hf_obi_contract_day_rows,
                "unique_timestamp_symbol_price_keys_for_HF_contract_days": obi_unique_keys_for_hf_contract_days,
            },
            "shared_observed_dates": len(shared_dates),
            "exact_timestamp_symbol_price_keys": exact_price_keys,
            "exact_key_fraction_of_hf_unique_keys": (
                round(exact_price_keys / hf_unique_keys, 8) if hf_unique_keys else None
            ),
            "exact_key_fraction_of_obi_unique_keys_for_hf_contract_days": (
                round(exact_price_keys / obi_unique_keys_for_hf_contract_days, 8)
                if obi_unique_keys_for_hf_contract_days else None
            ),
            "exact_timestamp_symbol_price_volume_keys": exact_full_keys,
            "by_year": dict(by_year),
            "per_contract_day": per_file,
            "interpretation": [
                "Exact timestamp+contract+price overlap is a duplicate indicator, not a unique exchange execution ID.",
                "Do not sum source row counts; keep sources separate until contract, timezone and event semantics are confirmed.",
                "matched_volume is null in many OBI rows; the full price+volume key comparison is incomplete.",
                "No prices or volumes are modified by this audit.",
            ],
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return result
    finally:
        con.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, default=Path("staging/algotrade-obi-data/unpacked"))
    parser.add_argument("--hf-root", type=Path, default=Path("data"))
    parser.add_argument("--output", type=Path, default=Path("staging/obi-profile/OBI_HF_OVERLAP_AUDIT.json"))
    args = parser.parse_args()
    result = audit(args.raw_root, args.hf_root, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
