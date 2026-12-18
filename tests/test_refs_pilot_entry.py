from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from scripts.refs_pilot_entry import STATE_NAME, execute
from scripts.refs_pilot_state_preflight import CLOCK, offline_fixture


class PilotEntryTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name).resolve() / STATE_NAME
        self.state.mkdir(mode=0o700)
        self.fetch = Mock(side_effect=offline_fixture)
        self.prepare = Mock(return_value=self.fetch)

    def test_fixture_replay_and_duplicate_never_fetch(self):
        first = execute(self.state, clock=lambda: CLOCK, prepare=self.prepare)
        self.assertEqual(first["counts"]["missing_from_listing"], 144)
        self.assertFalse(first["payloads_read"])
        with self.assertRaises(FileExistsError):
            execute(self.state, clock=lambda: CLOCK, prepare=self.prepare)
        self.fetch.assert_called_once()

    def test_closed_window_or_unsafe_directory_never_prepares(self):
        with self.assertRaises(ValueError):
            execute(self.state, clock=lambda: CLOCK-timedelta(days=1), prepare=self.prepare)
        self.state.chmod(0o755)
        with self.assertRaises(ValueError):
            execute(self.state, clock=lambda: CLOCK, prepare=self.prepare)
        self.prepare.assert_not_called()

    def test_no_request_starts_when_too_close_to_window_end(self):
        latest = CLOCK+timedelta(hours=5, seconds=-13)
        clock = Mock(side_effect=[CLOCK, CLOCK, CLOCK, latest, latest, latest])
        result = execute(self.state, clock=clock, prepare=self.prepare)
        self.assertIsNone(result["counts"])
        self.fetch.assert_not_called()


    def test_clock_jump_cannot_claim_another_registered_window(self):
        clock = Mock(side_effect=[CLOCK, CLOCK, CLOCK+timedelta(days=2)])
        with self.assertRaises(ValueError):
            execute(self.state, clock=clock, prepare=self.prepare)
        self.assertEqual(list(self.state.iterdir()), [])
        self.fetch.assert_not_called()
