#!/usr/bin/env python3
"""Partition the pinned AlgoTrade archive into year folders using DuckDB.

Outputs are local-only (git-ignored) Parquet files under data/YYYY/algotrade_obi/.
The raw extracted archive remains untouched under data/external/.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

import duckdb

STREAMS = {
    "derivatives_matched": "merged/derivatives_matched/*.parquet",
    "derivatives_orderbook": "merged/derivatives_orderbook/*.parquet",
    "derivatives_orderbook_size": "merged/derivatives_orderbook_size/*.parquet",
    "underlying_vn30": "merged/underlying_vn30/*.parquet",
}


def sql_string(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--raw-root",
        type=Path,
        default=Path("data/external/algotrade-obi-data/unpacked/data/raw"),
    )
    parser.add_argument("--output-root", type=Path, default=Path("data"))
    parser.add_argument("--years", default="2023-2026", help="Inclusive range, e.g. 2023-2026")
    parser.add_argument(
        "--streams",
        nargs="+",
        choices=sorted(STREAMS),
        default=list(STREAMS),
    )
    args = parser.parse_args()

    try:
        first_year, last_year = (int(x) for x in args.years.split("-", 1))
    except Exception as exc:
        parser.error(f"Invalid --years value: {exc}")
    if first_year > last_year or first_year < 2020 or last_year > 2035:
        parser.error("--years must be a valid ascending year range")

    connection = duckdb.connect(database=":memory:")
    records: list[dict] = []
    try:
        for stream_name in args.streams:
            pattern = args.raw_root / STREAMS[stream_name]
            if not pattern.parent.exists() or not list(pattern.parent.glob("*.parquet")):
                raise FileNotFoundError(
                    f"No Parquet files found for {stream_name}: {pattern}"
                )
            pattern_sql = sql_string(str(pattern))
            overview = connection.execute(
                f"SELECT COUNT(*), MIN(datetime), MAX(datetime) "
                f"FROM read_parquet({pattern_sql})"
            ).fetchone()
            total_rows, overall_min, overall_max = overview
            print(
                f"{stream_name}: {total_rows:,} rows, "
                f"{overall_min} -> {overall_max}"
            )

            for year in range(first_year, last_year + 1):
                stats = connection.execute(
                    f"SELECT COUNT(*), MIN(datetime), MAX(datetime) "
                    f"FROM read_parquet({pattern_sql}) "
                    f"WHERE year(datetime) = {year}"
                ).fetchone()
                row_count, min_ts, max_ts = stats
                if row_count == 0:
                    continue

                output_dir = args.output_root / str(year) / "algotrade_obi"
                output_dir.mkdir(parents=True, exist_ok=True)
                output_path = output_dir / f"{stream_name}.parquet"
                temp_path = output_path.with_name(output_path.name + ".part")
                temp_path.unlink(missing_ok=True)
                output_sql = sql_string(str(temp_path))
                try:
                    connection.execute(
                        f"COPY ("
                        f"SELECT * FROM read_parquet({pattern_sql}) "
                        f"WHERE year(datetime) = {year}"
                        f") TO {output_sql} "
                        f"(FORMAT PARQUET, COMPRESSION ZSTD)"
                    )
                    if temp_path.stat().st_size == 0:
                        raise RuntimeError(f"DuckDB wrote an empty partition: {temp_path}")
                    temp_path.replace(output_path)
                except Exception:
                    temp_path.unlink(missing_ok=True)
                    raise

                records.append({
                    "year": year,
                    "stream": stream_name,
                    "rows": row_count,
                    "first_timestamp": str(min_ts),
                    "last_timestamp": str(max_ts),
                    "bytes": output_path.stat().st_size,
                    "sha256": sha256_file(output_path),
                    "path": str(output_path),
                })
                print(
                    f"  {year}: {row_count:,} rows -> {output_path} "
                    f"({output_path.stat().st_size:,} bytes)"
                )
    finally:
        connection.close()

    manifest = args.output_root / "MANIFEST_ALGOTRADE_OBI.csv"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "year", "stream", "rows", "first_timestamp", "last_timestamp",
                "bytes", "sha256", "path",
            ],
        )
        writer.writeheader()
        writer.writerows(records)

    total = sum(int(row["rows"]) for row in records if row["stream"] == "derivatives_matched")
    print(
        f"Year partitions complete. {len(records)} files written; "
        f"{total:,} matched-trade rows across requested years."
    )
    print(f"Manifest: {manifest}")
    print("Generated year partitions are local-only and excluded from Git.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
