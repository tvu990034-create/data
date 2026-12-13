# Public-source sweep — 2026-12-14

## Result

No additional public, downloadable, multi-year raw VN30F1M matched-trade archive was verified in this sweep. The existing Hugging Face mirrors remain the only independently downloadable public trade-tick collections already pinned in this repository. The discovered alternatives below are useful leads, but none can honestly be added to raw tick coverage today.

## Newly checked leads

| Source | What is documented | Does it add raw historical ticks? | Repo treatment |
|---|---|---:|---|
| [SSI Market File API](https://developers.ssi.com.vn/en/docs/api-reference/data-marketFile) | Parquet market files at 1m, 15m, 1d. The documented fields are symbol, tradingDate, open, high, low, close, volume. 1m files are weekly; query range is limited to two months; requires the `data:file:get` scope. | No — OHLCV bars only. | Registered as a bar-only supplement. Could be queried for missing minute bars after testing derivative retention and entitlement. |
| [Stockup VN30F1M history](https://stockup.vn/vn30f1m/du-lieu-lich-su/) | Minute bars for continuous VN30 futures aliases since August 2018; deeper historical access depends on account plan. VN30F1M is rolled without price-gap adjustment. | No public raw tick export found. | Registered as a historical-bar lead; do not add to tick counts. |
| [Vietstock DataFeed streaming](https://datafeed.vietstock.vn/Streaming) | Real-time SignalR channel `A-DERIVATIVE-TICKER:VN30F1M`, with per-deal `TradingDate`, `Price`, `Vol`, and sequence/package fields. Requires a DataFeed entitlement. | Per-deal ticks prospectively, but no multi-year historical range documented. | Registered for forward capture only; cannot backfill 2020–2026. |
| [Vietstock demo deals endpoint](https://datafeed.vietstock.vn/Home/ApiDocumentation?selectedApiId=31) | Package/sequence-oriented intraday deal retrieval; documented parameters are contract code and package. | No — no date-range parameter for a multi-year archive. | Not counted. |
| [AlgoTrade Group-11](https://github.com/algotrade-education/Group-11-22125009-22125038) | Project README describes VN30F1M tick-price data from AlgoTrade PaperBroker for 2022–2023 in-sample and 2024-01-02–2025-04-29 out-of-sample. | Potentially, but raw files are not in the public repository. | Private database lead only; requires authorized export. |
| [Hugging Face viewer](https://huggingface.co/datasets/smtrading/VN30F1M/viewer) | 28.6M rows, 2025-09-15–2026-12-11, same fields and range as the existing daily CSV mirror. | Already present; not an independent source. | Do not double-count or import a second copy. |
| [Kaggle VN30 Market Making](https://www.kaggle.com/datasets/khimduong/vn30-market-making) | Candidate quote-bearing data previously profiled as overlapping the FiboMarketMaker Drive files by file hashes. | No independent incremental rows established. | Keep as a duplicate pointer, not a second data source. |

## What was checked on GitHub

The public AlgoTrade project repositories surfaced in search (including Group-11 and the AlgoTrade basis research project) describe extraction from private AlgoTrade database tables such as matched trades and order-book quotes. Their public trees contain source code, parameter files, reports, or backtest outputs, not a raw multi-year market-data archive. Those results are useful leads for an authorized data export, not evidence that the raw files are publicly downloadable.

## Coverage implications

- 2020: still no public raw matched-trade VN30F archive verified.
- 2021-01-01 through 2021-01-14: still absent from the Group7 candidate tape.
- 2021-01-15 through 2023-12-20: Group7 event-level candidate rows exist, but source rights/timezone semantics remain unresolved; DeepMM overlaps heavily.
- 2025-04-29 through 2025-09-14: the pinned OBI archive contains 1,565,989 matched rows across 94 observed dates and 8 symbols. This corrects the earlier gap statement. Calendar completeness is still unverified.
- 2025-09-15 through 2026-12-11: the current Hugging Face daily mirror is already imported.
- 2026-06-23: the OBI archive's final session is partial; the later daily CSV mirror covers subsequent dates.

Do not claim 100% HNX session coverage. Achieving that requires a contract-by-contract, timestamp-level comparison against an authoritative trading calendar and data from a licensed historical tick provider or an authorized exchange/broker archive. Minute bars and live streams do not close historical tick gaps.


## New actual event-level public file found: SearchingTA

The additional search found one more downloadable event-level CSV, distinct from the minute-bar-only Drive leads:
- Source: https://github.com/algotrade-plutus/SearchingTA
- Pinned commit: `b67851597839f5f1a6753ae8fbe9f24f8e17f939`
- File: `2018-01-01-2025-01-10.csv` (misleading filename; observed range is 2021-06-01 to 2024-12-31).
- Profile: 124,026 rows, 900 trading dates, 0 duplicate timestamps; 33,704 rows in 2021, 35,550 in 2022, 28,084 in 2023, 26,688 in 2024.
- Schema: `datetime,price,bid_price,ask_price,volume`.
- Limitations: `volume` comes from `quote.total` rather than `quote.matchedvolume`; output omits the actual contract symbol; query requires depth-1 bid and ask and therefore may omit trades without a quote at that timestamp; downloader session filter is 09:00–14:30. The inspected file has 36 blank `volume` values (other three fields are populated); the partitioner retains these blanks. These rows are not a complete all-trades/all-session HNX feed.
- The staging profiler classifies this file as `possibly_sparse_or_bar_data_review_required`, with median sampled positive gap 54.025649 seconds and about 138 rows per observed date. It is a sparse candidate, not a full tick tape.
- SHA-256: `e36146273fccb7fe557601ccdabd511f0ef9b382eef3430cbe2f5b7771026f23`.
- There is no upstream LICENSE file. The parent repo pins a submodule pointer and provides a local partition script, but does not copy the CSV into the public repo. Local year partitions are git-ignored pending permission/redistribution review.

This adds an independently sourced sparse candidate across part of 2021–2024, but it overlaps the existing Group7, DeepMM and OBI windows. Do not sum rows until an exact overlap/contract mapping audit is completed. It does not provide 2020 ticks. The OBI archive independently contains 94 observed dates in the 2025-04-29–2025-09-14 interval.


## Further AlgoTrade repository checks

The public [Intraday-Momentum](https://github.com/algotrade-plutus/Intraday-Momentum) README describes 2021-06-01–2024-12-31 matched-price/matched-volume ticks but directs users to query a PostgreSQL database and write local files under `trading-data`; no raw data file is committed in its public Git tree. [QuarterOscillate](https://github.com/algotrade-education/QuarterOscillate) likewise documents queries against `quote.matched` / `quote.total`, but publishes code and local-cache instructions rather than a raw dataset. [Statisical-Arbitrage](https://github.com/algotrade-plutus/Statisical-Arbitrage) has only stock/index daily CSV files and optimization results, not VN30F tick data. These are private-data leads, not new downloadable public archives.


## Additional provider checks: DNSE, HNX, Stockup and FinLens

### DNSE: strongest actionable historical trade endpoint

The official DNSE docs now explicitly show:
- `/market/instruments` supports `marketId=DVX` (HNX derivatives) and `securityGroupId=FU` (futures).
- `/price/{symbol}/trades` returns `marketId=DVX` for derivatives, with `matchPrice`, `matchQtty`, `side`, and millisecond `time`.
- Each `from`–`to` request is at most one day; pages use `nextPageToken`.
- The public market-data WebSocket examples show KRX-style futures identifiers such as `41I1G2000`, so symbol mapping must be discovered rather than assuming old `VN30FYYMM` aliases.

Sources:
- https://developers.dnse.com.vn/docs/dnse/get-instruments/
- https://developers.dnse.com.vn/docs/dnse/get-history-trades/
- https://developers.dnse.com.vn/docs/guide/market-data/connect/

This is confirmed support for derivative trade history at the API schema level, but **not confirmed historical retention**. No authenticated data requests were possible because `DNSE_API_KEY` and `DNSE_API_SECRET` were not configured. The existing workflow skips safely in that case. This should be the next controlled backfill test once authorized credentials and actual contract symbols are available.

### HNX official transaction results

The public HNX derivatives results page is an aggregate daily contract report (high/low/open/close, session volumes, OI and settlement price), not a downloadable trade-by-trade tick feed:
- https://knowledge.hnx.vn/vi-vn/phai-sinh/ket-qua-giao-dich.html

### Stockup: tick capture exists only recently

Stockup's 2026-11-28 note says it sourced provider 1m candles before 2026-09-14 and began constructing its own 1m candles from matched ticks on 2026-09-14; the comparison runs through 2026-11-12 (44 tick-derived sessions). The public output is bars/statistics; no raw tick export was found. It does not fill the 2020–2025 gaps:
- https://stockup.vn/nghien-cuu/du-lieu/khoi-luong-lich-su-vn30f1m-doi-nguon-nen/

### FinLens

The current FinLens docs expose VN30F session series and N-minute intraday candles, while its tick-by-tick method is documented for equities. No raw VN30F trade-print export was found:
- https://docs.finlens.vn/mcp/phai-sinh-hang-hoa



## Newly identified paid tick providers and 2020 historical leads

### ICE HNX feed

ICE's HNX catalogue now provides the strongest route to the missing 2020 period:
- HNX feed includes Level 1 and Level 2 market and derivatives data.
- Historical coverage is listed from February 2020.
- ICE Consolidated History is described as a bulk archive of up to 15 years of tick-by-tick Level 1/2/3 market data.
- HNX exchange timestamps are available in native timezone/granularity alongside UTC timestamps.
Source: https://developer.ice.com/fixed-income-data-services/catalog/hanoi-stock-exchange-hnx

This is not a public free download. We have not acquired data or verified that every VN30 index-futures contract (including expired contracts) is included. Ask ICE for samples covering a 2020 session, the 2025 gap and a 2026 session, with exact instrument mapping and both trade events and market-by-price depth.

### FireAnt MetaKit

FireAnt explicitly documents intraday tick mode for Vietnamese derivatives including VN30F1M, with each tick representing a matched trade. It requires a Professional plan, and its AmiBroker 1-million-tick storage cap equates to about one week for VN30F1M. This is a short-window/forward-capture source, not a multi-year bulk archive:
https://help.fireant.vn/fireant-metakit/cac-loai-du-lieu/

### FIIN Group

FIIN Group's public HNX derivatives endpoint shows a 2020 daily row for `VN30F2009` (2020-03-17) with matched price/volume and daily aggregate fields. It may help reconstruct a date/contract cross-check, but this is a daily summary endpoint, not individual tick events:
https://datafeed.fiingroup.vn/api-giao-dich/phai-sinh/phai-sinh/phai-sinh-san-hnx



## OBI archive audit correction — 2026-12-14

A successful GitHub Actions audit downloaded and SHA-256-verified the pinned 542,962,104-byte archive, extracted it using dynamically discovered Parquet roots, and profiled the full `derivatives_matched` stream.

- 7,904,081 rows across 862 observed dates and 46 symbols.
- 2023: 888,282 rows / 249 dates.
- 2024: 983,308 rows / 250 dates.
- 2025: 3,587,545 rows / 249 dates.
- 2026 through 2026-06-23: 2,444,946 rows / 114 dates (the final session is partial).
- Crucially, **2025-04-29–2025-09-14 is not an empty gap in this archive**: 1,565,989 rows, 94 dates and 8 symbols; records appear in all six calendar months from April through September. First timestamp 2025-04-29 08:45:04.861316; last 2025-09-12 14:44:59.988362.
- There are zero null matched prices but 2,539,637 null matched-volume values. Volume semantics remain unresolved.

Workflow: https://github.com/tvu990034-create/data/actions/runs/49141868503  
Metadata artifact: https://github.com/tvu990034-create/data/actions/runs/49141868503/artifacts/16686959022

This corrects the earlier statement that the April–September 2025 window was missing. It does not prove 100% HNX sessions: date-level rows must still be compared to the authoritative exchange calendar, and 2020–2022 remain outside this archive.


## Additional raw-event sample: HieuQCao/Mean-Reversion-on-VN30F1M

The public repository has two microsecond-timestamp CSVs with schema `datetime,tickersymbol,price,volume`, both for `VN30F2501`:
- 2024-12-30–2024-12-31: 3,312 rows (1,786 and 1,526 by day).
- 2025-01-02–2025-01-07: 6,946 rows (980, 2,210, 1,796 and 1,960 by day).
- Total: 10,258 rows over 6 dates. These are actual event-like records but do not appear to be a complete multi-year export; the README does not state provenance or completeness. No LICENSE file found.
- Pinned revision: `a5935ebff2c8b18cae25781fd88eb5dd573eff96`; not mirrored into the public parent repo. A local partitioner keeps the sample separate under `data/YYYY/tick_candidates/hieuqcao_sample/`.


## Newly discovered PostLOBI monthly matched Parquet source (2021–2026)

The public [algotrade-plutus/PostLOBI](https://github.com/algotrade-plutus/PostLOBI) repository at `a12ff80bada3f48dc251eaec37913d3d9f1f0dab` commits 66 files under `HERMES_DATA_ROOT/merged/derivatives_matched/month=YYYY-MM.parquet`, spanning 2021-01 through 2026-06 and totaling 78,697,055 bytes. It includes 12 months each for 2021–2025 and 6 months for 2026. The 2021-01 file is only 1,326 bytes and may be empty/schema-only.

Although the README describes its order-book study as 2023-01–2026-06, the Git tree has the earlier matched-trade monthly files. A pinned manifest records every Git blob SHA-1 and size. A new workflow downloads the 66 Parquets into ignored staging, verifies every Git blob hash, and profiles actual rows/schema/dates. Until that workflow completes, this is a candidate inventory rather than confirmed coverage. The overlapping 2023–2026 interval must not be counted again against the existing OBI archive. No LICENSE was found, so raw files are not re-hosted.


## PostLOBI–Group7 exact-key audit completed

The 2021–2022 PostLOBI monthly Parquets were compared month-by-month against the committed Group7 monthly CSV.GZ files using `timestamp + contract symbol + price rounded to 0.1`.

- PostLOBI: 1,731,462 rows / keys.
- Group7: 1,433,342 rows / keys.
- Shared exact keys: 1,433,342.
- Group7 keys not found in PostLOBI: 0.
- PostLOBI keys not found in Group7: 298,120.

Thus PostLOBI contains every Group7 key and 298,120 additional event keys under the exact-key definition. This does not prove unique exchange execution IDs, but it is strong evidence the earlier monthly Parquets add information beyond Group7. For 2023–2026 the PostLOBI row counts/null-volume counts match OBI, so the two are treated as same-origin duplicates and are not summed.
