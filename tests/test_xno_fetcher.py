from __future__ import annotations

import base64
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "fetch_xno_vn30f1m.py"
SPEC = importlib.util.spec_from_file_location("fetch_xno_vn30f1m", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC is not None and SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class XNOFetcherTests(unittest.TestCase):
    def test_parse_base64_gzip_csv_payload(self) -> None:
        csv_text = (
            "Date,time,Open,High,Low,Close,volume\n"
            "2018-08-13,09:01:00,943,943.1,942.9,943.1,220\n"
        )
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb") as stream:
            stream.write(csv_text.encode("utf-8"))
        payload = json.dumps({"base64": base64.b64encode(buffer.getvalue()).decode()}).encode()
        rows, fields = MODULE.parse_response(payload, "application/json")
        self.assertEqual(len(rows), 1)
        self.assertIn("Open", fields)
        normalized = MODULE.normalize_row(
            rows[0],
            {MODULE.norm(field): field for field in fields},
            "VN30F1M",
        )
        self.assertEqual(normalized["datetime"], "2018-08-13 09:01:00")
        self.assertEqual(normalized["symbol"], "VN30F1M")
        self.assertTrue(MODULE.validate_bar(normalized)[0])

    def test_parse_json_column_arrays(self) -> None:
        payload = json.dumps(
            {
                "Date": ["2018-08-13", "2018-08-13"],
                "time": ["09:01:00", "09:02:00"],
                "Open": [943, 943.0],
            }
        ).encode()
        rows, fields = MODULE.parse_response(payload, "application/json")
        self.assertEqual(len(rows), 2)
        self.assertEqual(fields, ["Date", "time", "Open"])

    def test_validate_bar_rejects_invalid_ohlc(self) -> None:
        row = {
            "open": "100",
            "high": "99",
            "low": "98",
            "close": "100",
            "volume": "1",
        }
        valid, reason = MODULE.validate_bar(row)
        self.assertFalse(valid)
        self.assertEqual(reason, "invalid_ohlc_relationship")

    def test_partitions_bars_by_year_with_hash_manifest_fields(self) -> None:
        rows = [
            {
                "Date": "2018-08-13",
                "time": "09:01:00",
                "Open": "943",
                "High": "943.1",
                "Low": "942.9",
                "Close": "943.1",
                "volume": "220",
            },
            {
                "Date": "2019-01-02",
                "time": "09:01:00",
                "Open": "800",
                "High": "800.1",
                "Low": "799.9",
                "Close": "800.1",
                "volume": "100",
            },
        ]
        fields = list(rows[0].keys())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            records = MODULE.partition_rows(
                rows,
                fields,
                symbol="VN30F1M",
                frequency="1m",
                output_root=root,
                force=False,
            )
            self.assertEqual([x["year"] for x in records], [2018, 2019])
            self.assertEqual([x["rows"] for x in records], [1, 1])
            for item in records:
                path = Path(item["path"])
                self.assertTrue(path.exists())
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                self.assertEqual(item["sha256"], digest)
                with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
                    data = list(csv.DictReader(stream))
                self.assertEqual(len(data), 1)
                self.assertEqual(data[0]["symbol"], "VN30F1M")
                self.assertEqual(data[0]["source"], MODULE.SOURCE)

    def test_existing_partition_is_not_overwritten_without_force(self) -> None:
        rows = [
            {
                "Date": "2018-08-13",
                "time": "09:01:00",
                "Open": "943",
                "High": "943.1",
                "Low": "942.9",
                "Close": "943.1",
                "volume": "220",
            }
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            MODULE.partition_rows(
                rows,
                list(rows[0]),
                symbol="VN30F1M",
                frequency="1m",
                output_root=root,
                force=False,
            )
            path = root / "1m" / "2018" / "VN30F1M_1m_2018.csv.gz"
            original = hashlib.sha256(path.read_bytes()).hexdigest()
            with self.assertRaises(FileExistsError):
                MODULE.partition_rows(
                    rows,
                    list(rows[0]),
                    symbol="VN30F1M",
                    frequency="1m",
                    output_root=root,
                    force=False,
                )
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), original)


if __name__ == "__main__":
    unittest.main()
