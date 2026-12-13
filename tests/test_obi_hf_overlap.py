import csv
import gzip
import tempfile
import unittest
from pathlib import Path

import duckdb

from scripts.audit_obi_hf_overlap import audit


class OBIHFOverlapTests(unittest.TestCase):
    def test_reports_exact_event_key_overlap(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            raw = root / "raw"
            matched = raw / "merged" / "derivatives_matched"
            matched.mkdir(parents=True)
            db = duckdb.connect()
            try:
                db.execute(
                    """
                    COPY (
                      SELECT TIMESTAMP '2025-09-15 09:00:00.000001' AS datetime,
                             'VN30F2509' AS tickersymbol, 1800.0 AS matched_price,
                             2.0 AS matched_volume
                      UNION ALL
                      SELECT TIMESTAMP '2025-09-15 09:00:01.000001',
                             'VN30F2509', 1800.1, 3.0
                    ) TO ? (FORMAT PARQUET)
                    """,
                    [str(matched / "part.parquet")],
                )
            finally:
                db.close()

            day_dir = root / "hf" / "2025"
            day_dir.mkdir(parents=True)
            hf_file = day_dir / "VN30F2509_20250915.csv.gz"
            with gzip.open(hf_file, "wt", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["DateTime", "Volume", "Price", "MarketOrderType"])
                writer.writerow(["2025-09-15 09:00:00.000001", 2, 1800.0, "BUY"])
                writer.writerow(["2025-09-15 09:00:02.000001", 5, 1800.2, "SELL"])

            output = root / "audit.json"
            result = audit(raw, root / "hf", output)
            self.assertEqual(result["exact_timestamp_symbol_price_keys"], 1)
            self.assertEqual(result["exact_timestamp_symbol_price_volume_keys"], 1)
            self.assertEqual(result["shared_observed_dates"], 1)


if __name__ == "__main__":
    unittest.main()
