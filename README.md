# VN30F1M Tick Data (2020–2026)

This repository is a year-partitioned archive of raw VN30 index-futures trade/tick data. Original source files are kept compressed and are not synthetically interpolated, resampled, or backfilled.

## Current verified public coverage

| Source | Observed period | Granularity | Redistribution status |
|---|---|---|---|
| Hugging Face: smtrading/VN30F1M_CSV | 2025-09-15 onward; the companion viewer currently shows records through 2026-12-11 | Trade-level: DateTime, Volume, Price, MarketOrderType | Dataset page declares Apache-2.0; underlying exchange/vendor rights still need independent confirmation |
| Kaggle: khimduong/vn30-market-making | 2024-01-02 to 2025-04-28 | Quote-bearing VN30F1M ticks | License and provenance not established; downloaded only to ignored staging |
| Public Google Drive linked by algotrade-education/Group7 | Project describes tick-level data for 2021–2023 | Raw trade ticks, later resampled by that project to 1 minute | License not stated; downloaded only to ignored staging |
| 2020 | No verifiable public raw VN30F tick source identified in this research pass | — | Missing |

The Kaggle range and row statistics are reported by a public research repository, not independently re-counted here. Its report states 1,562,136 quote-bearing ticks over 319 trading days. The Google Drive source is linked from the Group7 project README; the project describes in-sample 2021–2022 and out-of-sample 2023. See SOURCES.md for direct references and caveats.

**100% coverage is not established.** The repository does not label weekdays as trading sessions or fill missing sessions with fabricated data. A complete coverage claim requires an authoritative HNX trading calendar and a complete source for every session and contract.


## Latest import (verified)

The initial Hugging Face mirror has been committed to `main`:

| Year | Files / trading dates | Rows | Source date range |
|---|---:|---:|---|
| 2025 | 74 | 6,677,486 | 2025-09-15 to 2025-12-31 |
| 2026 | 231 | 21,893,178 | 2026-01-05 to 2026-12-11 |
| **Total** | **305** | **28,570,664** | **2025-09-15 to 2026-12-11** |

The archive validator passed for all imported files. These counts describe dates actually present in the source, not the percentage of all HNX trading sessions. Years 2020–2024 remain unfilled in the public archive pending usable, verifiable tick files and redistribution rights.

## Layout

```
data/
  2020/
  2021/
  2022/
  2023/
  2024/
  2025/
  2026/
  MANIFEST.csv
  coverage_report.json
scripts/
  sync_hf.py
  validate.py
  fetch_staging_sources.py
sources/
  catalog.json
```

Daily Hugging Face files are stored unchanged under the year of their trading date, for example:

```
data/2025/VN30F2509_20250915.csv.gz
data/2026/VN30F...._20260102.csv.gz
```

## Automatic sync

A GitHub Actions workflow is included to fetch the openly declared Hugging Face dataset, validate each compressed file, and commit newly published daily files. It runs on weekdays and can also be started manually from **Actions → Sync public Hugging Face ticks → Run workflow**.

Local equivalent:

```bash
python -m pip install -r requirements.txt
python scripts/sync_hf.py --root data
python scripts/validate.py --root data
```

The sync script only downloads files matching the daily contract/date naming convention from the Hugging Face dataset. Existing local files are not overwritten unless `--force` is passed.

## Other candidate sources (not auto-published)

For investigation and local staging only:

```bash
python scripts/fetch_staging_sources.py --source google-drive
python scripts/fetch_staging_sources.py --source kaggle
```

These downloads go under `staging/`, which is excluded from Git. Do not move them into the public archive until their license, provenance, exact timestamp coverage, and data schema have been checked.

- Google Drive file ID: `1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf`, linked by [algotrade-education/Group7](https://github.com/algotrade-education/Group7).
- Kaggle dataset: [khimduong/vn30-market-making](https://www.kaggle.com/datasets/khimduong/vn30-market-making).

## Data integrity rules

1. Keep the original compressed daily file unchanged.
2. Preserve the actual contract code in each filename; do not silently stitch contract months.
3. Keep timestamps in the source timezone and preserve microseconds.
4. Do not synthesize ticks, carry prices forward, or replace missing days with bars.
5. Keep source URLs, file sizes, and SHA-256 hashes in `data/MANIFEST.csv`.
6. Treat market-order side labels as source-specific; do not assume they are exchange-authoritative without validation.

## Known gaps

- 2020: no public raw VN30F tick file located yet.
- 2021–2023: a public Drive link is described as tick-level by its publishing project, but its license and exact raw date coverage have not been independently established.
- 2024–2025: the Kaggle dataset is a strong candidate, but its license and provenance are not documented in the research source; it is not automatically re-hosted.
- 2025–2026: Hugging Face provides daily compressed trade records from 2025-09-15 through the latest date shown by its viewer. This is partial calendar coverage, not a 100%-complete historical archive.

See [SOURCES.md](SOURCES.md) before using or redistributing any data.
