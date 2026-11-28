import unittest
from unittest.mock import patch
from scripts.scan_refs import scan
from scripts.audit_archive import audit

class ArchiveTests(unittest.TestCase):
    def test_missing_hours(self):
        def fake(prefix):
            if "ensprod" in prefix:
                yield {"key": prefix + "f01.conus.grib2", "bytes": 100}
                yield {"key": prefix + "f02.conus.grib2", "bytes": 0}
        with patch("scripts.scan_refs.list_keys", side_effect=fake):
            report = scan("20261128")
        self.assertEqual(len(report["cycles"]), 8)
        for cycle in report["cycles"]:
            self.assertEqual(cycle["missing_hours"], list(range(2,61)))

    def test_errors_not_empty_archive(self):
        with patch("scripts.audit_archive.prefixes", side_effect=OSError("unavailable")):
            self.assertTrue(all(x["status"] == "error" for x in audit().values()))

if __name__ == "__main__":
    unittest.main()
