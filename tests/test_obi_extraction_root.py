import tempfile
import unittest
from pathlib import Path

from scripts.download_algotrade_obi import find_raw_root
from scripts.profile_algotrade_obi_coverage import locate_raw_root


class OBIExtractionRootTests(unittest.TestCase):
    def test_detects_nested_data_raw_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            raw_root = base / "wrapper" / "data" / "raw"
            matched = raw_root / "merged" / "derivatives_matched"
            matched.mkdir(parents=True)
            (matched / "part-000.parquet").write_bytes(b"test")

            self.assertEqual(find_raw_root(base), raw_root.resolve())
            self.assertEqual(locate_raw_root(base), raw_root.resolve())

    def test_detects_raw_root_without_wrapper(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            raw_root = Path(temp_dir)
            matched = raw_root / "merged" / "derivatives_matched"
            matched.mkdir(parents=True)
            (matched / "part-000.parquet").write_bytes(b"test")

            self.assertEqual(find_raw_root(raw_root), raw_root.resolve())
            self.assertEqual(locate_raw_root(raw_root), raw_root.resolve())

    def test_returns_none_when_no_matched_parquet_exists(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            self.assertIsNone(find_raw_root(Path(temp_dir)))


if __name__ == "__main__":
    unittest.main()
