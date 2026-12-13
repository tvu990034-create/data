#!/usr/bin/env python3
"""Fetch candidate sources into ignored staging/; never publishes them to Git."""

from __future__ import annotations

import argparse
from pathlib import Path

import gdown
import requests


GOOGLE_DRIVE_ID = "1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf"
DRIVE_FOLDERS = {
    # AlgoTrade public benchmark dataset used by deepmm; raw schema described
    # as datetime, price, tickersymbol. Exact range must be inspected.
    "deepmm-public": "1ZJzFUcxd5mdt8MA9r7lhx3MY1zw1uqdY",
    # Proto/FiboMarketMaker data folder. README describes matched, bid/ask and
    # daily-close data for VN30F1M/F2M from 2022-01-01 to 2025-08-01.
    "protomarketmaker": "181d7JcfHilIvviLgEuaDt2VqwZLYnYUF",
    "mvp-momentum": "1GLcpnhK_eUb9Qnp_T-4Z_VrZWR1185Ta",
    "group9-minute-sample": "1bK3aXEVfabASZs2xV8VBXYA0mXjQtB-A",
    "zbounce-ohlc": "1R84iCUwO-t_aQxzGqmNYGrtEezPttzSK",
}
KAGGLE_URL = "https://www.kaggle.com/api/v1/datasets/download/khimduong/vn30-market-making"


def fetch_google_drive(destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    output = gdown.download(id=GOOGLE_DRIVE_ID, output=str(destination), quiet=False)
    if not output or not destination.exists() or destination.stat().st_size == 0:
        raise RuntimeError("Google Drive download failed or returned an empty file")
    print(f"Saved candidate source to {destination}")


def fetch_drive_folder(source_name: str, destination: Path) -> None:
    folder_id = DRIVE_FOLDERS[source_name]
    destination.mkdir(parents=True, exist_ok=True)
    url = f"https://drive.google.com/drive/folders/{folder_id}"
    downloaded = gdown.download_folder(
        url=url,
        output=str(destination),
        quiet=False,
        use_cookies=False,
    )
    if not downloaded:
        raise RuntimeError(
            f"Google Drive folder download failed for {source_name}; "
            "the folder may no longer be public or may require confirmation."
        )
    print(f"Saved unverified candidate folder to {destination}")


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
    parser.add_argument(
        "--source",
        required=True,
        choices=[
            "google-drive",
            "deepmm-public-drive",
            "protomarketmaker-drive",
            "mvp-momentum-drive",
            "group9-minute-sample-drive",
            "zbounce-ohlc-drive",
            "kaggle",
        ],
    )
    parser.add_argument("--staging", type=Path, default=Path("staging"))
    args = parser.parse_args()

    if args.source == "google-drive":
        fetch_google_drive(args.staging / "algotrade_group7" / "data.csv")
    elif args.source == "deepmm-public-drive":
        fetch_drive_folder("deepmm-public", args.staging / "algotrade_deepmm_public_drive")
    elif args.source == "protomarketmaker-drive":
        fetch_drive_folder("protomarketmaker", args.staging / "algotrade_protomarketmaker_drive")
    elif args.source == "mvp-momentum-drive":
        fetch_drive_folder("mvp-momentum", args.staging / "mvp_momentum_drive")
    elif args.source == "group9-minute-sample-drive":
        fetch_drive_folder("group9-minute-sample", args.staging / "group9_minute_sample_drive")
    elif args.source == "zbounce-ohlc-drive":
        fetch_drive_folder("zbounce-ohlc", args.staging / "zbounce_ohlc_drive")
    else:
        fetch_kaggle(args.staging / "kaggle" / "khimduong-vn30-market-making.zip")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
