import tempfile
import unittest
from pathlib import Path

import duckdb

from scripts.profile_postlobi_matched import profile


class PostLOBIProfileTests(unittest.TestCase):
    def test_profiles_parquet_by_year_and_day(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            month_dir = root / "HERMES_DATA_ROOT" / "merged" / "derivatives_matched"
            month_dir.mkdir(parents=True)
            db = duckdb.connect()
            try:
                db.execute(
                    f"""
                    COPY (
                      SELECT TIMESTAMP '2021-02-01 09:00:00' AS datetime,
                             'VN30F2102' AS tickersymbol, 1500.0 AS matched_price,
                             1.0 AS matched_volume
                      UNION ALL
                      SELECT TIMESTAMP '2021-02-01 09:00:01',
                             'VN30F2102', 1500.1, 2.0
                    ) TO '{(month_dir / "month=2021-02.parquet").as_posix()}' (FORMAT PARQUET)
                    """
                )
            finally:
                db.close()

            output = root / "profile"
            report = profile(root, output, "test-revision")
            self.assertEqual(report["overall"]["rows"], 2)
            self.assertEqual(report["by_year"][0]["year"], 2021)
            self.assertEqual(report["by_year"][0]["observed_dates"], 1)
            self.assertTrue((output / "POSTLOBI_MATCHED_TICK_BY_DAY.csv").exists())


if __name__ == "__main__":
    unittest.main()
