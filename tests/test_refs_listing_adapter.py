import unittest
from urllib.parse import parse_qs
from xml.sax.saxutils import escape

from scripts.refs_listing_adapter import collect_day

DAY = "2026-12-17"
PREFIX = "refs.20261217/"
KEY = PREFIX + "00/ensprod/refs.t00z.mean.f01.conus.grib2"


def xml(token=None, nxt=None, key=None, prefix=PREFIX, truncated=None):
    tag = lambda name, v: f"<{name}>{escape(str(v))}</{name}>"
    xml_text = tag("Name", "noaa-rrfs-ops-pds") + tag("Prefix", prefix)
    if token is not None:
        xml_text += tag("ContinuationToken", token)
    if nxt is not None:
        xml_text += tag("NextContinuationToken", nxt)
    xml_text += tag("IsTruncated", truncated or str(nxt is not None).lower())
    xml_text += tag("KeyCount", int(key is not None))
    if key is not None:
        xml_text += "<Contents>" + tag("Key", key) + tag("Size", 23) + "</Contents>"
    return f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">{xml_text}</ListBucketResult>'.encode()


class ListingTests(unittest.TestCase):
    def test_success_and_opaque_token(self):
        token = "a+/%=&"
        replies = iter([xml(nxt=token, key=KEY), xml(token=token)])
        queries = []
        def fetch(query):
            queries.append(parse_qs(query))
            return next(replies)
        r = collect_day(DAY, fetch)
        self.assertTrue(r["complete"])
        self.assertEqual(queries[1]["continuation-token"], [token])
        self.assertEqual(queries[0]["prefix"], [PREFIX])
        self.assertEqual(r["listing_pages"][0]["objects"][0]["key"], KEY)

    def test_failed_second_page(self):
        for bad, expected in [(b"<ListBucketResult", "invalid_xml"), (None, "transport_error")]:
            with self.subTest(expected=expected):
                def fetch(query):
                    if "continuation-token" not in query:
                        return xml(nxt="x", key=KEY)
                    if bad is None:
                        raise OSError("simulated")
                    return bad
                r = collect_day(DAY, fetch)
                self.assertFalse(r["complete"])
                self.assertEqual(r["error"], expected)
                self.assertEqual(len(r["partial_pages"]), 1)
                self.assertEqual(r["listing_pages"], [])

    def test_invalid_scope_or_chain(self):
        for blobs, expected in [
            ([xml(prefix="refs.20261216/")], "wrong_listing_scope"),
            ([xml(truncated="true")], "invalid_next_token"),
            ([xml(nxt="x"), xml(token="x", nxt="x")], "repeated_token"),
            ([xml(nxt="x"), xml(token="y")], "token_echo_mismatch"),
            ([xml(nxt="x", key=KEY), xml(token="x", key=KEY)], "overlapping_or_unordered_pages"),
        ]:
            with self.subTest(expected=expected):
                items = iter(blobs)
                r = collect_day(DAY, lambda _: next(items))
                self.assertEqual(r["error"], expected)
                self.assertEqual(r["listing_pages"], [])

    def test_exact_page_cap(self):
        for complete in (False, True):
            replies = iter([xml(token=str(i) if i else None,
                                nxt=str(i + 1) if i < 99 or not complete else None)
                            for i in range(100)])
            calls = []
            def fetch(q):
                calls.append(q)
                return next(replies)
            r = collect_day(DAY, fetch)
            self.assertEqual(len(calls), 100)
            self.assertEqual(r["complete"], complete)
            self.assertEqual(r["error"], None if complete else "page_cap")
            self.assertEqual(len(r["listing_pages"]), 100 if complete else 0)
