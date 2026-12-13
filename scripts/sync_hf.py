#!/usr/bin/env python3
"""Mirror daily VN30F1M CSV.GZ files from a public Hugging Face dataset."""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

from huggingface_hub import HfApi, hf_hub_download

FILE_RE = re.compile(r"^VN30F[0-9A-Z]{4}_(\d{8})\.csv\.gz$", re.IGNORECASE)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_day(filename: str) -> date | None:
    match = FILE_RE.match(Path(filename).name)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y%m%d").date()
    except ValueError:
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", default="smtrading/VN30F1M_CSV")
    parser.add_argument("--root", type=Path, default=Path("data"))
    parser.add_argument("--from", dest="date_from", type=date.fromisoformat, default=date(2020, 1, 1))
    parser.add_argument("--to", dest="date_to", type=date.fromisoformat, default=date.today())
    parser.add_argument("--force", action="store_true", help="Redownload and replace existing files")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    if args.date_to < args.date_from:
        parser.error("--to must not be earlier than --from")
    if args.workers < 1 or args.workers > 16:
        parser.error("--workers must be between 1 and 16")

    api = HfApi()
    remote_files = api.list_repo_files(repo_id=args.repo_id, repo_type="dataset")
    selected: list[tuple[str, date]] = []
    for remote_name in remote_files:
        day = parse_day(remote_name)
        if day is None or day < args.date_from or day > args.date_to:
            continue
        target = args.root / str(day.year) / Path(remote_name).name
        if target.exists() and not args.force:
            continue
        selected.append((remote_name, day))

    print(f"Source: {args.repo_id}; new files to download: {len(selected)}")
    args.root.mkdir(parents=True, exist_ok=True)

    def download_one(item: tuple[str, date]) -> tuple[str, Path]:
        remote_name, day = item
        cached_path = Path(
            hf_hub_download(
                repo_id=args.repo_id,
                filename=remote_name,
                repo_type="dataset",
            )
        )
        target_dir = args.root / str(day.year)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / Path(remote_name).name
        if args.force or not target.exists():
            shutil.copy2(cached_path, target)
        return remote_name, target

    failures: list[str] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(download_one, item): item for item in selected}
        for future in as_completed(futures):
            item = futures[future]
            try:
                remote_name, target = future.result()
                print(f"Downloaded {remote_name} -> {target}")
            except Exception as exc:  # report all failures before stopping
                failures.append(f"{item[0]}: {exc}")
                print(f"ERROR {item[0]}: {exc}")

    if failures:
        raise RuntimeError("Some Hugging Face files failed to download:\n" + "\n".join(failures))

    # Rebuild a deterministic manifest from every archived daily file.
    manifest_path = args.root / "MANIFEST.csv"
    records = []
    for path in sorted(args.root.glob("[0-9][0-9][0-9][0-9]/*.csv.gz")):
        day = parse_day(path.name)
        if day is None:
            continue
        source_url = (
            f"https://huggingface.co/datasets/{args.repo_id}/resolve/main/"
            f"{quote(path.name, safe='')}"
        )
        records.append({
            "year": day.year,
            "date": day.isoformat(),
            "filename": path.name,
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "source_url": source_url,
        })

    with manifest_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["year", "date", "filename", "bytes", "sha256", "source_url"],
        )
        writer.writeheader()
        writer.writerows(records)

    print(f"Manifest written: {manifest_path} ({len(records)} source files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
