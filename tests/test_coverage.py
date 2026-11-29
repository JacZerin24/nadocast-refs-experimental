import unittest
from unittest.mock import patch
from scripts import audit_archive
import sys
sys.modules.setdefault("audit_archive",audit_archive)
from scripts.coverage_dates import scan

class CoverageTest(unittest.TestCase):
    def test_lazy_error(self):
        def broken(*args):
            yield "refs.20240501/"
            raise OSError("listing failed")
        with patch("scripts.coverage_dates.prefixes",broken):
            r=scan("test","")
        self.assertEqual(len(r["errors"]),1)
        self.assertEqual(r["dates"],{})
