#!/usr/bin/env python3
"""Fetch candidate sources into ignored staging/; never publishes them to Git."""

from __future__ import annotations

import argparse
from pathlib import Path

import gdown
import requests


GOOGLE_DRIVE_ID = "1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf"
KAGGLE_URL = "https://www.kaggle.com/api/v1/datasets/download/khimduong/vn30-market-making"


def fetch_google_drive(destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    output = gdown.download(id=GOOGLE_DRIVE_ID, output=str(destination), quiet=False)
    if not output or not destination.exists() or destination.stat().st_size == 0:
        raise RuntimeError("Google Drive download failed or returned an empty file")
    print(f"Saved candidate source to {destination}")


def fetch_kaggle(destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(KAGGLE_URL, stream=True, timeout=(20, 180))
    response.raise_for_status()
    content_type = response.headers.get("content-type", "")
    total = 0
    with destination.open("wb") as output:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            if chunk:
                output.write(chunk)
                total += len(chunk)
    if total == 0:
        destination.unlink(missing_ok=True)
        raise RuntimeError("Kaggle returned an empty download")
    with destination.open("rb") as archive:
        signature = archive.read(4)
    if not signature.startswith(b"PK"):
        destination.unlink(missing_ok=True)
        raise RuntimeError(
            "Kaggle response was not a ZIP archive; public endpoint may now require authentication "
            f"(content-type={content_type!r})"
        )
    print(f"Saved candidate archive to {destination} ({total:,} bytes)")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, choices=["google-drive", "kaggle"])
    parser.add_argument("--staging", type=Path, default=Path("staging"))
    args = parser.parse_args()

    if args.source == "google-drive":
        fetch_google_drive(args.staging / "algotrade_group7" / "source_download")
    else:
        fetch_kaggle(args.staging / "kaggle" / "khimduong-vn30-market-making.zip")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
