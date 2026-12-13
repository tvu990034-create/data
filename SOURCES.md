# Source register and provenance

Last researched: 2026-12-13. Only data explicitly marked as safe for automated mirroring is fetched by GitHub Actions.

## 1. Hugging Face — automated source

- Dataset: https://huggingface.co/datasets/smtrading/VN30F1M_CSV
- File listing: https://huggingface.co/datasets/smtrading/VN30F1M_CSV/tree/main
- Companion viewer: https://huggingface.co/datasets/smtrading/VN30F1M/viewer
- Observed data range in viewer: 2025-09-15 to 2026-12-11 (last date shown when researched).
- Viewer schema: DateTime, Volume, Price, MarketOrderType.
- Dataset page declares Apache-2.0.
- Mirror policy: daily gzip CSVs are downloaded unchanged into data/YYYY/.
- Important limitation: a dataset card's declared license is not a separate confirmation from HNX or the original market-data vendor. Review the terms before commercial redistribution or production use.

## 2. Kaggle — local staging only

- Dataset: https://www.kaggle.com/datasets/khimduong/vn30-market-making
- A public research repository lists this as its source for VN30F1M ticks and reports 1,562,136 quote-bearing ticks across 319 trading days from 2024-01-02 to 2025-04-28:
  https://github.com/vinhqdang/quantitative_trading/blob/main/results/real_data_stats.md
- That repository's source register says the Kaggle license was not verified and the provenance of the ticks was not documented:
  https://github.com/vinhqdang/quantitative_trading/blob/main/data/SOURCES.md
- Mirror policy: the helper can download the public Kaggle archive into ignored staging/ only. Do not publish the extracted data until license and provenance are confirmed.

## 3. Google Drive — local staging only

- Direct public file link: https://drive.google.com/uc?id=1BU9X7Ipxa4BjMNG5wRC53XcuspfxHnBf
- Linked from: https://github.com/algotrade-education/Group7
- The project's README describes tick-level VN30F1M data covering in-sample 2021–2022 and out-of-sample 2023; it says the raw data contains price, volume, and contract-symbol information and is later resampled to one-minute data by that project.
- License and independent provenance are not stated in the publishing repository.
- Mirror policy: download to ignored staging/ only. The source's claimed date range is not treated as validated until file timestamps are inspected.

## 4. Other documented but non-public sources

- AlgoTrade database projects document VN30F1M trade/tick extraction from private PostgreSQL tables such as quote.matched and quote.futurecontractcode. These are not public raw archives and require authorized database access.
- Example project describing tick data from 2021-06-01 to 2024-12-31: https://github.com/algotrade-plutus/Intraday-Momentum
- DNSE OpenAPI documents a historical-trades endpoint requiring an API key and limiting each request to a maximum one-day interval:
  https://developers.dnse.com.vn/docs/dnse/get-history-trades/
  Derivatives support, historical retention for 2020 onward, and complete VN30F contract coverage have not been established. No credential is stored in this repository.
- Historical OHLC endpoints are not tick data and must not be counted as tick coverage.

## Coverage interpretation

A daily file count is not a complete-market-calendar coverage percentage. Before publishing any 100% claim, compare actual timestamps with an authoritative HNX trading calendar, check all sessions and contract rollovers, validate duplicate/missing timestamps, and distinguish trade prints from quote updates and aggregated bars.
