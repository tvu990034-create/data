import csv
import gzip
import tempfile
import unittest
from pathlib import Path

from scripts.partition_searchingta_ticks import partition_file


class SearchingTAPartitionTests(unittest.TestCase):
    def test_partitions_by_year_and_preserves_columns(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.csv"
            with source.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["datetime", "price", "bid_price", "ask_price", "volume"])
                writer.writerow(["2021-12-31 14:20:00.000001", "1500.0", "1499.9", "1500.0", "100"])
                writer.writerow(["2022-01-03 09:00:00.000002", "1500.1", "1500.0", "1500.1", "110"])

            output_root = root / "data"
            result = partition_file(source, output_root)

            self.assertEqual(result["rows"], 2)
            self.assertEqual([item["year"] for item in result["years"]], [2021, 2022])
            self.assertEqual([item["rows"] for item in result["years"]], [1, 1])

            year_file = (
                output_root / "2021" / "tick_candidates" / "searchingta"
                / "VN30F1M_searchingta_2021.csv.gz"
            )
            with gzip.open(year_file, "rt", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["datetime"], "2021-12-31 14:20:00.000001")
            self.assertEqual(rows[0]["volume"], "100")

    def test_preserves_missing_volume_instead_of_filling_zero(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.csv"
            source.write_text(
                """datetime,price,bid_price,ask_price,volume
2022-01-03 09:00:00.000002,1500,1500,1500.1,
""",
                encoding="utf-8",
            )
            result = partition_file(source, root / "data")
            self.assertEqual(result["missing_volume_rows"], 1)
            year_file = (
                root / "data" / "2022" / "tick_candidates" / "searchingta"
                / "VN30F1M_searchingta_2022.csv.gz"
            )
            with gzip.open(year_file, "rt", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["volume"], "")

    def test_rejects_out_of_order_rows(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.csv"
            source.write_text(
                """datetime,price,bid_price,ask_price,volume
2022-01-03 09:00:00.000002,1500,1500,1500.1,100
2021-12-31 14:20:00.000001,1500,1499.9,1500,110
""",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "not chronological"):
                partition_file(source, root / "data")


if __name__ == "__main__":
    unittest.main()
