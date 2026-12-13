# VN30F1M Tick Data (2020–2026)

This repository separates canonical daily trade-tick files, raw/event-level candidate imports, quote-enriched market-state candidates, and optional OHLCV bars. Original source fields and contract symbols are preserved; source families are not silently merged or resampled into one tape.

## Current verified public coverage

| Source | Observed period | Granularity | Redistribution status |
|---|---|---|---|
| Hugging Face: kotorii1/algotrade-obi-data | 2023-01-03 to 2026-06-23 (last complete common session 2026-06-22) | 7,904,081 matched trades + 69,847,631 order-book rows + 80,731,171 order-book-size rows | Pinned upstream as submodule at `data/external/algotrade-obi-data`; local extraction only; licence/redistribution rights unverified |
| Hugging Face: smtrading/VN30F1M_CSV | 2025-09-15 onward; the companion viewer currently shows records through 2026-12-11 | Trade-level: DateTime, Volume, Price, MarketOrderType | Dataset page declares Apache-2.0; underlying exchange/vendor rights still need independent confirmation |
| Google Drive: AlgoTrade Group7 | 2021-01-15 to 2023-12-20 | 2,147,855 timestamped price/quantity events; 687 dates | Committed as candidate rows; 97,705 rows lack quantity; licence unknown |
| GitHub/Drive: AlgoTrade DeepMM | 2023-01-03 to 2023-12-29 | 760,180 timestamped price/contract events | Committed as candidate rows; 93.36% of its exact keys overlap Group7; licence unknown |
| Google Drive: FiboMarketMaker | 2022 + 2024-01-02 to 2025-04-28 | 3,176,022 quote-enriched event rows, F1M/F2M | Committed under quote_state, not matched ticks; 9 invalid price values; licence unknown |
| 2020 | No public raw matched-trade tick source found | 60,378 one-minute OHLCV bars from `tempusoneps/vn-stock-data` (supplement, not ticks) | Bars source pinned by commit; local-only because licence is not declared |
| Kaggle: khimduong/vn30-market-making | Reported 2024-01-02 to 2025-04-28 | 1,562,136 quote-bearing rows reported elsewhere | Matches FiboMarketMaker Drive source files by SHA-256; not counted twice |\n| GitHub: tempusoneps/vn-stock-data | 2018-08-13 to 2024-06-24 | 323,942 one-minute OHLCV bars; 2020 has 60,378 bars | Supplemental local-only bars, not tick data; licence not declared |

The Group7, DeepMM and FiboMarketMaker candidates were downloaded, year/month partitioned and committed on 2026-12-13. File-level counts and SHA-256 hashes are in [CANDIDATE_MANIFEST.csv](data/CANDIDATE_MANIFEST.csv); [CANDIDATE_IMPORT_REPORT.json](data/CANDIDATE_IMPORT_REPORT.json) records the overlap audit; [CANDIDATE_VALIDATION.json](data/CANDIDATE_VALIDATION.json) records validation warnings. Source licences are not stated, so these are research candidates, not a declaration of redistribution rights.

The larger AlgoTrade archive was profiled by a separate public research project and is pinned as the `data/external/algotrade-obi-data` Git submodule at revision `5b7973e3bdbea1c599267ec77aa2dad934ed1242`. It contains 7.90M matched trades and two order-book streams with 69.8M and 80.7M rows across 2023–2026. Its 2026-06-23 session is partial; 2026-06-22 is the last complete common session. The archive itself is not mirrored into this repository; use Git LFS and the local partitioner below.

**100% tick coverage is not established.** No public raw matched-trade source for 2020 has been verified. Group7 events begin 2021-01-15; the pinned AlgoTrade OBI archive runs 2023-01-03 to a partial 2026-06-23 session; the daily HF mirror covers 2025-09-15 to 2026-12-11. The 2025-04-29 to 2025-09-14 interval remains a gap among the imported sources. Separately, one-minute OHLCV bars extend back to 2018-08-13 and cover all of 2020, but bars do not count as tick coverage.


## Latest import (verified)

The initial Hugging Face mirror has been committed to `main`:

| Year | Files / trading dates | Rows | Source date range |
|---|---:|---:|---|
| 2025 | 74 | 6,677,486 | 2025-09-15 to 2025-12-31 |
| 2026 | 231 | 21,893,178 | 2026-01-05 to 2026-12-11 |
| **Total** | **305** | **28,570,664** | **2025-09-15 to 2026-12-11** |

