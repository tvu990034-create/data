#!/usr/bin/env python3
"""Compare the OBI matched stream with the per-day Hugging Face trade CSV mirror.

This is an exact-key duplicate diagnostic, not proof that a matched pair is the
same exchange execution. It never sums the two sources or alters raw data.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import duckdb

try:
    from scripts.profile_algotrade_obi_coverage import locate_raw_root
except ImportError:
    from profile_algotrade_obi_coverage import locate_raw_root


def sql_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def audit(raw_root: Path, hf_root: Path, output: Path) -> dict[str, Any]:
    raw_root = locate_raw_root(raw_root)
    hf_files = sorted(
        list((hf_root / "2025").glob("*.csv.gz"))
        + list((hf_root / "2026").glob("*.csv.gz"))
    )
    if not hf_files:
        raise FileNotFoundError(f"No daily HF CSV.GZ files under {hf_root}/2025 or 2026")

    hf_list = "[" + ",".join(sql_string(str(p.resolve())) for p in hf_files) + "]"
    obi_glob = raw_root / "merged" / "derivatives_matched" / "*.parquet"
    if not list(obi_glob.parent.glob("*.parquet")):
        raise FileNotFoundError(f"No OBI matched Parquet files at {obi_glob}")

    con = duckdb.connect(database=":memory:")
    try:
        con.execute(
            f"""
            CREATE TEMP VIEW hf AS
            SELECT
              TRY_CAST(DateTime AS TIMESTAMP) AS ts,
              regexp_extract(filename, '([^/]+)_[0-9]{{8}}[.]csv[.]gz$', 1) AS symbol,
              TRY_CAST(Price AS DOUBLE) AS price,
              TRY_CAST(Volume AS DOUBLE) AS volume,
              CAST(MarketOrderType AS VARCHAR) AS market_order_type
            FROM read_csv_auto({hf_list}, filename=true, union_by_name=true)
            """
        )
        con.execute(
            f"""
            CREATE TEMP VIEW obi AS
            SELECT
              CAST(datetime AS TIMESTAMP) AS ts,
              CAST(tickersymbol AS VARCHAR) AS symbol,
              TRY_CAST(matched_price AS DOUBLE) AS price,
              TRY_CAST(matched_volume AS DOUBLE) AS volume
            FROM read_parquet({sql_string(str(obi_glob))})
            WHERE CAST(datetime AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
            """
        )

        hf = con.execute(
            """
            SELECT COUNT(*), COUNT(DISTINCT CAST(ts AS DATE)),
                   MIN(ts), MAX(ts),
                   COUNT(*) FILTER (WHERE ts IS NULL),
                   COUNT(*) FILTER (WHERE symbol = ''),
                   COUNT(*) FILTER (WHERE price IS NULL),
                   COUNT(*) FILTER (WHERE volume IS NULL)
            FROM hf
            WHERE CAST(ts AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
            """
        ).fetchone()
        obi = con.execute(
            """
            SELECT COUNT(*), COUNT(DISTINCT CAST(ts AS DATE)),
                   MIN(ts), MAX(ts),
                   COUNT(*) FILTER (WHERE price IS NULL),
                   COUNT(*) FILTER (WHERE volume IS NULL)
            FROM obi
            """
        ).fetchone()

        hf_keys = con.execute(
            """
            SELECT COUNT(*) FROM (
              SELECT DISTINCT ts, symbol, price FROM hf
              WHERE CAST(ts AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
                AND ts IS NOT NULL AND symbol <> '' AND price IS NOT NULL
            )
            """
        ).fetchone()[0]
        obi_keys = con.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT ts, symbol, price FROM obi WHERE price IS NOT NULL)"
        ).fetchone()[0]
        exact_keys = con.execute(
            """
            SELECT COUNT(*) FROM (
              SELECT DISTINCT ts, symbol, price FROM hf
              WHERE CAST(ts AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
                AND ts IS NOT NULL AND symbol <> '' AND price IS NOT NULL
            ) h
            INNER JOIN (
              SELECT DISTINCT ts, symbol, price FROM obi WHERE price IS NOT NULL
            ) o USING (ts, symbol, price)
            """
        ).fetchone()[0]
        hf_full_keys = con.execute(
            """
            SELECT COUNT(*) FROM (
              SELECT DISTINCT ts, symbol, price, volume FROM hf
              WHERE CAST(ts AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
                AND ts IS NOT NULL AND symbol <> '' AND price IS NOT NULL AND volume IS NOT NULL
            ) h
            INNER JOIN (
              SELECT DISTINCT ts, symbol, price, volume FROM obi
              WHERE price IS NOT NULL AND volume IS NOT NULL
            ) o USING (ts, symbol, price, volume)
            """
        ).fetchone()[0]

        date_overlap = con.execute(
            """
            SELECT COUNT(*) FROM (
              SELECT DISTINCT CAST(ts AS DATE) AS d FROM hf
              WHERE CAST(ts AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
            ) h
            INNER JOIN (
              SELECT DISTINCT CAST(ts AS DATE) AS d FROM obi
            ) o USING (d)
            """
        ).fetchone()[0]

        by_contract = con.execute(
            """
            SELECT h.symbol, h.hf_rows, COALESCE(o.obi_rows, 0) AS obi_rows,
                   COALESCE(m.match_keys, 0) AS exact_timestamp_symbol_price_keys
            FROM (
              SELECT symbol, COUNT(*) AS hf_rows
              FROM hf
              WHERE CAST(ts AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
              GROUP BY 1
            ) h
            LEFT JOIN (
              SELECT symbol, COUNT(*) AS obi_rows FROM obi GROUP BY 1
            ) o USING (symbol)
            LEFT JOIN (
              SELECT symbol, COUNT(*) AS match_keys FROM (
                SELECT DISTINCT ts, symbol, price FROM hf
                WHERE CAST(ts AS DATE) BETWEEN DATE '2025-09-15' AND DATE '2026-06-23'
                  AND ts IS NOT NULL AND symbol <> '' AND price IS NOT NULL
              ) h
              INNER JOIN (
                SELECT DISTINCT ts, symbol, price FROM obi WHERE price IS NOT NULL
              ) o USING (ts, symbol, price)
              GROUP BY 1
            ) m USING (symbol)
            ORDER BY 1
            """
        ).fetchall()

        result = {
            "audit": "exact event-key overlap diagnostic",
            "hf_root": str(hf_root),
            "obi_raw_root": str(raw_root),
            "hf_files": len(hf_files),
            "overlap_period": ["2025-09-15", "2026-06-23"],
            "hf": {
                "rows": int(hf[0]),
                "distinct_dates": int(hf[1]),
                "first_timestamp": str(hf[2]),
                "last_timestamp": str(hf[3]),
                "null_or_unparsed_timestamp_rows": int(hf[4]),
                "empty_symbol_rows": int(hf[5]),
                "null_price_rows": int(hf[6]),
                "null_volume_rows": int(hf[7]),
                "unique_timestamp_symbol_price_keys": int(hf_keys),
            },
            "obi": {
                "rows": int(obi[0]),
                "distinct_dates": int(obi[1]),
                "first_timestamp": str(obi[2]),
                "last_timestamp": str(obi[3]),
                "null_price_rows": int(obi[4]),
                "null_volume_rows": int(obi[5]),
                "unique_timestamp_symbol_price_keys": int(obi_keys),
            },
            "shared_observed_dates": int(date_overlap),
            "exact_timestamp_symbol_price_keys": int(exact_keys),
            "exact_key_fraction_of_hf_unique_keys": (
                round(int(exact_keys) / int(hf_keys), 8) if hf_keys else None
            ),
            "exact_key_fraction_of_obi_unique_keys": (
                round(int(exact_keys) / int(obi_keys), 8) if obi_keys else None
            ),
            "exact_timestamp_symbol_price_volume_keys": int(hf_full_keys),
            "by_contract": [
                {
                    "symbol": str(row[0]),
                    "hf_rows": int(row[1]),
                    "obi_rows": int(row[2]),
                    "exact_timestamp_symbol_price_keys": int(row[3]),
                }
                for row in by_contract
            ],
            "interpretation": [
                "Exact timestamp+contract+price overlap is a duplicate indicator, not a unique exchange execution ID.",
                "Do not sum source row counts; keep source files separate until contract, timezone and event semantics are confirmed.",
                "matched_volume is null in many OBI rows; a full-key volume comparison is therefore incomplete.",
                "No price or volume values are modified by this audit.",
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
    main()
