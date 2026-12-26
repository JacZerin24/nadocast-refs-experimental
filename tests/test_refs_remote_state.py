import copy
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from scripts.refs_remote_state import attempt, replay, validate_listing

DAY = "2026-12-17"
START = datetime(2026,12,20,6,tzinfo=timezone.utc)
END = START + timedelta(hours=12)
PROTOCOL = "a"*64
ROOT = "refs-state/2026-12-17/24h/"
KEY = "refs.20261217/00/ensprod/refs.t00z.mean.f01.conus.grib2"


def listing():
    return {"complete":True,"error":None,"partial_pages":[],
            "listing_pages":[{"prefix":"refs.20261217/","token":None,
                              "next_token":None,"truncated":False,
                              "objects":[{"key":KEY,"size":100,"last_modified":None,"etag":None}]}]}


class MemoryStore:
    def __init__(self, data=None, lock=None):
        self.data = {} if data is None else data
        self.lock = threading.Lock() if lock is None else lock

    def create(self, path, value):
        with self.lock:
            if path in self.data:
                return False
            self.data[path] = value
            return True

    def read(self,path):
        with self.lock:
            return self.data[path]


class RemoteStateTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.calls = 0

    def collect(self, checked):
        checked()
        self.calls += 1
        return listing()

    def run_attempt(self, store=None, clock=lambda: START, collect=None, protocol=PROTOCOL):
        return attempt(self.store if store is None else store, protocol, DAY,24,START,END,
                       clock,self.collect if collect is None else collect)

    def test_success_fresh_client_replay_and_duplicate(self):
        d = self.run_attempt()
        fresh = MemoryStore(self.store.data, self.store.lock)
        self.assertEqual(replay(fresh,DAY,24,d),listing())
        with self.assertRaises(RuntimeError):
            self.run_attempt(store=fresh,protocol="b"*64)
        self.assertEqual(self.calls,1)

    def test_concurrent_claims(self):
        barrier = threading.Barrier(2)
        def run():
            barrier.wait(timeout=5)
            try:
                self.run_attempt()
                return True
            except RuntimeError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _:run(),range(2)))
        self.assertEqual(sorted(results),[False,True])
        self.assertEqual(self.calls,1)

    def test_lost_ack(self):
        class LostAck(MemoryStore):
            def create(self,path,value):
                super().create(path,value)
                raise TimeoutError("lost acknowledgement")
        self.store = LostAck()
        with self.assertRaises(TimeoutError):
            self.run_attempt()
        with self.assertRaises(RuntimeError):
            self.run_attempt(store=MemoryStore(self.store.data,self.store.lock))
        self.assertEqual(self.calls,0)

    def test_unconfirmed_claim(self):
        class BadRead(MemoryStore):
            def read(self,path):
                return b"wrong"
        with self.assertRaises(RuntimeError):
            self.run_attempt(store=BadRead())
        self.assertEqual(self.calls,0)

    def test_late_and_clock_rollback(self):
        for time in (END,START-timedelta(seconds=1)):
            with self.assertRaises(RuntimeError):
                self.run_attempt(clock=lambda:time)
        self.assertFalse(self.store.data)
        clocks=iter([START+timedelta(seconds=1),START])
        with self.assertRaises(RuntimeError):
            self.run_attempt(clock=lambda:next(clocks))
        self.assertEqual(self.calls,0)

    def test_midstream_rollback(self):
        times=iter([START,START,START,START+timedelta(seconds=5),START+timedelta(seconds=4)])
        def collect(checked):
            checked()
            checked()
            return listing()
        with self.assertRaises(RuntimeError):
            self.run_attempt(clock=lambda:next(times),collect=collect)
        self.assertEqual(set(self.store.data),{ROOT+"claim.json"})

    def test_invalid_window(self):
        with self.assertRaises(ValueError):
            attempt(self.store,PROTOCOL,DAY,24,START+timedelta(days=1),END+timedelta(days=1),lambda:START,self.collect)
        self.assertFalse(self.store.data)

    def test_crash_consumes_claim(self):
        def crash(checked):
            checked()
            raise OSError("crash")
        with self.assertRaises(OSError):
            self.run_attempt(collect=crash)
        with self.assertRaises(RuntimeError):
            self.run_attempt()
        self.assertEqual(set(self.store.data),{ROOT+"claim.json"})

    def test_mutated_and_missing_snapshot(self):
        d=self.run_attempt()
        self.store.data[ROOT+"snapshot.json"]=b"{}"
        with self.assertRaises(ValueError):
            replay(self.store,DAY,24,d)
        del self.store.data[ROOT+"snapshot.json"]
        with self.assertRaises(KeyError):
            replay(self.store,DAY,24,d)

    def test_malformed_listings(self):
        for mutate in (
            lambda x:x["listing_pages"][0]["objects"][0].update(size=True),
            lambda x:x["listing_pages"][0]["objects"][0].update(key="wrong"),
            lambda x:x["listing_pages"][0].update(truncated=True,next_token="next"),
            lambda x:x["listing_pages"][0].update(token="unexpected"),
            lambda x:x["listing_pages"][0]["objects"].append(copy.deepcopy(x["listing_pages"][0]["objects"][0])),
            lambda x:x.update(complete=1),
            lambda x:x.update(error="failed"),
        ):
            value=listing()
            mutate(value)
            with self.assertRaises(ValueError):
                validate_listing(value,DAY)

    def test_incomplete_stays_incomplete(self):
        value={"complete":False,"error":"transport_error","listing_pages":[],"partial_pages":[]}
        self.assertIs(validate_listing(value,DAY),False)
        d=self.run_attempt(collect=lambda _:value)
        self.assertEqual(replay(self.store,DAY,24,d),value)

    def test_expired_after_claim(self):
        times=iter([START,START,END])
        with self.assertRaises(RuntimeError):
            self.run_attempt(clock=lambda:next(times))
        self.assertEqual(self.calls,0)
        self.assertIn(ROOT+"claim.json",self.store.data)

if __name__=="__main__":
    unittest.main()
