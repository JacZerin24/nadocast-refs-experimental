import json
import unittest
from scripts.refs_remote_state import attempt, canonical, digest, replay
from test_refs_remote_state import MemoryStore, DAY, START, END, PROTOCOL, ROOT, listing


class CanonicalReplayTests(unittest.TestCase):
    def fixture(self, result=None):
        store=MemoryStore()
        pin=attempt(store, PROTOCOL, DAY, 24, START, END, lambda: START,
                    lambda _: listing() if result is None else result)
        return store,pin

    def repin(self, store):
        data=store.data
        manifest=canonical({"claim_sha256":digest(data[ROOT+"claim.json"]),
                            "snapshot_sha256":digest(data[ROOT+"snapshot.json"])})
        data[ROOT+"digest.json"]=manifest
        return digest(manifest)

    def repin_claim(self, store):
        data=store.data
        snapshot=json.loads(data[ROOT+"snapshot.json"])
        snapshot["claim_sha256"]=digest(data[ROOT+"claim.json"])
        data[ROOT+"snapshot.json"]=canonical(snapshot)
        return self.repin(store)

    def test_canonical_complete_and_incomplete(self):
        for result in (listing(),{"complete":False,"error":"transport_error",
                                   "listing_pages":[],"partial_pages":[]}):
            with self.subTest(complete=result["complete"]):
                s,pin=self.fixture(result)
                self.assertEqual(replay(s,DAY,24,pin),result)

    def test_noncanonical_manifest_with_matching_pin(self):
        for mutate in (lambda b:b" "+b,lambda b:b.replace(b'{"claim_sha256"',b'{"claim_sha256":"wrong","claim_sha256"',1)):
            with self.subTest(mutate=mutate):
                s,_=self.fixture()
                p=ROOT+"digest.json"
                s.data[p]=mutate(s.data[p])
                with self.assertRaisesRegex(ValueError,"noncanonical"):
                    replay(s,DAY,24,digest(s.data[p]))

    def test_noncanonical_claim_with_consistent_digests(self):
        for mutate in (lambda b:b+b"\n",lambda b:b.replace(b'{"day"',b'{"source":"wrong","day"',1)):
            with self.subTest(mutate=mutate):
                s,_=self.fixture()
                p=ROOT+"claim.json"
                s.data[p]=mutate(s.data[p])
                pin=self.repin_claim(s)
                with self.assertRaisesRegex(ValueError,"noncanonical"):
                    replay(s,DAY,24,pin)

    def test_noncanonical_snapshot_with_consistent_digests(self):
        for mutate in (
                lambda b:b" "+b,
                lambda b:b.replace(b'{"claim_sha256"',b'{"finished":"invalid","claim_sha256"',1),
                lambda b:b.replace(b'"complete":true',b'"complete":false,"complete":true',1),
                lambda b:b.replace(b'"size":100',b'"size":99,"size":100',1)):
            with self.subTest(mutate=mutate):
                s,_=self.fixture()
                p=ROOT+"snapshot.json"
                s.data[p]=mutate(s.data[p])
                pin=self.repin(s)
                with self.assertRaisesRegex(ValueError,"noncanonical"):
                    replay(s,DAY,24,pin)

    def test_original_pin_rejects_tampering(self):
        s,pin=self.fixture()
        s.data[ROOT+"snapshot.json"]=b" "+s.data[ROOT+"snapshot.json"]
        self.repin(s)
        with self.assertRaisesRegex(ValueError,"manifest digest mismatch"):
            replay(s,DAY,24,pin)