The archive validator passed for all imported Hugging Face files. These counts describe the canonical daily mirror only. Additional candidate partitions are committed separately under data/YYYY/tick_candidates/ and data/YYYY/quote_state/; their counts are shown below and must not be added to the canonical mirror as if all rows were independent. The additional 2023–2026 AlgoTrade Parquet archive can be materialized locally using the instructions below.

## Imported candidate partitions (separate from the canonical daily mirror)

| Source family | Rows | Interpretation / QA |
|---|---:|---|
| Group7 event tape | 2,147,855 | 2021–2023; datetime, contract, price, quantity; 97,705 missing quantity values |
| DeepMM event tape | 760,180 | 2023; timestamp, price, contract; no quantity field |
| FiboMarketMaker quote-state tape | 3,176,022 | 2022 and 2024–2025; bid/ask/spread fields; derived/forward-filled state, not pure matched trades |
| **All candidate partitions** | **6,084,057** | **104 files; 9 invalid price values are flagged in quote-state files** |

The Group7/DeepMM exact-key audit found 709,675 shared (timestamp, contract, normalized price) keys: 93.36% of DeepMM keys. Their exact-key union is 2,198,360, but that is only a duplicate indicator, not a guaranteed unique execution count because same-time, same-price executions may be distinct and source timezone semantics are unresolved.

Files are kept source-separated under data/YYYY/tick_candidates/ and data/YYYY/quote_state/. See [the manifest](data/CANDIDATE_MANIFEST.csv), [the overlap/import report](data/CANDIDATE_IMPORT_REPORT.json), and [the validation report](data/CANDIDATE_VALIDATION.json). Licences for these Drive/GitHub sources are not stated; verify permission before commercial use or further redistribution. Exclude the nine invalid quote-state price rows from price-based analysis until resolved.

## Additional VN30F1M OHLCV bars (separate submodule; not raw ticks)

A second public source is linked as a pinned Git submodule:

