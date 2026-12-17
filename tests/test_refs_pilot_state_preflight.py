import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest


class PilotStatePreflightTests(unittest.TestCase):
    def test_round_trip_from_fresh_process(self):
        with TemporaryDirectory() as tmp:
            cmd = [sys.executable, "-m", "scripts.refs_pilot_state_preflight", str(Path(tmp)/"fixture")]
            lines = subprocess.check_output(cmd, text=True, timeout=20).splitlines()
            wrote, read = map(json.loads, lines)
            self.assertTrue(wrote["written"])
            self.assertTrue(read["duplicate_rejected"])
            self.assertEqual(wrote["sha256"], read["sha256"])
            self.assertEqual(read["counts"], {"missing_from_listing": 144,
                                              "listed_not_read": 0, "zero_size_metadata": 0})
