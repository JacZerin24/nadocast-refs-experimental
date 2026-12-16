import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from scripts.audit_prospective_reserve import utc
from scripts.refs_pilot_guard import pick_window, replay, run_pilot
from test_refs_listing_adapter import KEY, xml

START = utc("2026-12-20T06:00:00Z")
END = utc("2026-12-20T18:00:00Z")


class PilotGuardTests(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(pick_window(START), (24, END))
        self.assertEqual(pick_window(utc("2026-12-22T06:00:00Z"))[0], 72)
        for t in (END, utc("2026-12-20T05:59:59Z"), utc("2026-12-22T18:00:00Z")):
            with self.assertRaises(ValueError):
                pick_window(t)

    def test_replay_and_duplicate_guard(self):
        with TemporaryDirectory() as tmp:
            fetch = Mock(return_value=xml(key=KEY))
            path, digest = run_pilot(tmp, fetch, lambda: START)
            self.assertEqual(replay(path, digest)["missing_from_listing"], 144)
            with self.assertRaises(FileExistsError):
                run_pilot(tmp, fetch, lambda: START)
            fetch.assert_called_once()
            path.write_bytes(path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                replay(path, digest)

    def test_failed_attempt_not_retried_or_tallied(self):
        with TemporaryDirectory() as tmp:
            fetch = Mock(side_effect=OSError)
            path, digest = run_pilot(tmp, fetch, lambda: START)
            self.assertIsNone(replay(path, digest))
            self.assertEqual(json.loads(path.read_bytes())["result"]["error"], "transport_error")
            with self.assertRaises(FileExistsError):
                run_pilot(tmp, fetch, lambda: START)
            fetch.assert_called_once()

    def test_no_call_outside_window(self):
        with TemporaryDirectory() as tmp:
            fetch = Mock()
            with self.assertRaises(ValueError):
                run_pilot(tmp, fetch, lambda: END)
            fetch.assert_not_called()
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_crossing_close_does_not_tally(self):
        with TemporaryDirectory() as tmp:
            fetch = Mock(return_value=xml())
            clock = iter([START, START, END])
            path, digest = run_pilot(tmp, fetch, lambda: next(clock))
            fetch.assert_called_once()
            self.assertIsNone(replay(path, digest))
