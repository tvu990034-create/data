#!/usr/bin/env python3
"""Download a pinned, separate set of PostLOBI monthly VN30F matched Parquet files.

The upstream PostLOBI repository has no LICENSE file. Downloads are staged
locally only; raw market data is not committed or uploaded as an Actions artifact.
Every file is checked against the Git blob SHA-1 and byte size pinned in the
source manifest.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import quote

UPSTREAM = "https://raw.githubusercontent.com/algotrade-plutus/PostLOBI"


def git_blob_sha1(path: Path) -> str:
    size = path.stat().st_size
    digest = hashlib.sha1()
    digest.update(f"blob {size}\0".encode("ascii"))
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_one(item: dict[str, Any], revision: str, root: Path, force: bool) -> dict[str, Any]:
    relative = Path(item["path"])
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)

    if target.exists() and not force:
        if target.stat().st_size == int(item["size"]) and git_blob_sha1(target) == item["git_blob_sha1"]:
            return {
                "path": item["path"],
                "status": "verified_existing",
                "bytes": target.stat().st_size,
                "git_blob_sha1": item["git_blob_sha1"],
            }
        raise RuntimeError(f"Existing file does not match pinned manifest: {target}")

    url_path = quote(item["path"], safe="/=")
    url = f"{UPSTREAM}/{revision}/{url_path}"
    temp = target.with_name(target.name + ".part")
    temp.unlink(missing_ok=True)
    error = None

    for attempt in range(1, 5):
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "vn30f-postlobi-audit/1.0"},
            )
            with urllib.request.urlopen(request, timeout=90) as response, temp.open("wb") as out:
                while True:
                    chunk = response.read(8 * 1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)

            actual_size = temp.stat().st_size
            if actual_size != int(item["size"]):
                raise RuntimeError(
                    f"Size mismatch for {item['path']}: expected {item['size']}, got {actual_size}"
                )
            actual_sha = git_blob_sha1(temp)
            if actual_sha != item["git_blob_sha1"]:
                raise RuntimeError(
                    f"Git blob SHA-1 mismatch for {item['path']}: "
                    f"expected {item['git_blob_sha1']}, got {actual_sha}"
                )
            os.replace(temp, target)
            return {
                "path": item["path"],
                "status": "downloaded_and_verified",
                "bytes": actual_size,
                "git_blob_sha1": actual_sha,
            }
        except Exception as exc:
            error = exc
            temp.unlink(missing_ok=True)
            if attempt < 4:
                time.sleep(attempt * 2)

    raise RuntimeError(f"Could not download {item['path']}: {error}") from error


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("sources/POSTLOBI_MATCHED_MANIFEST_2026-12-14.json"),
    )
    parser.add_argument("--root", type=Path, default=Path("staging/postlobi"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    if not 1 <= args.workers <= 8:
        parser.error("--workers must be between 1 and 8")

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    revision = manifest["source_revision"]
    files = manifest["files"]
    args.root.mkdir(parents=True, exist_ok=True)

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [
            pool.submit(download_one, item, revision, args.root, args.force)
            for item in files
        ]
        for index, future in enumerate(concurrent.futures.as_completed(futures), start=1):
            result = future.result()
            results.append(result)
            print(
                f"[{index}/{len(files)}] {result['status']} "
                f"{result['path']} ({result['bytes']:,} bytes)"
            )

    total_bytes = sum(int(row["bytes"]) for row in results)
    print(json.dumps({
        "source_repository": manifest["source_repository"],
        "source_revision": revision,
        "files": len(results),
        "bytes": total_bytes,
        "all_files_verified": True,
        "output_root": str(args.root.resolve()),
        "redistribution_warning": (
            "No upstream LICENSE was found. Keep raw files local; do not mirror or redistribute."
        ),
    }, indent=2))


if __name__ == "__main__":
    main()
