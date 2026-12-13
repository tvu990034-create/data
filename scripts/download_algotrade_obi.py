#!/usr/bin/env python3
"""Download and safely extract the pinned raw AlgoTrade VN30F archive.

The archive is 542,962,104 bytes and extracts to roughly 703 MiB. It is
downloaded to data/external/, which is git-ignored. Do not re-host the files
unless the upstream redistribution licence is confirmed.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import urllib.request
import zipfile
from pathlib import Path

REPO_ID = "kotorii1/algotrade-obi-data"
REVISION = "5b7973e3bdbea1c599267ec77aa2dad934ed1242"
FILENAME = "data_raw.zip"
URL = (
    f"https://huggingface.co/datasets/{REPO_ID}/resolve/"
    f"{REVISION}/{FILENAME}"
)
EXPECTED_BYTES = 542_962_104
EXPECTED_SHA256 = "0864bdefef5050ccb8dcb7c2fed1ee966d379ef681b3be08c340bfbff4c98bc3"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_archive(destination: Path, force: bool = False) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and not force:
        if destination.stat().st_size == EXPECTED_BYTES and sha256_file(destination) == EXPECTED_SHA256:
            print(f"Verified existing archive: {destination}")
            return
        raise RuntimeError(
            f"{destination} exists but does not match the pinned source. "
            "Move it aside or pass --force."
        )

    partial = destination.with_suffix(destination.suffix + ".part")
    partial.unlink(missing_ok=True)
    request = urllib.request.Request(
        URL,
        headers={"User-Agent": "vn30f-data-archive/1.0"},
    )
    total = 0
    digest = hashlib.sha256()
    print(f"Downloading pinned source: {URL}")
    try:
        with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as out:
            while True:
                chunk = response.read(8 * 1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                total += len(chunk)
                print(f"\r{total:,} / {EXPECTED_BYTES:,} bytes", end="", flush=True)
        print()
        actual_hash = digest.hexdigest()
        if total != EXPECTED_BYTES:
            raise RuntimeError(f"Archive size mismatch: expected {EXPECTED_BYTES}, got {total}")
        if actual_hash != EXPECTED_SHA256:
            raise RuntimeError(
                f"Archive SHA-256 mismatch: expected {EXPECTED_SHA256}, got {actual_hash}"
            )
        os.replace(partial, destination)
        print(f"Verified SHA-256: {actual_hash}")
        print(f"Saved: {destination}")
    except Exception:
        partial.unlink(missing_ok=True)
        raise


def find_raw_root(destination: Path) -> Path | None:
    """Find the extracted root that contains merged/derivatives_matched/*.parquet."""
    if not destination.exists():
        return None
    candidates = []
    for directory in destination.rglob("derivatives_matched"):
        if directory.is_dir() and directory.parent.name == "merged":
            if any(directory.glob("*.parquet")):
                candidates.append(directory.parent.parent)
    unique = sorted({path.resolve() for path in candidates})
    if len(unique) > 1:
        raise RuntimeError(
            "Found multiple OBI raw roots containing derivatives_matched Parquet files: "
            + ", ".join(str(path) for path in unique)
        )
    return unique[0] if unique else None


def safe_extract(archive: Path, destination: Path, force: bool = False) -> None:
    existing_raw_root = find_raw_root(destination)
    if existing_raw_root is not None and not force:
        print(f"Already extracted: {destination}")
        print(f"Detected raw data root: {existing_raw_root}")
        return

    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()

    with zipfile.ZipFile(archive, "r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            raise RuntimeError(f"ZIP CRC check failed: {bad_member}")

        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            member = Path(name)
            if member.is_absolute() or ".." in member.parts:
                raise RuntimeError(f"Unsafe path in ZIP: {info.filename}")

            mode = (info.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise RuntimeError(f"Symlink member is not allowed: {info.filename}")

            target = (destination / member).resolve()
            if os.path.commonpath([str(root), str(target)]) != str(root):
                raise RuntimeError(f"ZIP member escapes extraction root: {info.filename}")

            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as source, target.open("wb") as out:
                shutil.copyfileobj(source, out, length=8 * 1024 * 1024)

    raw_root = find_raw_root(destination)
    if raw_root is None:
        parquet_files = list(destination.rglob("*.parquet"))
        sample = [str(path.relative_to(destination)) for path in parquet_files[:30]]
        raise RuntimeError(
            "Archive extracted, but no merged/derivatives_matched/*.parquet directory "
            f"was found under {destination}. Parquet sample: {sample}"
        )
    print(f"Extracted and CRC-verified under: {destination}")
    print(f"Detected OBI raw data root: {raw_root}")

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("data/external/algotrade-obi-data"),
        help="Local, git-ignored destination",
    )
    parser.add_argument("--force", action="store_true", help="Redownload/re-extract")
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Download and verify the ZIP without extracting it",
    )
    args = parser.parse_args()

    archive = args.root / FILENAME
    unpacked = args.root / "unpacked"
    download_archive(archive, force=args.force)
    if not args.download_only:
        safe_extract(archive, unpacked, force=args.force)

    print(
        "NOTE: source licence and exchange/vendor redistribution rights have not "
        "been independently verified. Keep this copy local."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