- Upstream: [tempusoneps/vn-stock-data](https://github.com/tempusoneps/vn-stock-data)
- Pinned commit: `5c421d8e88eba9653e08c1ffb60fa0ace9d61040`
- Path after recursive clone: `data/bars/tempusoneps-vn-stock-data/datasets/VN30F1M/`
- Verified file metadata at the pinned commit:

| File | Rows | First timestamp | Last timestamp |
|---|---:|---|---|
| `VN30F1M_1m.csv` | 323,942 | 2018-08-13 09:00 | 2024-06-24 14:45 |
| `VN30F1M_5m.csv` | 103,064 | 2018-08-13 09:00 | 2026-10-15 14:45 |
| `VN30F1M_15m.csv` | 28,102 | 2018-08-13 09:00 | 2024-07-23 14:45 |
| **Total** | **455,108** | | |

Schema: `Date,Open,High,Low,Close,Volume`. These are OHLCV bars, not raw trade events or Level-1 order-book updates; do not add them to tick row counts. The upstream repo documents several supported broker sources, but these committed CSVs do not include per-file broker provenance or a frozen roll methodology. There is no upstream LICENSE file, so rights for redistribution are not established.

The submodule pointer preserves source attribution and avoids copying the raw files into this repository. Initialize it with:

```bash
git submodule update --init --recursive
```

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
  MANIFEST_ALGOTRADE_OBI.csv
  profiles/
  bars/tempusoneps-vn-stock-data/  # pinned Git submodule, OHLCV bars only
  coverage_report.json
  external/
  YYYY/algotrade_obi/
scripts/
  profile_staging.py
  sync_hf.py
  validate.py
  validate_candidate_sources.py
  import_candidate_sources.py
  fetch_staging_sources.py
  partition_staging_candidates.py
  download_algotrade_obi.py
  partition_algotrade_obi.py
  dnse_list_contracts.py
  dnse_fetch_ticks.py
  summarize_dnse_probe.py
  fetch_xno_vn30f1m.py
tests/
  test_partition_staging_candidates.py
  test_xno_fetcher.py
sources/
  catalog.json
```

Daily Hugging Face files are stored unchanged under the year of their trading date, for example:

```
data/2025/VN30F2509_20250915.csv.gz
data/2026/VN30F...._20260102.csv.gz
```



## Additional 1-minute OHLCV history (not ticks)

A separate public GitHub source has 323,942 VN30F1M one-minute OHLCV bars from 2018-08-13 09:00 to 2024-06-24 14:45. The inspected file had zero duplicate timestamps and zero invalid OHLCV rows:

| Year | 1m bars | Observed dates |
|---|---:|---:|
| 2018 | 23,804 | 98 |
| 2019 | 60,547 | 250 |
| 2020 | 60,378 | 249 |
| 2021 | 60,654 | 250 |
| 2022 | 60,488 | 249 |
| 2023 | 30,615 | 126 |
| 2024 | 27,456 | 113 |

The source repository does not declare a licence. The importer therefore downloads to ignored local storage and creates separate year partitions under `data/YYYY/bars_1m/tempusoneps/`; these files are not committed and must not be counted as raw tick coverage.

```bash
python -m pip install -r requirements.txt
python scripts/fetch_partition_vn30f_1m_bars.py
```

Source is pinned to commit `68f03b8398516b57414a18da5aebe8ae7c079a82` in [SOURCES.md](SOURCES.md). The importer verifies the source byte count, row count, date range, CSV schema, OHLCV validity and duplicate timestamps before partitioning.

## Expanded raw archive: AlgoTrade 2023–2026

The pinned Hugging Face archive `kotorii1/algotrade-obi-data` is a much larger source than the daily CSV mirror:

| Stream | Rows | First event | Last event |
|---|---:|---|---|
| Derivatives matched trades | 7,904,081 | 2023-01-03 08:45:05.220648 | 2026-06-23 13:15:34.386344 |
| Derivatives order book | 69,847,631 | 2023-01-03 08:45:02.681637 | 2026-06-23 13:15:38.883250 |
| Derivatives order-book size | 80,731,171 | 2023-01-03 08:45:02.681637 | 2026-06-23 13:38:27.913996 |
| VN30 underlying | 2,218,593 | 2023-01-03 09:00:22.249581 | 2026-06-22 14:45:10.394666 |

The source profile reports 862 sessions, of which 861 are complete; the partial 2026-06-23 session is excluded from the complete-session history. The archive is 542,962,104 bytes and expands to about 703 MiB. Its SHA-256 is pinned in `sources/catalog.json`.

The archive is deliberately **not committed to this public repository** because its upstream licence and underlying market-data redistribution rights have not been independently confirmed. Download it into the ignored `data/external/` directory, then partition all streams into year folders:

```bash
git lfs install
git clone --recurse-submodules https://github.com/tvu990034-create/data.git
cd data
# Ensure the pinned Hugging Face submodule's large archive is fetched.
git -C data/external/algotrade-obi-data lfs pull
python -m pip install -r requirements.txt
# Verifies the pinned archive and safely extracts it. If already fetched by LFS, it verifies the existing file.
python scripts/download_algotrade_obi.py
# Writes local Parquet partitions under data/YYYY/algotrade_obi/.
python scripts/partition_algotrade_obi.py --years 2023-2026
```

The script creates local files such as `data/2023/algotrade_obi/derivatives_matched.parquet`, `data/2024/algotrade_obi/derivatives_orderbook.parquet`, and a SHA-256 manifest at `data/MANIFEST_ALGOTRADE_OBI.csv`. It preserves actual contract symbols and does not create a synthetic continuous contract.

The Git submodule `data/2023/algotrade-deepmm` points to the same DeepMM upstream dataset represented by the 760,180 candidate rows above; do not count it as an independent extra source. The OBI source is also linked as a submodule at `data/external/algotrade-obi-data`. Initialize both with `git submodule update --init --recursive`; install Git LFS first so the 542 MB OBI archive can be fetched. Their source licences are not stated.

## Automatic sync

A GitHub Actions workflow is included to fetch the openly declared Hugging Face dataset, validate each compressed file, and commit newly published daily files. It runs on weekdays and can also be started manually from **Actions → Sync public Hugging Face ticks → Run workflow**.

Local equivalent:

```bash
python -m pip install -r requirements.txt
python scripts/sync_hf.py --root data
python scripts/validate.py --root data
```

The sync script only downloads files matching the daily contract/date naming convention from the Hugging Face dataset. Existing local files are not overwritten unless `--force` is passed.


## DNSE direct historical trades API (credentialed probe / possible 2020+ supplement)

DNSE documents a `GET /price/{symbol}/trades` endpoint with matched price, matched quantity, aggressor side and millisecond timestamp in GMT+7. The documented `from`–`to` interval may not exceed one day; responses can be paginated using `nextPageToken`. The docs do **not** guarantee that old data back to 2020 is retained, and the trade endpoint needs a concrete symbol/contract code — do not assume the `VN30F1M` alias is accepted.

The API uses HMAC-SHA256 and requires both an API key and API secret. The bounded GitHub probe workflow was skipped on 2026-12-13 because these two repository secrets were not configured; no DNSE historical data rows were retrieved. This does not prove the provider has no history. Set credentials only in your local shell or the repository's secret store; never commit them to source files:

```bash
# Set these in your local shell, not in a tracked file.
export DNSE_API_KEY="..."
export DNSE_API_SECRET="..."

# First determine which derivative contracts are visible to the API.
python scripts/dnse_list_contracts.py

# Probe a known, actual contract code for one day.
python scripts/dnse_fetch_ticks.py --symbol <actual-contract-code> --start 2023-01-03 --end 2023-01-03

# After confirming retention and historical symbol mapping, fetch date ranges
# for each actual contract (the command accepts one symbol per run).
python scripts/dnse_fetch_ticks.py --symbol <actual-contract-code> --start 2020-01-01 --end 2020-01-31
```

Raw response pages are stored in ignored `staging/dnse/YYYY/<symbol>/` files and hashed in a manifest. The downloader does not silently map expired contracts to a continuous symbol. First test whether the service returns any historical trades for older dates; empty responses can mean the code was not valid on that date or the provider has no retained history. DNSE's current docs do not state a 2020–2026 retention guarantee.

## XNO API: additional 1-minute / 5-minute continuous OHLCV (not ticks)

XNO's official Python SDK exposes historical VN30F1M/VN30F2M OHLCV through its derivatives endpoint. Its public documentation sample starts at **2018-08-13 09:01** for VN30F1M 1m, but that sample does not prove complete history or current retention. The endpoint requires a separate XNO API key; a DNSE key is not interchangeable.

Set the key locally and fetch the 1m alias:

```bash
export XNO_API_KEY="..."
python scripts/fetch_xno_vn30f1m.py --symbol VN30F1M --frequency 1m
```

Optional resolutions: `1m`, `5m`, `15m`, `30m`, `1H`, `1D`. Output is partitioned into `staging/xno/<frequency>/<year>/` with SHA-256 manifests and a profile. No key or raw rows are committed. The workflow can also probe it manually when the repository secret `XNO_API_KEY` is configured and `include_xno` is selected.

**This output is a provider continuous-alias OHLCV bar series. It is not raw matched trades, not Level-1 order book, and not contract-specific execution data.** Keep it in a separate dataset from the raw event/tick archive. Verify roll construction, volume semantics, missing bars, timestamps and session coverage before backtesting.

## Other candidate sources (not auto-published)

For investigation and local staging only:

```bash
python scripts/fetch_staging_sources.py --source google-drive
python scripts/fetch_staging_sources.py --source kaggle
```

These downloads go under `staging/`, which is excluded from Git. Do not move them into the public archive until their license, provenance, exact timestamp coverage, and data schema have been checked.

- Group7 direct Google Drive file: `1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf`, linked by [algotrade-education/Group7](https://github.com/algotrade-education/Group7). Its README describes a tick-level file later resampled to 1-minute bars.
- DeepMM public benchmark folder: [Google Drive](https://drive.google.com/drive/folders/1ZJzFUcxd5mdt8MA9r7lhx3MY1zw1uqdY); README describes raw `datetime,price,tickersymbol` data, exact dates and overlap still unverified.
- Proto/FiboMarketMaker folder: [Google Drive](https://drive.google.com/drive/folders/181d7JcfHilIvviLgEuaDt2VqwZLYnYUF); the project describes VN30F1M/F2M tick/matched/bid-ask data from 2022-01-01 to 2025-08-01.
- Kaggle dataset: [khimduong/vn30-market-making](https://www.kaggle.com/datasets/khimduong/vn30-market-making).

Download the two Drive folders and inspect their contents in ignored staging (no files are published automatically):

```bash
python scripts/fetch_staging_sources.py --source deepmm-public-drive
python scripts/fetch_staging_sources.py --source protomarketmaker-drive
python scripts/profile_staging.py --root staging --out staging/profile.json
python scripts/partition_staging_candidates.py --source all
```

The profiler reports row counts, timestamp ranges, distinct dates/contracts, schema, and a rough timestamp-gap classification. Review its output before deciding which files are raw ticks; minute OHLC files are explicitly classified as bars, not ticks.

The partitioner writes source-separated, compressed CSVs under `staging/yearly/YYYY/` and a SHA-256 manifest. It preserves original columns and contract symbols, and does not merge overlapping sources or upload files to Git. The Google Drive data remains local-only until licence and market-data redistribution rights are checked.

## Data integrity rules

1. Keep the original compressed daily file unchanged.
2. Preserve the actual contract code in each filename; do not silently stitch contract months.
3. Keep timestamps in the source timezone and preserve microseconds.
4. Do not synthesize ticks, carry prices forward, or replace missing days with bars.
5. Keep source URLs, file sizes, and SHA-256 hashes in `data/MANIFEST.csv`.
6. Treat market-order side labels as source-specific; do not assume they are exchange-authoritative without validation.

## Known gaps

- 2020: no public raw VN30F trade-tick source found. 2021-01-01 to 2021-01-14 is also not present in the Group7 file.
- 2021-01-15 to 2023-12-20: Group7 Drive file has 2,147,855 timestamped price/quantity rows across 687 distinct dates and 36 actual contracts. The licence is unknown; staging-only.
- 2022: FiboMarketMaker Drive file has 1,173,837 quote-enriched F1M events across 249 dates; it overlaps Group7 and must be deduplicated.
- 2023-01-03 to 2026-06-22: the pinned Hugging Face archive provides matched trades and two order-book streams; download and partition it locally.
- 2024-01-02 to 2025-04-28: FiboMarketMaker Drive has 1,562,410 quote-enriched F1M rows across 319 dates. The Kaggle candidate reports a similar but not identical row count and is likely overlapping.
- 2025-09-15 to 2026-12-11: the daily Hugging Face CSV mirror extends the recent trade tape.
- 2026-06-23: the AlgoTrade archive has a partial session; the later HF mirror continues through December.
- 2025-04-29 to 2025-09-14 is not filled by the verified sources currently profiled. This is a known interval gap.
- XNO docs show a VN30F1M 1m sample beginning 2018-08-13, but a complete current archive has not yet been fetched because it needs a separate XNO API key.
- A separate private/owner-provided CSV archive is described by BobbyAxerol's market-data project as raw 1m from 2018 to 2026-08-18; no downloadable CSV is present in that public repo tree, so it is not counted.
- The files contain observed data only; none of the above establishes 100% HNX trading-session coverage.

See [SOURCES.md](SOURCES.md) before using or redistributing any data.


## Additional source sweep (2026-12-14)

The expanded source review found no additional public downloadable multi-year raw VN30F1M tick archive beyond the sources already listed above. New leads are recorded in [the source-sweep report](sources/RESEARCH_SWEEP_2026-12-14.md): SSI's batch market-file API and Stockup provide OHLCV bars only; Vietstock provides a licensed live per-deal stream but no documented multi-year backfill; additional AlgoTrade GitHub projects describe private database exports but do not publish their raw files. These sources are not counted toward tick coverage.


### Additional minute-level leads (not raw ticks)

A later GitHub search found three more public Drive folders from VN30F1M strategy projects. They cover various periods from 2021 to 2026 but are explicitly one-minute OHLC/volume aggregates or one retained sample per minute. They are listed in [SOURCES.md](SOURCES.md) and [the source catalog](sources/catalog.json), and must not be counted as raw tick coverage.


## Additional public tick candidate: SearchingTA (2021–2024)

A new public GitHub CSV was independently inspected: 124,026 timestamped rows from 2021-06-01 through 2024-12-31, with price and depth-1 bid/ask fields. It is linked as a pinned submodule at `data/external/algotrade-searchingta`; it is not mirrored because the upstream repository does not state a licence. Automated profiling flags it as sparse/bar-like (median sampled positive gap 54.0 seconds, about 138 records per date), so it is not a full tick tape. The volume field is from `quote.total` (36 rows are blank), monthly contract symbols are omitted, and the source query filters to rows with best bid/ask available. See [SOURCES.md](SOURCES.md) and [the source catalog](sources/catalog.json) for caveats.

To materialize local year partitions:
```bash
git submodule update --init data/external/algotrade-searchingta
python scripts/partition_searchingta_ticks.py
```
This creates ignored files in `data/2021/` through `data/2024/`; it does not merge or deduplicate other feeds. The new source does not close the 2020 gap or the 2025-04-29 to 2025-09-14 interval gap.


Further review of AlgoTrade repositories found two private-database leads, [Intraday-Momentum](https://github.com/algotrade-plutus/Intraday-Momentum) and [QuarterOscillate](https://github.com/algotrade-education/QuarterOscillate). Their public Git trees do not contain raw trade CSV/Parquet files; both require an authorized PostgreSQL export. The source sweep report records the repositories and exclusions.


### DNSE historical tick route — derivative support confirmed, backfill not yet tested

DNSE's current official docs explicitly classify `marketId=DVX` as HNX derivatives and `securityGroupId=FU` as futures, and the historical-trades response includes matched price, matched quantity, side, symbol and millisecond time. This makes DNSE the strongest authenticated route to test for true missing tick intervals. Its retention of expired 2020–2025 contracts is still undocumented; the API key/secret are not configured in this repository, so no historical data have been fetched. The query allows at most one day per request and uses pagination. Start with authenticated instrument discovery and actual contract symbols, not a guessed continuous alias. See [the DNSE source notes](SOURCES.md#19-dnse-derivative-market-support-clarified-historical-retention-still-unknown).


### Best newly found route for the 2020 tick gap: ICE HNX historical feed

ICE's public HNX catalogue lists derivatives/futures coverage, history from February 2020, and tick-by-tick historical archives through ICE Consolidated History (up to 15 years of tick-by-tick Level 1/2/3 files). This is a paid/licensed provider lead, not a downloaded dataset. Before counting it, confirm VN30 index-futures contracts, expired-contract history, trade vs order-book event fields, and sample-day coverage with ICE. FireAnt separately documents actual VN30F1M matched-trade ticks but only about one week fits its 1m-tick AmiBroker cap. FIIN Group's 2020 VN30F API example is daily summary only, not ticks. Details are in [SOURCES.md](SOURCES.md).


### OBI archive: verified interval correction

The 2026-12-14 audit confirmed that the pinned AlgoTrade OBI archive already contains **1,565,989 matched rows over 94 observed dates from 2025-04-29 through 2025-09-14**. The earlier gap note was inaccurate and has been superseded. Overall the matched stream has 7,904,081 rows over 862 dates from 2023-01-03 to 2026-06-23. This still does not cover 2020–2022, and it is not proof of 100% HNX sessions. The archive's matched-volume field is null in 2,539,637 rows.


### HieuQCao public sample (not full coverage)

A further public GitHub candidate contains 10,258 VN30F2501 event-like rows across six sessions (2024-12-30, 2024-12-31 and 2025-01-02, 03, 06, 07). It is excluded from coverage because it is a small sample with no provenance/completeness statement and no upstream LICENSE file. Its source is pinned in [the catalog](sources/catalog.json); see [SOURCES.md](SOURCES.md).


### New 2021–2022 candidate: PostLOBI HERMES matched Parquet

A newly found public GitHub tree contains 66 monthly `derivatives_matched` Parquet files from 2021-01 to 2026-06 (78.7 MB). It may be the first material source for the earlier 2021–2022 period, but its actual rows are not assumed from filenames. The repo pins all 66 Git blob hashes, downloads each file into ignored staging, verifies each SHA-1, and profiles real rows by day/month/year. 2023–2026 likely overlap the existing OBI archive and will not be double-counted. The upstream has no LICENSE, so raw Parquet is not mirrored.


### PostLOBI audit result: 2021–2022 adds 298,120 exact event keys

The public PostLOBI HERMES archive is now fully profiled. It has 9,635,543 rows from 2021-01-15 to 2026-06-23. In 2021–2022, all 1,433,342 Group7 keys are present in PostLOBI, and PostLOBI has 298,120 additional timestamp+contract+price keys. In 2023–2026 its yearly row/null-volume counts match the OBI archive, so these are not counted twice. The raw files remain in local staging because the upstream has no LICENSE. Full details: [profile JSON](data/profiles/POSTLOBI_MATCHED_TICK_AUDIT_2026-12-14.json).
