import csv
import gzip
import tempfile
import unittest
from pathlib import Path

import duckdb

from scripts.audit_postlobi_group7_overlap import audit


class PostLOBIGroup7OverlapTests(unittest.TestCase):
    def test_reports_shared_event_keys_and_source_unique_keys(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            post_dir = root / "post" / "HERMES_DATA_ROOT" / "merged" / "derivatives_matched"
            group_dir = root / "candidate" / "2021" / "tick_candidates" / "group7"
            post_dir.mkdir(parents=True)
            group_dir.mkdir(parents=True)
            db = duckdb.connect()
            try:
                for year in (2021, 2022):
                    for month in range(1, 13):
                        path = post_dir / f"month={year}-{month:02d}.parquet"
                        if year == 2021 and month == 2:
                            query = """
                              SELECT TIMESTAMP '2021-02-08 09:00:00' AS datetime,
                                     'VN30F2102' AS tickersymbol, 1500.0 AS matched_price,
                                     1.0 AS matched_volume
                              UNION ALL
                              SELECT TIMESTAMP '2021-02-08 09:00:01',
                                     'VN30F2102', 1500.1, 2.0
                            """
                        else:
                            query = """
                              SELECT CAST(NULL AS TIMESTAMP) AS datetime,
                                     CAST(NULL AS VARCHAR) AS tickersymbol,
                                     CAST(NULL AS DOUBLE) AS matched_price,
                                     CAST(NULL AS DOUBLE) AS matched_volume
                              WHERE false
                            """
                        db.execute(
                            f"COPY ({query}) TO '{path.as_posix()}' (FORMAT PARQUET)"
                        )
            finally:
                db.close()

            csv_path = group_dir / "GROUP7_2021-02.csv.gz"
            with gzip.open(csv_path, "wt", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["datetime", "tickersymbol", "price", "quantity"])
                writer.writerow(["2021-02-08 09:00:00", "VN30F2102", 1500.0, 1])
                writer.writerow(["2021-02-08 09:00:02", "VN30F2102", 1500.2, 1])

            result = audit(root / "post", root / "candidate", root / "out.json")
            self.assertEqual(result["totals"]["exact_shared_keys"], 1)
            self.assertEqual(result["totals"]["group7_unique_keys_not_in_postlobi"], 1)
            self.assertEqual(result["totals"]["postlobi_unique_keys_not_in_group7"], 1)


if __name__ == "__main__":
    unittest.main()
