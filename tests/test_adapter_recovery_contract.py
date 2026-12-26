"""Synthetic integration fixtures; no source calls or counts."""
import unittest
from urllib.parse import parse_qs

from scripts.refs_listing_adapter import collect_day
from scripts.refs_remote_state import attempt, replay, validate_listing
from test_refs_listing_adapter import xml, KEY
from test_refs_remote_state import MemoryStore, DAY, START, END, PROTOCOL, ROOT


class AdapterRecoveryTests(unittest.TestCase):
    def run_case(self, blobs, error, valid_pages):
        store = MemoryStore()
        replies = iter(blobs)
        queries = []
        def collect(checked_clock):
            def fetch(query):
                checked_clock()
                queries.append(parse_qs(query))
                return next(replies)
            return collect_day(DAY, fetch)
        pin = attempt(store, PROTOCOL, DAY, 24, START, END,
                      lambda: START, collect)
        # Read from a new client, not the producer's returned object.
        recovered = replay(MemoryStore(dict(store.data)), DAY, 24, pin)
        self.assertEqual(recovered["error"], error)
        self.assertIs(recovered["complete"], False)
        self.assertEqual(recovered["listing_pages"], [])
        self.assertEqual(len(recovered["partial_pages"]), valid_pages)
        self.assertIs(validate_listing(recovered, DAY), False)
        self.assertEqual(len(queries), len(blobs))
        self.assertIn(ROOT + "digest.json", store.data)
        with self.assertRaises(RuntimeError):
            attempt(store, PROTOCOL, DAY, 24, START, END,
                    lambda: START, collect)
        self.assertEqual(len(queries), len(blobs))

    def test_repeated_token_self_loop_is_diagnostic_only(self):
        self.run_case([xml(nxt="x", key=KEY), xml(token="x", nxt="x")],
                      "repeated_token", 1)

    def test_nonadjacent_token_cycle_is_diagnostic_only(self):
        self.run_case([xml(nxt="x"), xml(token="x", nxt="y"),
                       xml(token="y", nxt="x")], "repeated_token", 2)

    def test_oversized_token_is_rejected_before_next_request(self):
        self.run_case([xml(nxt="z" * 8193)], "invalid_next_token", 0)

    def test_oversized_target_metadata_is_rejected_before_snapshot(self):
        malformed = xml(token="x", key=KEY).replace(
            b"</Contents>", b"<ETag>" + b"a" * 1025 + b"</ETag></Contents>")
        self.run_case([xml(nxt="x"), malformed], "invalid_object_metadata", 1)

    def test_exact_token_and_metadata_limits_are_accepted(self):
        token = "z" * 8192
        terminal = xml(token=token, key=KEY).replace(
            b"</Contents>", b"<ETag>" + b"a" * 1024 + b"</ETag></Contents>")
        replies = iter([xml(nxt=token), terminal])
        result = collect_day(DAY, lambda _: next(replies))
        self.assertIs(validate_listing(result, DAY), True)
        self.assertEqual(len(result["listing_pages"]), 2)
