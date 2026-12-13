#!/usr/bin/env python3
"""Download and archive additional VN30F candidate sources without mixing event types.

Outputs:
- data/YYYY/tick_candidates/group7/YYYY-MM.csv.gz
- data/YYYY/tick_candidates/deepmm/YYYY-MM.csv.gz
- data/YYYY/quote_state/algotrade_drive/{VN30F1M|VN30F2M}_YYYY-MM.csv.gz

Source files are preserved row-for-row. No forward fill, resampling, row filtering, or synthetic backfill.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import shutil
import sqlite3
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

import gdown
import requests

GROUP7_FILE_ID = "1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf"
ALGOTRADE_DRIVE_FOLDER = "https://drive.google.com/drive/folders/181d7JcfHilIvviLgEuaDt2VqwZLYnYUF"
DEEPMM_BASE = "https://raw.githubusercontent.com/algotrade-plutus/deepmm/main/datasetATDB"
SOURCES = {
    "group7": {
        "url": f"https://drive.google.com/uc?id={GROUP7_FILE_ID}",
        "kind": "tick_candidate",
        "license": "not stated",
        "note": "Public Drive file described by its publisher as tick-level. Quantity is missing on a subset; source timezone and continuous-contract roll rule are not documented.",
    },
    "deepmm": {
        "url": "https://github.com/algotrade-plutus/deepmm/tree/main/datasetATDB",
        "kind": "tick_candidate",
        "license": "not stated",
        "note": "Public GitHub CSVs with timestamp, price and explicit contract symbol; no volume/quantity field.",
    },
    "algotrade_drive": {
        "url": ALGOTRADE_DRIVE_FOLDER,
        "kind": "quote_state",
        "license": "not stated",
        "note": "Quote-bearing market-state rows with bid/ask/spread fields. Price column does not prove each row is a matched trade; timestamps are timezone-naive.",
    },
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_http(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=(30, 300)) as r:
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(1024 * 1024):
                if chunk:
                    f.write(chunk)
    if not dest.exists() or dest.stat().st_size == 0:
        raise RuntimeError(f"Downloaded empty file: {url}")


def download_group7(staging: Path) -> Path:
    dest = staging / "group7_vn30f1m_ticks.csv"
    if not dest.exists() or dest.stat().st_size == 0:
        result = gdown.download(id=GROUP7_FILE_ID, output=str(dest), quiet=False)
        if not result:
            raise RuntimeError("gdown could not download the public Group7 Drive file")
    # Verify that it is a text CSV rather than a Drive HTML interstitial.
    with dest.open("rb") as f:
        head = f.read(2048).decode("utf-8-sig", errors="replace").lower()
    if "datetime" not in head or "tickersymbol" not in head:
        raise RuntimeError("Group7 download does not look like the expected CSV")
    return dest


def download_algotrade_folder(staging: Path) -> list[Path]:
    dest = staging / "algotrade_drive"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    downloaded = gdown.download_folder(
        url=ALGOTRADE_DRIVE_FOLDER,
        output=str(dest),
        quiet=False,
    )
    candidates = list(dest.rglob("VN30F1M_data.csv")) + list(dest.rglob("VN30F2M_data.csv"))
    if len(candidates) < 2:
        raise RuntimeError(f"Expected VN30F1M and VN30F2M CSVs in Drive folder; found {len(candidates)}")
    return candidates


def download_deepmm(staging: Path) -> list[Path]:
    out = staging / "deepmm"
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for name in ("train.csv", "val.csv"):
        dest = out / name
        download_http(f"{DEEPMM_BASE}/{name}", dest)
        files.append(dest)
    return files


def open_gzip_csv(path: Path, fieldnames: list[str]):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = path.open("wb")
    gz = gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0)
    text = io.TextIOWrapper(gz, encoding="utf-8", newline="")
    writer = csv.DictWriter(text, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    return (raw, gz, text, writer)


def close_handles(handles: dict) -> None:
    for raw, gz, text, writer in handles.values():
        try:
            text.flush()
            text.close()
        finally:
            raw.close()


def parse_timestamp(value: str) -> datetime:
    value = (value or "").strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)


def monthly_import(
    source_path: Path,
    root: Path,
    source_id: str,
    subdir: str,
    file_prefix: str,
    expected: set[str],
    split_by_symbol: bool = False,
) -> list[dict]:
    handles = {}
    stats = defaultdict(lambda: {
        "rows": 0, "first_timestamp": None, "last_timestamp": None,
        "missing_quantity": 0, "invalid_price": 0, "symbols": set(),
    })
    try:
        with source_path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if not reader.fieldnames:
                raise ValueError(f"{source_path}: missing CSV header")
            lower = {str(x).strip().lower(): x for x in reader.fieldnames}
            missing = expected.difference(lower)
            if missing:
                raise ValueError(f"{source_path}: missing columns {sorted(missing)}; found {reader.fieldnames}")

            time_col = lower["datetime"] if "datetime" in lower else lower.get("timestamp")
            symbol_col = lower.get("tickersymbol") or lower.get("symbol")
            price_col = lower["price"]
            qty_col = lower.get("quantity") or lower.get("volume")

            for row in reader:
                ts = parse_timestamp(row.get(time_col, ""))
                month = ts.strftime("%Y-%m")
                symbol = str(row.get(symbol_col, "")).strip() if symbol_col else "UNKNOWN"
                if split_by_symbol:
                    filename = f"{file_prefix}_{symbol}_{month}.csv.gz"
                else:
                    filename = f"{file_prefix}_{month}.csv.gz"
                key = (ts.year, month, filename)
                if key not in handles:
                    target = root / str(ts.year) / subdir / source_id / filename
                    handles[key] = open_gzip_csv(target, reader.fieldnames)
                writer = handles[key][3]
                writer.writerow(row)

                item = stats[key]
                item["rows"] += 1
                item["first_timestamp"] = ts.isoformat() if item["first_timestamp"] is None else min(item["first_timestamp"], ts.isoformat())
                item["last_timestamp"] = ts.isoformat() if item["last_timestamp"] is None else max(item["last_timestamp"], ts.isoformat())
                item["symbols"].add(symbol)
                if qty_col and not str(row.get(qty_col, "")).strip():
                    item["missing_quantity"] += 1
                try:
                    p = float(row.get(price_col, ""))
                    if p <= 0:
                        item["invalid_price"] += 1
                except (TypeError, ValueError):
                    item["invalid_price"] += 1
    finally:
        close_handles(handles)

    records = []
    for (year, month, filename), item in sorted(stats.items()):
        rel = Path(str(year)) / subdir / source_id / filename
        final_path = root / rel
        records.append({
            "source_id": source_id,
            "kind": "quote_state" if source_id == "algotrade_drive" else "tick_candidate",
            "year": year,
            "month": month,
            "file": str(rel).replace("\\", "/"),
            "rows": item["rows"],
            "first_timestamp": item["first_timestamp"],
            "last_timestamp": item["last_timestamp"],
            "missing_quantity_rows": item["missing_quantity"],
            "invalid_price_rows": item["invalid_price"],
            "symbols": ";".join(sorted(item["symbols"])),
            "bytes": final_path.stat().st_size,
            "sha256": sha256(final_path),
            "source_file_sha256": sha256(source_path),
        })
    return records



def compare_trade_candidate_keys(root: Path, staging: Path) -> dict:
    """Measure exact timestamp+contract+price key overlap between Group7 and DeepMM.

    This is a conservative duplicate-key check, not a guarantee that every key
    maps to one unique exchange execution (a feed may contain same-time prints).
    """
    group7_files = sorted((root / "2021" / "tick_candidates" / "group7").glob("*.csv.gz"))
    group7_files += sorted((root / "2022" / "tick_candidates" / "group7").glob("*.csv.gz"))
    group7_files += sorted((root / "2023" / "tick_candidates" / "group7").glob("*.csv.gz"))
    deepmm_files = sorted((root / "2023" / "tick_candidates" / "deepmm").glob("DEEPMM_*.csv.gz"))
    if not group7_files or not deepmm_files:
        return {"status": "not_run", "reason": "Group7 or DeepMM candidate files are absent"}

    staging.mkdir(parents=True, exist_ok=True)
    db_path = staging / "candidate_overlap.sqlite3"
    db_path.unlink(missing_ok=True)
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA journal_mode=OFF")
    connection.execute("PRAGMA synchronous=OFF")
    connection.execute("PRAGMA temp_store=FILE")
    connection.execute(
        "CREATE TABLE group7 (ts TEXT NOT NULL, symbol TEXT NOT NULL, price TEXT NOT NULL, "
        "PRIMARY KEY (ts, symbol, price)) WITHOUT ROWID"
    )
    connection.execute(
        "CREATE TABLE deepmm (ts TEXT NOT NULL, symbol TEXT NOT NULL, price TEXT NOT NULL, "
        "PRIMARY KEY (ts, symbol, price)) WITHOUT ROWID"
    )

    def ingest(paths: list[Path], table: str) -> dict:
        total_rows = 0
        invalid_rows = 0
        batch = []
        for path in paths:
            with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                if not reader.fieldnames:
                    raise ValueError(f"{path}: missing header for overlap audit")
                columns = {str(x).strip().lower(): x for x in reader.fieldnames}
                time_col = columns.get("datetime") or columns.get("timestamp")
                symbol_col = columns.get("tickersymbol") or columns.get("symbol")
                price_col = columns.get("price")
                if not time_col or not symbol_col or not price_col:
                    raise ValueError(f"{path}: overlap audit requires timestamp, symbol and price")
                for row in reader:
                    total_rows += 1
                    try:
                        timestamp = str(row.get(time_col, "")).strip()
                        symbol = str(row.get(symbol_col, "")).strip()
                        raw_price = str(row.get(price_col, "")).strip()
                        if not timestamp or not symbol or not raw_price:
                            raise ValueError("empty key field")
                        price = format(Decimal(raw_price).normalize(), "f")
                    except (InvalidOperation, ValueError):
                        invalid_rows += 1
                        continue
                    batch.append((timestamp, symbol, price))
                    if len(batch) >= 50000:
                        connection.executemany(
                            f"INSERT OR IGNORE INTO {table}(ts,symbol,price) VALUES (?,?,?)", batch
                        )
                        connection.commit()
                        batch.clear()
        if batch:
            connection.executemany(
                f"INSERT OR IGNORE INTO {table}(ts,symbol,price) VALUES (?,?,?)", batch
            )
            connection.commit()
        distinct = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        return {"rows": total_rows, "distinct_keys": distinct, "invalid_key_rows": invalid_rows}

    try:
        group7 = ingest(group7_files, "group7")
        deepmm = ingest(deepmm_files, "deepmm")
        overlap = connection.execute(
            "SELECT COUNT(*) FROM group7 g INNER JOIN deepmm d "
            "ON g.ts=d.ts AND g.symbol=d.symbol AND g.price=d.price"
        ).fetchone()[0]
        group7_only = group7["distinct_keys"] - overlap
        deepmm_only = deepmm["distinct_keys"] - overlap
        union = group7_only + deepmm["distinct_keys"]
        return {
            "status": "completed",
            "key_definition": ["exact timestamp string", "contract symbol", "normalized decimal price"],
            "group7": group7,
            "deepmm": deepmm,
            "exact_shared_keys": overlap,
            "group7_keys_not_in_deepmm": group7_only,
            "deepmm_keys_not_in_group7": deepmm_only,
            "distinct_key_union": union,
            "shared_fraction_of_deepmm_keys": round(overlap / deepmm["distinct_keys"], 6) if deepmm["distinct_keys"] else None,
            "shared_fraction_of_group7_keys": round(overlap / group7["distinct_keys"], 6) if group7["distinct_keys"] else None,
            "caveat": "Exact key overlap is a duplicate indicator, not a unique exchange execution ID. Same-time same-price executions may be distinct; timestamps are compared as source strings because source timezone metadata is unresolved."
        }
    finally:
        connection.close()
        db_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--staging", type=Path, default=Path("staging/candidate_import"))
    args = parser.parse_args()

    args.staging.mkdir(parents=True, exist_ok=True)
    records = []
    failures = {}

    # Each source is isolated: a failed download does not affect the other sources.
    try:
        group7 = download_group7(args.staging)
        records += monthly_import(
            group7, args.root, "group7", "tick_candidates", "GROUP7", 
            {"datetime", "tickersymbol", "price"}, split_by_symbol=False,
        )
    except Exception as exc:
        failures["group7"] = f"{type(exc).__name__}: {exc}"

    try:
        deepmm_files = download_deepmm(args.staging)
        legacy_dir = args.root / "2023" / "tick_candidates" / "deepmm"
        legacy_duplicates_removed = 0
        if legacy_dir.exists():
            # Remove the first-pass generic monthly copies. The current import
            # preserves train/validation provenance in filenames, so keeping
            # both would double-count the same event rows in candidate QA.
            for legacy_file in legacy_dir.iterdir():
                if (
                    legacy_file.is_file()
                    and re.fullmatch(r"DEEPMM_2023-\\d{2}\\.csv\\.gz", legacy_file.name)
                ):
                    legacy_file.unlink()
                    legacy_duplicates_removed += 1
        print(f"Removed {legacy_duplicates_removed} duplicate legacy DeepMM partitions.")
        for source_file in deepmm_files:
            partition = source_file.stem.upper()
            records += monthly_import(
                source_file, args.root, "deepmm", "tick_candidates", f"DEEPMM_{partition}",
                {"datetime", "tickersymbol", "price"}, split_by_symbol=False,
            )
    except Exception as exc:
        failures["deepmm"] = f"{type(exc).__name__}: {exc}"

    try:
        quote_files = download_algotrade_folder(args.staging)
        for source_file in quote_files:
            stem = "VN30F1M" if "VN30F1M" in source_file.name else "VN30F2M"
            records += monthly_import(
                source_file, args.root, "algotrade_drive", "quote_state", stem,
                {"datetime", "tickersymbol", "price", "best-bid", "best-ask", "spread"},
                split_by_symbol=False,
            )
    except Exception as exc:
        failures["algotrade_drive"] = f"{type(exc).__name__}: {exc}"

    manifest = args.root / "CANDIDATE_MANIFEST.csv"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "source_id", "kind", "year", "month", "file", "rows",
        "first_timestamp", "last_timestamp", "missing_quantity_rows",
        "invalid_price_rows", "symbols", "bytes", "sha256", "source_file_sha256",
    ]
    with manifest.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)

    overlap_report = {}
    try:
        overlap_report = compare_trade_candidate_keys(args.root, args.staging)
    except Exception as exc:
        overlap_report = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}

    report = {
        "generated_at_utc": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "sources": SOURCES,
        "group7_vs_deepmm_overlap": overlap_report,
        "files_written": len(records),
        "rows_written_by_source": {
            source: sum(x["rows"] for x in records if x["source_id"] == source)
            for source in ("group7", "deepmm", "algotrade_drive")
        },
        "failures": failures,
        "interpretation": {
            "group7": "Tick-level candidate; preserve missing quantity and unsorted rows; timezone/roll still unverified.",
            "deepmm": "Tick-level price prints with contract symbols; no quantity field; keep separate from Group7 pending overlap test.",
            "algotrade_drive": "Quote-bearing market-state rows; not admitted as matched trades.",
            "deduplication": "Sources are stored separately; no cross-source rows are silently merged or counted as unique."
        }
    }
    (args.root / "CANDIDATE_IMPORT_REPORT.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not records:
        raise RuntimeError("No candidate source could be imported")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
