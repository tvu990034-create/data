import csv
import gzip
import tempfile
import unittest
from pathlib import Path

from scripts.partition_hieuqcao_sample import partition_file


class HieuQcaoSamplePartitionTests(unittest.TestCase):
    def test_partitions_event_sample_by_year(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "free.csv"
            with source.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["datetime", "tickersymbol", "price", "volume"])
                writer.writerow(["2024-12-31 14:29:00.000001", "VN30F2501", "1345.5", "2"])
            result = partition_file(source, root / "data")
            self.assertEqual(result[0]["year"], 2024)
            self.assertEqual(result[0]["rows"], 1)
            out = root / "data" / "2024" / "tick_candidates" / "hieuqcao_sample" / "VN30F_hieuqcao_free_2024.csv.gz"
            with gzip.open(out, "rt", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["tickersymbol"], "VN30F2501")

    def test_rejects_nonchronological_input(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "free.csv"
            source.write_text(
                """datetime,tickersymbol,price,volume
2025-01-02 09:10:00.000000,VN30F2501,1347.5,1
2025-01-02 09:09:00.000000,VN30F2501,1347.4,1
""",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Non-chronological"):
                partition_file(source, root / "data")


if __name__ == "__main__":
    unittest.main()
