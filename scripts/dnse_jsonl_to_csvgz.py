"""Convert DNSE raw trade-history envelopes (staging jsonl.gz) into the
repository's per-day csv.gz tick format under data/dnse/<year>/.

Input : staging/dnse/<year>/<SYMBOL>/<YYYYMMDD>.jsonl.gz
        Each line is one raw API page envelope containing a "trades" list.
Output: data/dnse/<year>/<SYMBOL>_<YYYYMMDD>.csv.gz
        Columns: DateTime,Volume,Price,MarketOrderType
        (same header as the HF-mirrored files in data/<year>/).

Only days with at least one trade produce an output file. A per-run
MANIFEST_DNSE.csv is written next to the output root.
"""

import argparse
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _first(trade: dict, *names: str):
    for name in names:
        value = trade.get(name)
        if value not in (None, ""):
            return value
    return ""


def extract_rows(envelope_path: Path) -> list[list[str]]:
    rows = []
    with gzip.open(envelope_path, "rt", encoding="utf-8") as stream:
        for line in stream:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            trades = payload.get("trades") if isinstance(payload, dict) else None
            if not isinstance(trades, list):
                continue
            for trade in trades:
                if not isinstance(trade, dict):
                    continue
                stamp = str(_first(trade, "time", "timestamp", "transTime", "tradeTime"))
                price = _first(trade, "matchPrice", "price", "match_price")
                qty = _first(trade, "matchQtty", "volume", "quantity", "match_quantity", "matchQtty")
                side = _first(trade, "marketOrderType", "side", "orderSide", "order_side")
                if not stamp or price in ("", None) or qty in ("", None):
                    continue
                rows.append([stamp, str(qty), str(price), str(side).upper()])
    rows.sort(key=lambda r: r[0])
    deduped = []
    seen = set()
    for row in rows:
        key = tuple(row)
        if key not in seen:
            seen.add(key)
            deduped.append(row)
    return deduped


def convert_day(envelope_path: Path, out_dir: Path) -> dict | None:
    symbol = envelope_path.parent.name
    day = envelope_path.stem.replace(".jsonl", "")
    rows = extract_rows(envelope_path)
    if not rows:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{symbol}_{day}.csv.gz"
    temp = target.with_suffix(".csv.gz.part")
    with gzip.open(temp, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["DateTime", "Volume", "Price", "MarketOrderType"])
        writer.writerows(rows)
    temp.replace(target)
    return {
        "date": f"{day[:4]}-{day[4:6]}-{day[6:]}",
        "symbol": symbol,
        "file": f"{target.parent.name}/{target.name}",
        "rows": len(rows),
        "bytes": target.stat().st_size,
        "sha256": sha256_file(target),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("staging/dnse"),
                        help="Fetch output root containing <year>/<symbol>/*.jsonl.gz")
    parser.add_argument("--output", type=Path, default=Path("data/dnse"),
                        help="Committed output root for converted csv.gz files")
    args = parser.parse_args()

    manifest_path = args.output / "MANIFEST_DNSE.csv"
    results = []
    for envelope in sorted(args.root.glob("*/*/*.jsonl.gz")):
        year = envelope.parent.parent.name
        out_dir = args.output / year
        record = convert_day(envelope, out_dir)
        if record:
            results.append(record)
            print(f"{record['symbol']} {record['date']}: {record['rows']} rows")

    if not results:
        print("No trade rows found in staging envelopes.")
        return 0

    args.output.mkdir(parents=True, exist_ok=True)
    fields = ["date", "symbol", "file", "rows", "bytes", "sha256"]
    existing = set()
    if manifest_path.exists():
        with manifest_path.open(newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                existing.add((row.get("symbol"), row.get("date")))
    with manifest_path.open("a", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        if not manifest_path.exists() or manifest_path.stat().st_size == 0:
            writer.writeheader()
        for record in results:
            if (record["symbol"], record["date"]) not in existing:
                writer.writerow(record)
    print(f"Wrote {len(results)} day files; manifest -> {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
