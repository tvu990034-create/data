# Source register and provenance

Last researched: 2026-12-13. The public parent repository contains the HF daily mirror, Group7/DeepMM candidate event partitions and FiboMarketMaker quote-state partitions. The larger AlgoTrade OBI archive is linked by a pinned Hugging Face submodule; its contents are extracted locally only. Several upstream licences/market-data redistribution rights remain unverified.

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
- Independently re-audited 2026-12-14 by downloading the pinned archive, verifying its SHA-256, extracting it and querying every matched-trade Parquet file. Exact totals: 7,904,081 matched rows, 862 distinct dates, 46 symbols, 2023-01-03 through 2026-06-23. Year totals: 2023 888,282 / 249 dates; 2024 983,308 / 250; 2025 3,587,545 / 249; 2026 2,444,946 / 114. The final 2026-06-23 session is partial; 2026-06-22 is the last complete common session.
- Critical correction: this archive **does contain 1,565,989 matched rows across 94 dates** in the interval 2025-04-29 through 2025-09-14, with 8 symbols; first timestamp 2025-04-29 08:45:04.861316, last 2025-09-12 14:44:59.988362. Rows occur in all six calendar months Apr–Sep 2025. The earlier statement that this period was an empty gap among imported sources was incorrect; this audit supersedes it. 94 observed dates still need reconciliation against the authoritative HNX session calendar before claiming full coverage.
- The source profile and download configuration are documented by [Viendeptrai1/vn30f-grid](https://github.com/Viendeptrai1/vn30f-grid), especially `doc/data/vn30f-huggingface-v1-profile.md` and `configs/datasets/vn30f-huggingface-v1.yaml`.
- Schema (matched): `datetime`, `tickersymbol`, `matched_price`, `matched_volume`. Order book streams include side, depth, price and quantity.
- Initial source-quality warnings: matched volume is null in 2,539,637 rows; its cumulative/incremental semantics are unresolved. Do not assume the volume field is per-trade quantity.
- Licence and original exchange/vendor redistribution rights were not independently verified. The parent repo pins the upstream Hugging Face Git repository as submodule `data/external/algotrade-obi-data` at the same immutable revision. Install Git LFS before clone, then run `git -C data/external/algotrade-obi-data lfs pull`. The archive itself is not copied into the parent Git history; `scripts/download_algotrade_obi.py` verifies the 542,962,104-byte archive and `scripts/partition_algotrade_obi.py` materializes year Parquet partitions locally.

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

## 4. Kaggle — overlapping alternative source (not separately imported)

- Dataset: https://www.kaggle.com/datasets/khimduong/vn30-market-making
- A public research repository lists this as its source for VN30F1M ticks and reports 1,562,136 quote-bearing ticks across 319 trading days from 2024-01-02 to 2025-04-28:
  https://github.com/vinhqdang/quantitative_trading/blob/main/results/real_data_stats.md
- That repository's source register says the Kaggle license was not verified and the provenance of the ticks was not documented:
  https://github.com/vinhqdang/quantitative_trading/blob/main/data/SOURCES.md
- A comparison of the public archive with the four matching FiboMarketMaker Drive files found identical SHA-256 values; do not count Kaggle as another 1.56M independent rows. Its licence and provenance remain unverified, and no second copy is stored.

## 5. Google Drive — AlgoTrade Group7, imported candidate event tape

- Direct public file link: https://drive.google.com/uc?id=1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf
- Linked from: https://github.com/algotrade-education/Group7
- Directly downloaded on 2026-12-13, profiled, then committed as source-separated monthly candidate partitions under `data/YYYY/tick_candidates/group7/`.
- Observed: **2,147,855 rows**, 687 distinct dates, 36 contract symbols; first timestamp `2021-01-15 10:29:55.249470`, last `2023-12-20 14:45:16.676452`.
- Schema: `datetime,tickersymbol,price,quantity`; zero invalid datetime rows in the profiler. Median positive timestamp gap over the sampled adjacent rows: 4.234 seconds.
- The Group7 README says its price and quantity were extracted from a private database and then resampled to one-minute bars for that project's strategy. The file itself is event-like and contains actual monthly VN30F contract symbols.
- Monthly source-preserving CSV.GZ partitions are committed under `data/YYYY/tick_candidates/group7/` (2021–2023). The public source licence and exchange/vendor redistribution rights are not stated; verify permissions before further distribution.
- Exact machine-readable profiling: [`data/profiles/drive_tick_candidates_2026-12-13.json`](data/profiles/drive_tick_candidates_2026-12-13.json).

## 6. Additional AlgoTrade candidate sources — imported separately by event type

### DeepMM public dataset folder
- Folder: https://drive.google.com/drive/folders/1ZJzFUcxd5mdt8MA9r7lhx3MY1zw1uqdY
- Directly profiled: train 599,624 rows / 198 dates; validation 160,556 rows / 51 dates; combined 760,180 rows across 249 dates from 2023-01-03 to 2023-12-29.
- Schema: `datetime,price,tickersymbol`. The two-row test file starts at the same timestamp as validation and is excluded from the count.
- The train/validation rows are linked by the `data/2023/algotrade-deepmm` submodule and are also mirrored by month under `data/2023/tick_candidates/deepmm/`. This Drive copy is an alternative source location, not an extra 760k rows. Group7 and DeepMM share 709,675 exact timestamp+contract+price keys; see `data/CANDIDATE_IMPORT_REPORT.json`.

### Proto/FiboMarketMaker folder
- Folder: https://drive.google.com/drive/folders/181d7JcfHilIvviLgEuaDt2VqwZLYnYUF
- Linked from [algotrade-plutus/FiboMarketMaker](https://github.com/algotrade-plutus/FiboMarketMaker).
- Directly profiled and imported as `quote_state` files (not matched trades) under `data/YYYY/quote_state/algotrade_drive/`:
  - 2022 IS: 1,173,837 rows, 249 dates, 2022-01-04 to 2022-12-30.
  - 2024–2025 OS: 1,562,410 rows, 319 dates, 2024-01-02 to 2025-04-28.
- Also includes VN30F2M companion files: 199,400 rows in 2022 and 240,375 rows in 2024–2025.
- Schema includes `datetime,tickersymbol,price,best-bid,best-ask,spread,date,close`. The upstream `data_loader.py` performs an outer merge of matched trades and bid/ask updates, forward-fills fields, and joins daily closes. This is a quote-enriched, processed event stream, not untouched matched trades.
- The 2024–2025 F1M file overlaps in period/date count with the Kaggle `khimduong/vn30-market-making` candidate (reported 1,562,136 rows over 319 days). It may be a related copy; do not add them together until exact timestamp/contract/price de-duplication is done.
- Monthly files are committed under `data/YYYY/quote_state/algotrade_drive/`. They are quote-enriched processed market-state rows, not untouched matched trades. Licence and original market-data redistribution rights are not stated.

The original source links remain useful for provenance and authorized re-download. The committed file receipt is `data/CANDIDATE_MANIFEST.csv`; the exact Group7/DeepMM overlap audit is `data/CANDIDATE_IMPORT_REPORT.json`; and per-file validation is `data/CANDIDATE_VALIDATION.json`. The import keeps source families separate and does not silently deduplicate same-time, same-price records.

## 7. DNSE LightSpeed OpenAPI — direct historical trades (credentialed candidate)

- Official historical trades documentation: https://developers.dnse.com.vn/docs/dnse/get-history-trades/
- Endpoint: `GET https://openapi.dnse.com.vn/price/{symbol}/trades`
- Fields include `matchPrice`, `matchQtty`, `side`, and `time` (GMT+7).
- Query interval: `to - from` must not exceed one day. Pagination is exposed as `nextPageToken`; the official DNSE Python SDK also passes `nextPageToken` through on subsequent calls.
- Authentication: `X-API-Key` plus `X-Signature` HMAC-SHA256 using the API Secret and a fresh nonce/date on each request. The endpoint documentation uses `X-Aux-Date`.
- Official authentication details: https://developers.dnse.com.vn/docs/guide/intro/authentication/
- Instrument discovery: https://developers.dnse.com.vn/docs/dnse/get-instruments/; the result includes `symbolType` for derivative categories such as VN30F1M, but the historical trade endpoint's path parameter still needs an actual symbol that DNSE accepts.
- Derivatives support is now confirmed in the official schema: the instruments endpoint accepts `marketId=DVX` (HNX derivatives) and `securityGroupId=FU` (futures), and the historical-trades response includes `marketId=DVX`. See https://developers.dnse.com.vn/docs/dnse/get-instruments/ and https://developers.dnse.com.vn/docs/dnse/get-history-trades/.
- The trade route's `symbol` parameter must use an actual accepted contract symbol. Instrument discovery may return KRX-style contract symbols (for example the market-data docs show a `41I1...` future symbol); do not assume `VN30F1M` or old `VN30FYYMM` aliases are accepted. Historical/expired symbol mapping is not proven.
- Current docs do not state how far back the trade-history endpoint retains data. The repository's bounded workflow probe on 2026-12-13 was skipped because `DNSE_API_KEY` and `DNSE_API_SECRET` were not configured; no rows were fetched. It remains unverified and is not counted toward coverage.
- Local scripts: `scripts/dnse_list_contracts.py` and `scripts/dnse_fetch_ticks.py`. Credentials must remain in environment variables `DNSE_API_KEY` and `DNSE_API_SECRET`; the scripts write raw responses into ignored `staging/dnse/` only.

## 8. XNO API — historical continuous-alias OHLCV bars (API key required)

- Official SDK: https://github.com/xno-quant/xnoapi
- PyPI: https://pypi.org/project/xnoapi/
- Documentation: https://xnoapi.readthedocs.io/vi/latest/quickstart.html
- The SDK exposes `get_derivatives_hist("VN30F1M", "1m")`; its current source posts to the XNO derivatives history endpoint and requires an XNO API key.
- Public documentation includes an example whose first displayed VN30F1M 1m bar is `2018-08-13 09:01:00`. This is a sample row, not evidence that the full dataset begins there or has complete coverage to today.
- Supported frequencies documented by the current source include 1m, 5m, 15m, 30m, 1H and 1D.
- Local script: `scripts/fetch_xno_vn30f1m.py`. Set `XNO_API_KEY` in the local environment. It writes year-partitioned compressed OHLCV files and SHA-256 manifests under ignored `staging/xno/`.
- Data type: provider continuous-alias OHLCV bars. It is not matched-trade tick data or order-book data and must not be included in tick coverage totals.
- Coverage retention, continuous contract roll construction, volume units, gaps and commercial redistribution terms require independent verification before research/production use.

## 9. BobbyAxerol — owner-provided 1m CSV bridge (not publicly downloadable)

- Project: https://github.com/BobbyAxerol/trading-historical-data
- Its public source inventory documents a raw VN30F1M historical 1m CSV bridge from 2018 through 2026-08-18, plus a separately derived/adjusted reference file.
- The bridge expects the CSV inputs mounted from a separate owner-provided input directory; the repository's public tree contains the bridge code and tests, but no raw CSV files or public download URL.
- The project explicitly keeps raw OHLCV distinct from the adjusted analytical series. Do not conflate this with the XNO continuous alias, with matched trade events, or with 1m OHLCV generated from ticks.
- Not counted in coverage until the owner-provided files are actually obtained and independently profiled.

## 10. GitHub submodule — tempusoneps VN30F1M OHLCV bars

- Upstream: https://github.com/tempusoneps/vn-stock-data
- Pinned upstream commit: `5c421d8e88eba9653e08c1ffb60fa0ace9d61040`
- Local path: `data/bars/tempusoneps-vn-stock-data`
- Files observed at this exact commit:
  - `datasets/VN30F1M/VN30F1M_1m.csv`: 323,942 rows; 2018-08-13 09:00:00 to 2024-06-24 14:45:00; 16,316,112 bytes.
  - `datasets/VN30F1M/VN30F1M_5m.csv`: 103,064 rows; 2018-08-13 09:00:00 to 2026-10-15 14:45:00; 5,330,965 bytes.
  - `datasets/VN30F1M/VN30F1M_15m.csv`: 28,102 rows; 2018-08-13 09:00:00 to 2024-07-23 14:45:00; 1,449,348 bytes.
- Combined: 455,108 OHLCV bars. Columns: `Date,Open,High,Low,Close,Volume`.
- This is a continuous alias OHLCV dataset, not raw matched trades, not Level-1 quotes and not contract-specific execution history. Keep it separate from tick candidates and do not count it as raw tick coverage.
- Upstream README documents broker providers DNSE, SSI, VPS and VNDirect and a sync interface, but the repository does not pin the broker source used for each existing CSV or the continuous-contract roll method.
- No upstream LICENSE file was found. The submodule pointer links to the public source at a pinned commit; it does not establish redistribution rights.
- Initialize using `git submodule update --init --recursive`.

## 11. Other documented but non-public sources

### Additional AlgoTrade project references
- [algotrade-education/Group14](https://github.com/algotrade-education/Group14) reports raw matched trades and volume from the private AlgoTrade PostgreSQL database for 2022-2025. It does not provide a public raw file or Drive link; credentials are required.
- [algotrade-education/Group17-MeanReversion](https://github.com/algotrade-education/Group17-MeanReversion) reports 196,386 one-minute OHLCV candles from 2023-01-03 to 2026-04-24. This is a useful bar source but not raw ticks.
- [algotrade-plutus/vnf30basis](https://github.com/algotrade-plutus/vnf30basis) reports its private AlgoTrade DB tick/book queries, including front-month futures and top-three book. Some non-tick helper data begins 2020-06, but raw public files are not present in the repository.

- AlgoTrade database projects document VN30F1M trade/tick extraction from private PostgreSQL tables such as quote.matched and quote.futurecontractcode. These are not public raw archives and require authorized database access.
- Example project describing tick data from 2021-06-01 to 2024-12-31: https://github.com/algotrade-plutus/Intraday-Momentum
- DNSE OpenAPI documents a historical-trades endpoint requiring an API key and limiting each request to a maximum one-day interval:
  https://developers.dnse.com.vn/docs/dnse/get-history-trades/
  Derivatives support, historical retention for 2020 onward, and complete VN30F contract coverage have not been established. No credential is stored in this repository.
- Historical OHLC endpoints are not tick data and must not be counted as tick coverage.


## 11. Vietstock DataFeed — live per-deal derivative stream (future capture; not historical backfill)

- Streaming documentation: https://datafeed.vietstock.vn/Streaming
- Derivative deal channel: `A-DERIVATIVE-TICKER:{symbol}`; documented example subscribes to `A-DERIVATIVE-TICKER:VN30F1M`.
- Payload fields include `TradingDate`, `Price`, `Vol`, `Package`, `TotalVol`, `TotalVal`, and change fields. This is per-deal trade data, not OHLC bars.
- The channel is a real-time SignalR/WebSocket feed that requires Vietstock authentication and a product entitlement. It is not a public historical dump and cannot backfill 2020–2026 by itself.
- Vietstock also documents `GET /demo/derivativedeals?code=VN30F2M&package=0` and a history endpoint for OHLC bars. The demo deals endpoint is package/sequence-based intraday data, not a multi-year historical trade archive.
- Data status: useful prospective live capture source if a licensed account is available; no data imported or counted toward historical coverage.

## Candidate import and deduplication status

The 2026-12-13 candidate import wrote **104 files / 6,084,057 rows**:
- Group7: 2,147,855 event rows in 36 files.
- DeepMM: 760,180 price/contract rows in 13 files.
- FiboMarketMaker: 3,176,022 quote-state rows in 55 files.

The Group7/DeepMM exact-key audit used `(timestamp string, contract symbol, normalized decimal price)`:
- 709,675 shared keys.
- 93.3562% of DeepMM keys also occur in Group7.
- Exact-key union: 2,198,360.

This does not prove unique execution identity: same-time, same-price executions may be distinct, and source timezone semantics have not been verified. Therefore the archive keeps the source families separate; use an explicit deduplication policy before deriving a combined tape. The quote-state files are not classified as matched trades. Their nine invalid prices remain present for audit but must be excluded from price-based processing.

All Drive/GitHub candidate source licences are unknown or unstated. Do not redistribute outside this repository until the data owner and original exchange/vendor terms permit it.


## 12. GitHub — tempusoneps/vn-stock-data (VN30F1M one-minute OHLCV supplement)

- Repository: https://github.com/tempusoneps/vn-stock-data
- Pinned source commit: `68f03b8398516b57414a18da5aebe8ae7c079a82`
- File: `datasets/VN30F1M/VN30F1M_1m.csv` (16,316,112 bytes).
- Raw URL: https://raw.githubusercontent.com/tempusoneps/vn-stock-data/68f03b8398516b57414a18da5aebe8ae7c079a82/datasets/VN30F1M/VN30F1M_1m.csv
- Schema: `Date,Open,High,Low,Close,Volume`.
- Observed range: 2018-08-13 09:00 to 2024-06-24 14:45.
- Total: 323,942 one-minute bars. Per year:
  - 2018: 23,804 rows / 98 dates.
  - 2019: 60,547 / 250 dates.
  - 2020: 60,378 / 249 dates.
  - 2021: 60,654 / 250 dates.
  - 2022: 60,488 / 249 dates.
  - 2023: 30,615 / 126 dates.
  - 2024: 27,456 / 113 dates.
- A direct inspection found zero duplicate timestamps and zero invalid OHLCV rows using positive-price, nonnegative-volume and OHLC range checks. The file is chronological.
- The public GitHub repository does not declare a licence. The source is therefore not re-hosted in the parent repository; `scripts/fetch_partition_vn30f_1m_bars.py` downloads the pinned raw file to ignored local storage and partitions it under `data/YYYY/bars_1m/tempusoneps/`.
- This is 1-minute OHLCV, not raw matched trades, not order-book data and not tick-level data. Do not add its row count to any tick coverage total. 2023 and 2024 are partial years in this file.

## Coverage interpretation

A daily file count is not a complete-market-calendar coverage percentage. Before publishing any 100% claim, compare actual timestamps with an authoritative HNX trading calendar, check all sessions and contract rollovers, validate duplicate/missing timestamps, and distinguish trade prints from quote updates and aggregated bars.


## 13. SSI — batch historical OHLCV (not ticks)

- API documentation: https://developers.ssi.com.vn/en/docs/api-reference/data-marketFile
- Endpoint: `GET /api/v3/data/file`; symbol `VN30F1M` can be tested with the account's market-data entitlement.
- The documented downloadable Parquet schema is `symbol,tradingDate,open,high,low,close,volume`.
- 1m data is stored weekly; requests for 1m are limited to a two-month range. 15m files are monthly; daily data is one file per symbol.
- Requires an SSI Bearer token and `data:file:get` scope. The returned `dataLink` is single-file/single-use and expires after 30 minutes.
- The public documentation does not establish the VN30F1M derivative retention window. Test date ranges before relying on it.
- **Classification: OHLCV bars only.** It is not matched-trade ticks or order-book data and must never be added to tick coverage.

## 14. Stockup — continuous VN30F1M minute bars (not ticks)

- Historical data page: https://stockup.vn/vn30f1m/du-lieu-lich-su/
- Stockup states that it stores minute bars for VN30 futures continuous aliases from August 2018; deeper historical access depends on account plan.
- The VN30F1M series rolls nearest-month contracts without adjusting price gaps. Preserve this construction note when using the series.
- No public raw matched-trade download or order-book archive was found in this sweep.
- **Classification: continuous-alias OHLCV bars only.** Not tick coverage.


## 15. Additional Google Drive minute data leads (discovered 2026-12-14; not ticks)

These three folders were found by searching public VN30F1M GitHub projects. They are worth profiling as fallback OHLCV/minute data, but their authors describe aggregation or minute-level sampling rather than full raw trade-event archives.

| Project / source | Public period stated by project | Data granularity | Tick coverage? |
|---|---|---|---:|
| [Tathao1t1/MVP-momentum](https://github.com/Tathao1t1/MVP-momentum) — [Google Drive](https://drive.google.com/drive/folders/1GLcpnhK_eUb9Qnp_T-4Z_VrZWR1185Ta) | 2021-01-15 to 2026-06-23 | 1-minute front-month OHLCV with trade-count and matched-volume fields | No |
| [thachnhb/group9](https://github.com/thachnhb/group9) / [algotrade-education/SMAxRSI](https://github.com/algotrade-education/SMAxRSI) — [Google Drive](https://drive.google.com/drive/folders/1bK3aXEVfabASZs2xV8VBXYA0mXjQtB-A) | 2021-02-08 to 2025-03-19 | Timestamps are floored to the minute and only the first record in each minute is retained | No; lossy sample |
| [nhanbin03/z-bounce](https://github.com/nhanbin03/z-bounce) — [Google Drive](https://drive.google.com/drive/folders/1R84iCUwO-t_aQxzGqmNYGrtEezPttzSK) | 2022-01-01 to 2025-04-29 | 1-minute OHLC created from matched data | No |

The sources are added to `sources/catalog.json` and can be profiled into ignored `staging/` via the candidate-probe workflow. They are not copied into `data/YYYY/` or counted as ticks. The three folders may contain similar AlgoTrade-derived series; do not sum their row counts without exact overlap checks.


## 16. AlgoTrade-Plutus SearchingTA — public matched-price / best-quote CSV candidate

- Repository: https://github.com/algotrade-plutus/SearchingTA
- Pinned revision: `b67851597839f5f1a6753ae8fbe9f24f8e17f939`
- File: `2018-01-01-2025-01-10.csv` (the filename is not the observed data range).
- The actual CSV was inspected: **124,026 rows**, **900 dates**, **0 duplicate timestamps**, **6,973,358 bytes**.
- Observed range: **2021-06-01 09:00:33.039040** through **2024-12-31 14:24:35.032528**. Per year: 2021 33,704 rows / 152 dates; 2022 35,550 / 249; 2023 28,084 / 249; 2024 26,688 / 250.
- Fields: `datetime,price,bid_price,ask_price,volume`.
- README says 2021-06-01 to 2024-11-01, but the CSV actually continues through 2024-12-31.
- The downloader query selects `quote.matched` and joins `quote.futurecontractcode` to the `VN30F1M` alias, plus `quote.total` and depth-1 `quote.bidprice`/`quote.askprice`. It filters to rows with both depth-1 bid and ask and the downloader then filters session time to 09:00–14:30.
- **Important limitations:** actual monthly contract symbols are not preserved in the output. The `volume` field is sourced from `quote.total`, not `quote.matchedvolume`; do not treat it as per-trade matched quantity. Because the query requires best bid and ask at depth 1, it is not a complete, unfiltered trade tape.
- The inspected CSV has 36 blank `volume` values (no blank `price`, `bid_price`, or `ask_price` values). The local partitioner preserves these blanks and reports them in its manifest; it does not fill them with zero.
- Automated profiling classifies the file as `possibly_sparse_or_bar_data_review_required`: the median sampled positive timestamp gap is **54.025649 seconds**, averaging about **138 rows per observed date**. Treat it as a sparse matched-price/quote sample, not a full tick tape.
- SHA-256 of the upstream CSV at the pinned revision: `e36146273fccb7fe557601ccdabd511f0ef9b382eef3430cbe2f5b7771026f23`.
- The public repository has no LICENSE file. For that reason the parent repo links the source as a pinned Git submodule at `data/external/algotrade-searchingta`, but does not copy or redistribute its CSV into the public archive.
- To fetch and partition locally after cloning:
  ```bash
  git submodule update --init data/external/algotrade-searchingta
  python scripts/partition_searchingta_ticks.py
  ```
  The script writes separate gzip files to `data/YYYY/tick_candidates/searchingta/` and a local manifest `data/MANIFEST_SEARCHINGTA_LOCAL.csv`. These outputs are git-ignored pending a rights review. No sources are merged or deduplicated automatically.
- This source overlaps in time with Group7/DeepMM and the AlgoTrade OBI archive; exact deduplication and contract-level validation are still required before combining. Do not add its 124,026 rows to other source totals as if they were independent executions.


## 17. Other AlgoTrade projects checked for raw exports (no additional public tick file)

- [Intraday-Momentum](https://github.com/algotrade-plutus/Intraday-Momentum) describes VN30F1M matched price/volume ticks from 2021-06-01 to 2024-12-31, but its README says data are created by querying a configured PostgreSQL database into a local `trading-data` folder. Its public Git tree contains no raw CSV/Parquet file (only a small report-form ZIP). It is a private-database export lead, not a downloadable archive.
- [QuarterOscillate](https://github.com/algotrade-education/QuarterOscillate) documents `quote.matched` and `quote.total` tick queries and local pickle cache files, but its public tree contains no tick CSV/Parquet export. It requires the Algotrade PostgreSQL configuration.
- [Statisical-Arbitrage](https://github.com/algotrade-plutus/Statisical-Arbitrage) contains daily stock/index CSVs and optimization outputs; no VN30F matched-trade tick file was present in its public tree.
- [FiboMarketMaker](https://github.com/algotrade-plutus/FiboMarketMaker) and [ProtoMarketMaker](https://github.com/algotrade-plutus/ProtoMarketMaker) contain code and refer to Google Drive data already profiled in this repository; no separate committed raw tick archive was found in those public trees.

These projects support the existence of additional private AlgoTrade tick data, but they do not provide another public downloadable file. Obtain an authorized database export or owner-provided archive to extend the missing intervals.


## 18. Stockup — recent tick-derived 1m bars (not a raw historical tick archive)

- Research note: https://stockup.vn/nghien-cuu/du-lieu/khoi-luong-lich-su-vn30f1m-doi-nguon-nen/
- Published 2026-11-28. The article states that prior to 2026-09-14 its VN30F1M 1m candles came from a data provider; from 2026-09-14 Stockup builds the 1m candles from matched trade ticks.
- It compares 40 provider-bar sessions (2026-07-15 to 2026-09-11) with **44 tick-derived sessions** (2026-09-14 to 2026-11-12).
- The publicly exposed series is OHLCV bars/derived market-structure statistics, not a downloadable raw tick file. No raw tick CSV/API endpoint was found.
- Useful evidence for prospective capture after 2026-09-14 only; it does not fill the 2020–2025 gaps and must not count as raw tick rows.


## 19. DNSE derivative-market support clarified (historical retention still unknown)

The current official documentation resolves an important ambiguity:

- [Instrument discovery](https://developers.dnse.com.vn/docs/dnse/get-instruments/) accepts `marketId=DVX` for HNX derivatives and `securityGroupId=FU` for futures. It is authenticated.
- [Historical trades](https://developers.dnse.com.vn/docs/dnse/get-history-trades/) returns `marketId`, `symbol`, `matchPrice`, `matchQtty`, `side`, and millisecond `time`; its schema defines `DVX` as HNX derivatives.
- The query is limited to at most one day and is paginated by `nextPageToken`.
- [Market-data WebSocket docs](https://developers.dnse.com.vn/docs/guide/market-data/connect/) show KRX-format derivative symbols such as `41I1G2000`. This is a warning not to blindly assume a legacy alias such as `VN30F1M` is the correct `symbol` path parameter.
- **Still unknown:** earliest retained date, whether expired VN30F contracts can be queried, and how pre-KRX contract symbols map to the endpoint. The existing DNSE probe workflow skips all requests when the required API key and secret are not configured. No historical rows have been retrieved from this route yet.


## 20. Commercial/provider leads with potential tick history

### 20.1 ICE — strongest candidate for 2020 onward

- HNX coverage catalogue: https://developer.ice.com/fixed-income-data-services/catalog/hanoi-stock-exchange-hnx
- ICE states HNX data include Level 1 and Level 2 market and derivatives data, with streaming, historical and end-of-day access.
- Catalogue history start: **February 2020**; asset classes include futures.
- ICE says HNX timestamps are available in native exchange time zones and granularity, alongside ICE UTC timestamps.
- The product page links to ICE Consolidated History, described by ICE as a bulk archive with up to 15 years of tick-by-tick Level 1/2/3 market data files.
- **Not yet verified:** whether the specific VN30 index-futures contracts are present for every session from 2020; whether expired contracts are retained; whether the extract includes raw matched trades, only market-by-price snapshots, or both; per-event fields; price/licensing terms; and redistribution permission.
- Next action: request a one-day sample for an actual VN30 futures contract from 2020, a 2025-05 date, and a current 2026 contract; ask ICE to confirm contract identifiers, tick/trade event types, order-book depth, native timestamps, and bulk export options.
- Status: high-priority paid data-vendor lead; no data received or counted toward coverage.

### 20.2 FireAnt MetaKit — true derivative ticks, very short retained window in AmiBroker

- Documentation: https://help.fireant.vn/fireant-metakit/cac-loai-du-lieu/
- FireAnt explicitly supports Vietnamese derivatives such as `VN30F1M` with intraday tick mode; each tick corresponds to one matched trade.
- Requires at least the Professional plan.
- FireAnt notes AmiBroker can store 500,000 ticks in version 6.2 or 1,000,000 in version 6.3+; for a heavily traded symbol such as VN30F1M, one million ticks represent only about one week.
- This may be useful for short-window cross-validation or forward capture, but it is not evidence of a 2020–2025 bulk archive. No public raw download URL/API was found.
- Do not count toward historical tick coverage.

### 20.3 FIIN Group — daily HNX derivatives summaries (not ticks)

- API documentation: https://datafeed.fiingroup.vn/api-giao-dich/phai-sinh/phai-sinh/phai-sinh-san-hnx
- API name: `/Market/GetHnxDerivative`.
- The public example contains a daily row for contract `VN30F2009` on 2020-03-17, including matched price/volume, total daily matched volume, OHLC and foreign-trade aggregates.
- Useful for verifying historical contract codes, dates and daily volume totals, subject to account access.
- It is one row per contract/day, not the underlying transaction-by-transaction feed. Do not count it as ticks.


### Independent OBI archive audit (2026-12-14)

The parent repo added a repeatable audit workflow and successfully ran it:
- Workflow: https://github.com/tvu990034-create/data/actions/runs/49141868503
- Metadata artifact: https://github.com/tvu990034-create/data/actions/runs/49141868503/artifacts/16686959022
- Total matched rows: **7,904,081** across **862** observed dates and **46** monthly contracts/symbols.
- Year summary:
  | Year | Rows | Observed dates | Range |
  |---|---:|---:|---|
  | 2023 | 888,282 | 249 | 2023-01-03 – 2023-12-29 |
  | 2024 | 983,308 | 250 | 2024-01-02 – 2024-12-31 |
  | 2025 | 3,587,545 | 249 | 2025-01-02 – 2025-12-31 |
  | 2026 | 2,444,946 | 114 | 2026-01-05 – 2026-06-23 (last day partial) |
- Re-audit of the previously assumed gap **2025-04-29 to 2025-09-14** found **1,565,989 rows / 94 observed dates / 8 symbols**, with records in April, May, June, July, August and September 2025. It is not an empty period in this archive.
- Data quality: zero null matched-price rows; **2,539,637 null matched-volume rows**. Volume semantics remain unresolved. Source timestamps are timezone-naive and require the upstream Asia/Ho_Chi_Minh assumption to be independently validated.
- This is an observed-date audit, not an HNX-calendar coverage percentage. Do not call it 100% until each observed date is checked against the official HNX session calendar and contract continuity is verified.
- The profile is metadata-only; it did not copy raw data into parent Git history.


## 21. HieuQCao — small public VN30F2501 matched-event samples (not historical coverage)

- Repository: https://github.com/HieuQCao/Mean-Reversion-on-VN30F1M
- Pinned revision: `a5935ebff2c8b18cae25781fd88eb5dd573eff96`
- The repository has no LICENSE file and its README does not describe provenance or completeness. Raw samples are not copied into the parent Git history.
- `img/Data/free.csv`: 3,312 event-like rows on 2024-12-30 (1,786) and 2024-12-31 (1,526); range 09:00:46.610671–14:29:52.348997.
- `img/Data/free_2.csv`: 6,946 rows on 2025-01-02 (980), 2025-01-03 (2,210), 2025-01-06 (1,796) and 2025-01-07 (1,960); range 09:10:46.524113–14:45:19.685476.
- Combined: **10,258 rows over 6 observed dates**, schema `datetime,tickersymbol,price,volume`, contract `VN30F2501`.
- These files are event-like (microsecond timestamps), but they are very small samples and the project does not state whether they are complete session exports. Treat them as sparse samples only. Do not count them as full tick coverage or merge with OBI/Group7/SearchingTA without an overlap audit.
- The parent repo includes a local partitioner at `scripts/partition_hieuqcao_sample.py`. It writes source-separated, git-ignored CSV.GZ files under `data/2024/tick_candidates/hieuqcao_sample/` and `data/2025/tick_candidates/hieuqcao_sample/`.


## 22. AlgoTrade-Plutus PostLOBI — committed monthly HERMES matched-trade Parquet (2021–2026; profile pending)

- Repository: https://github.com/algotrade-plutus/PostLOBI
- Pinned revision: `a12ff80bada3f48dc251eaec37913d3d9f1f0dab`
- Stream: `HERMES_DATA_ROOT/merged/derivatives_matched/month=YYYY-MM.parquet`
- The public Git tree contains **66 monthly Parquet blobs / 78,697,055 bytes** from 2021-01 through 2026-06:
  - 2021: 12 monthly files
  - 2022: 12
  - 2023: 12
  - 2024: 12
  - 2025: 12
  - 2026: 6
- Note: the 2021-01 file is only 1,326 bytes and may be schema-only/empty. File names alone do not establish any observed tick rows.
- The README describes the study itself as using order-book data from 2023-01 to 2026-06, but the repository tree also contains earlier monthly `derivatives_matched` Parquets. These earlier files are being downloaded from the pinned commit, verified against their Git blob SHA-1 and profiled by day/month/year before deciding whether they add genuine 2021–2022 matched trades.
- **Likely source overlap:** 2023-01 through 2026-06 may duplicate the existing OBI archive's HERMES data. Do not add row counts until exact event-key or source-hash comparison is performed.
- No upstream LICENSE file was found. Raw Parquet is not mirrored in this parent repo; local downloads go to ignored `staging/postlobi/` and only metadata profiles are uploaded as Actions artifacts.
- Source inventory: [POSTLOBI matched Parquet manifest](POSTLOBI_MATCHED_MANIFEST_2026-12-14.json). Workflow: [Audit PostLOBI matched history](../.github/workflows/audit-postlobi-matched.yml).


### PostLOBI verified profile and Group7 overlap (2026-12-14)

CI downloaded all 66 pinned Parquets and verified their Git blob hashes. The resulting profile is **9,635,543 matched rows / 1,337 observed dates / 70 symbols**, 2021-01-15 through 2026-06-23; schema `datetime,tickersymbol,matched_price,matched_volume`. There are no null timestamps, symbols or prices, but **3,230,004 null matched_volume** values.

| Year | Rows | Observed dates |
|---|---:|---:|
| 2021 | 794,108 | 226 |
| 2022 | 937,354 | 249 |
| 2023 | 888,282 | 249 |
| 2024 | 983,308 | 250 |
| 2025 | 3,587,545 | 249 |
| 2026 through 23 June | 2,444,946 | 114 |

The 2021–2022 subset was compared with Group7 using timestamp + contract + price rounded to one tick (0.1):
- Group7: 1,433,342 rows / distinct keys.
- Shared exact keys: **1,433,342 (100%)**.
- Group7 keys not present in PostLOBI: **0**.
- PostLOBI keys not present in Group7: **298,120**.

This means PostLOBI is a strict exact-key superset of Group7 over the tested 2021–2022 files. The 298,120 are additional exact keys, not an exchange execution-ID proof; timezone, event semantics and duplicate executions still need validation. Do not add the full 1.73m PostLOBI rows to the Group7 count. For 2023–2026, PostLOBI row counts and null-volume counts match OBI by year, so those are treated as same-origin duplicates and are not added again.

- Profile + overlap workflow: https://github.com/tvu990034-create/data/actions/runs/49145279203
- Metadata artifact: https://github.com/tvu990034-create/data/actions/runs/49145279203/artifacts/16689382255
- Machine-readable summary: [POSTLOBI profile](data/profiles/POSTLOBI_MATCHED_TICK_AUDIT_2026-12-14.json)
