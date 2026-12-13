# Source register and provenance

Last researched: 2026-12-13. Automated mirroring is limited to the daily CSV mirror whose dataset card declares Apache-2.0. Other datasets are either linked by submodule or downloaded locally only until redistribution rights are verified.

## 1. Hugging Face — AlgoTrade raw archive (large matched-trade + order-book source)

- Dataset: https://huggingface.co/datasets/kotorii1/algotrade-obi-data
- Immutable revision: `5b7973e3bdbea1c599267ec77aa2dad934ed1242`
- Pinned archive: https://huggingface.co/datasets/kotorii1/algotrade-obi-data/resolve/5b7973e3bdbea1c599267ec77aa2dad934ed1242/data_raw.zip
- Archive bytes: `542,962,104`
- Archive SHA-256: `0864bdefef5050ccb8dcb7c2fed1ee966d379ef681b3be08c340bfbff4c98bc3`
- Profiled rows:
  - Derivatives matched trades: 7,904,081
  - Derivatives order-book prices: 69,847,631
  - Derivatives order-book size: 80,731,171
  - VN30 underlying: 2,218,593
- Profiled period: 2023-01-03 through 2026-06-23 (partial final session); last complete common session 2026-06-22. The published profile reports 862 sessions including one partial final session, 861 complete.
- The source profile and download configuration are documented by [Viendeptrai1/vn30f-grid](https://github.com/Viendeptrai1/vn30f-grid), especially `doc/data/vn30f-huggingface-v1-profile.md` and `configs/datasets/vn30f-huggingface-v1.yaml`.
- Schema (matched): `datetime`, `tickersymbol`, `matched_price`, `matched_volume`. Order book streams include side, depth, price and quantity.
- Initial source-quality warnings: matched volume is null in 2,539,637 rows; its cumulative/incremental semantics are unresolved. Do not assume the volume field is per-trade quantity.
- Licence and original exchange/vendor redistribution rights were not independently verified. This repository provides a hash-pinned downloader and year-partitioner, but writes to git-ignored local storage only. It does not re-host the archive.

## 2. GitHub submodule — AlgoTrade raw 2023 trade sample

- Upstream: https://github.com/algotrade-plutus/deepmm
- Pinned commit: `f20cc49afa0a4c3f1dbc97b7d0677677443c369a`
- Local path: `data/2023/algotrade-deepmm` (Git submodule)
- `datasetATDB/train.csv`: 599,624 events, 2023-01-03 to 2023-10-19, 198 distinct dates.
- `datasetATDB/val.csv`: 160,556 events, 2023-10-20 to 2023-12-29, 51 distinct dates.
- Combined: 760,180 trade events across 249 distinct dates. `test.csv` has only two rows and overlaps the start of validation, so it is excluded from this total.
- Schema: `datetime,price,tickersymbol`; timestamp microseconds retained, but no volume or order-book fields.
- Initialize via `git clone --recurse-submodules` or `git submodule update --init --recursive`.
- Upstream repository does not include a licence file; the source remains linked, not copied into this repository.

## 3. Hugging Face — automated daily CSV mirror

- Dataset: https://huggingface.co/datasets/smtrading/VN30F1M_CSV
- File listing: https://huggingface.co/datasets/smtrading/VN30F1M_CSV/tree/main
- Companion viewer: https://huggingface.co/datasets/smtrading/VN30F1M/viewer
- Observed data range in viewer: 2025-09-15 to 2026-12-11 (last date shown when researched).
- Viewer schema: DateTime, Volume, Price, MarketOrderType.
- Dataset page declares Apache-2.0.
- Mirror policy: daily gzip CSVs are downloaded unchanged into data/YYYY/.
- Important limitation: a dataset card's declared license is not a separate confirmation from HNX or the original market-data vendor. Review the terms before commercial redistribution or production use.

## 4. Kaggle — local staging only

- Dataset: https://www.kaggle.com/datasets/khimduong/vn30-market-making
- A public research repository lists this as its source for VN30F1M ticks and reports 1,562,136 quote-bearing ticks across 319 trading days from 2024-01-02 to 2025-04-28:
  https://github.com/vinhqdang/quantitative_trading/blob/main/results/real_data_stats.md
- That repository's source register says the Kaggle license was not verified and the provenance of the ticks was not documented:
  https://github.com/vinhqdang/quantitative_trading/blob/main/data/SOURCES.md
- Mirror policy: the helper can download the public Kaggle archive into ignored staging/ only. Do not publish the extracted data until license and provenance are confirmed.

## 5. Google Drive — local staging only

- Direct public file link: https://drive.google.com/uc?id=1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf
- Linked from: https://github.com/algotrade-education/Group7
- The project's README describes tick-level VN30F1M data covering in-sample 2021–2022 and out-of-sample 2023; it says the raw data contains price, volume, and contract-symbol information and is later resampled to one-minute data by that project.
- License and independent provenance are not stated in the publishing repository.
- Mirror policy: download to ignored staging/ only. The source's claimed date range is not treated as validated until file timestamps are inspected.

## 6. Additional Google Drive candidates — local staging only

### AlgoTrade DeepMM public benchmark folder
- Folder: https://drive.google.com/drive/folders/1ZJzFUcxd5mdt8MA9r7lhx3MY1zw1uqdY
- Linked by [algotrade-plutus/deepmm](https://github.com/algotrade-plutus/deepmm).
- Its dataset guide describes raw `datetime,price,tickersymbol` records in `train.csv`, `test.csv`, and `val.csv`. The public GitHub copy's train/val samples cover 2023-01-03 to 2023-12-29, but the Drive folder could differ or contain additional partitions.
- Exact full-folder dates, duplicates, and licence are not yet verified. Download to ignored staging only.

### AlgoTrade Proto/FiboMarketMaker data folder
- Folder: https://drive.google.com/drive/folders/181d7JcfHilIvviLgEuaDt2VqwZLYnYUF
- Linked by [algotrade-plutus/FiboMarketMaker](https://github.com/algotrade-plutus/FiboMarketMaker), [algotrade-plutus/ProtoMarketMaker](https://github.com/algotrade-plutus/ProtoMarketMaker), and [hdkhoaapcs22/CS408-22125009-22125038-Mean-Reversion](https://github.com/hdkhoaapcs22/CS408-22125009-22125038-Mean-Reversion).
- The Fibo project claims 2022-01-01 to 2025-08-01 and describes tick/matched data, bid/ask and daily close for VN30F1M and VN30F2M. The exact files may include derived/resampled data; profile before classifying as raw ticks.
- Licence and original market-data redistribution rights are not stated. Download to ignored staging only.

Commands:

```bash
python scripts/fetch_staging_sources.py --source deepmm-public-drive
python scripts/fetch_staging_sources.py --source protomarketmaker-drive
python scripts/profile_staging.py --root staging --out staging/profile.json
```

The profile report is an investigation aid, not a coverage certificate. Verify raw event semantics, contract symbols, timezone, duplicates, and HNX session coverage before importing.

## 7. DNSE LightSpeed OpenAPI — direct historical trades (credentialed candidate)

- Official historical trades documentation: https://developers.dnse.com.vn/docs/dnse/get-history-trades/
- Endpoint: `GET https://openapi.dnse.com.vn/price/{symbol}/trades`
- Fields include `matchPrice`, `matchQtty`, `side`, and `time` (GMT+7).
- Query interval: `to - from` must not exceed one day. Pagination is exposed as `nextPageToken`; the official DNSE Python SDK also passes `nextPageToken` through on subsequent calls.
- Authentication: `X-API-Key` plus `X-Signature` HMAC-SHA256 using the API Secret and a fresh nonce/date on each request. The endpoint documentation uses `X-Aux-Date`.
- Official authentication details: https://developers.dnse.com.vn/docs/guide/intro/authentication/
- Instrument discovery: https://developers.dnse.com.vn/docs/dnse/get-instruments/; the result includes `symbolType` for derivative categories such as VN30F1M, but the historical trade endpoint's path parameter still needs an actual symbol that DNSE accepts.
- Current docs do not state how far back the trade-history endpoint retains data. A request for an old date may return no rows or reject an expired contract. It is therefore an unverified candidate, not counted toward coverage until probed.
- Local scripts: `scripts/dnse_list_contracts.py` and `scripts/dnse_fetch_ticks.py`. Credentials must remain in environment variables `DNSE_API_KEY` and `DNSE_API_SECRET`; the scripts write raw responses into ignored `staging/dnse/` only.

## 8. Other documented but non-public sources

- AlgoTrade database projects document VN30F1M trade/tick extraction from private PostgreSQL tables such as quote.matched and quote.futurecontractcode. These are not public raw archives and require authorized database access.
- Example project describing tick data from 2021-06-01 to 2024-12-31: https://github.com/algotrade-plutus/Intraday-Momentum
- DNSE OpenAPI documents a historical-trades endpoint requiring an API key and limiting each request to a maximum one-day interval:
  https://developers.dnse.com.vn/docs/dnse/get-history-trades/
  Derivatives support, historical retention for 2020 onward, and complete VN30F contract coverage have not been established. No credential is stored in this repository.
- Historical OHLC endpoints are not tick data and must not be counted as tick coverage.

## Coverage interpretation

A daily file count is not a complete-market-calendar coverage percentage. Before publishing any 100% claim, compare actual timestamps with an authoritative HNX trading calendar, check all sessions and contract rollovers, validate duplicate/missing timestamps, and distinguish trade prints from quote updates and aggregated bars.
