from __future__ import annotations

import csv
import gzip
import hashlib
import importlib.util
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "partition_staging_candidates.py"
SPEC = importlib.util.spec_from_file_location("partition_staging_candidates", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class PartitionStagingCandidatesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.csv"
        self.output = self.root / "yearly"

        rows = [
            {"datetime": "2021-01-15 10:00:00.000001", "tickersymbol": "VN30F2101", "price": "1200.1", "quantity": "1"},
            {"datetime": "2021-01-15 10:00:00.000002", "tickersymbol": "VN30F2101", "price": "1200.2", "quantity": "2"},
            {"datetime": "2022-01-04 09:00:00.000001", "tickersymbol": "VN30F2201", "price": "1300.1", "quantity": "3"},
        ]
        with self.source.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def digest(self, path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_partitions_by_year_and_preserves_rows(self) -> None:
        records = MODULE.partition_one("group7", self.source, self.output, False)
        self.assertEqual([record["year"] for record in records], [2021, 2022])
        self.assertEqual([record["rows"] for record in records], [2, 1])

        p2021 = self.output / "2021" / "group7.csv.gz"
        p2022 = self.output / "2022" / "group7.csv.gz"
        self.assertTrue(p2021.exists())
        self.assertTrue(p2022.exists())

        with gzip.open(p2021, "rt", encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["tickersymbol"], "VN30F2101")
        self.assertEqual(rows[1]["quantity"], "2")

        with gzip.open(p2022, "rt", encoding="utf-8", newline="") as stream:
            rows_2022 = list(csv.DictReader(stream))
        self.assertEqual(len(rows_2022), 1)
        self.assertEqual(rows_2022[0]["datetime"], "2022-01-04 09:00:00.000001")

    def test_output_is_reproducible_when_forced(self) -> None:
        MODULE.partition_one("group7", self.source, self.output, False)
        path = self.output / "2021" / "group7.csv.gz"
        first = self.digest(path)
        MODULE.partition_one("group7", self.source, self.output, True)
        second = self.digest(path)
        self.assertEqual(first, second)

    def test_existing_output_is_not_overwritten_without_force(self) -> None:
        MODULE.partition_one("group7", self.source, self.output, False)
        path = self.output / "2021" / "group7.csv.gz"
        original = self.digest(path)
        with self.assertRaises(FileExistsError):
            MODULE.partition_one("group7", self.source, self.output, False)
        self.assertEqual(self.digest(path), original)

    def test_bad_timestamp_removes_incomplete_temporary_files(self) -> None:
        with self.source.open("a", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["not-a-date", "VN30F2201", "1", "1"])
        with self.assertRaises(ValueError):
            MODULE.partition_one("bad", self.source, self.output, False)
        self.assertFalse((self.output / "2021" / "bad.csv.gz").exists())
        self.assertFalse((self.output / "2021" / "bad.csv.gz.part").exists())


if __name__ == "__main__":
    unittest.main()
