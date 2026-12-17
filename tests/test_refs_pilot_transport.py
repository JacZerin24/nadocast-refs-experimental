import subprocess
import unittest
from urllib.parse import urlencode, urlsplit, parse_qs
from unittest.mock import Mock

from scripts.refs_pilot_transport import check_curl, fetch_listing, PAGE_BYTES_LIMIT

PARAMS = {"list-type": "2", "prefix": "refs.20261217/", "max-keys": "1000"}


class TransportTests(unittest.TestCase):
    def test_scoped_url_and_limits(self):
        token = "a+/?&="
        run = Mock(return_value=Mock(stdout=b"<xml/>\n200"))
        self.assertEqual(fetch_listing(urlencode({**PARAMS, "continuation-token": token}), run), b"<xml/>")
        args = run.call_args.args[0]
        url = urlsplit(args[-1])
        self.assertEqual((url.scheme, url.netloc, url.path), ("https", "noaa-rrfs-ops-pds.s3.amazonaws.com", "/"))
        self.assertEqual(parse_qs(url.query)["continuation-token"], [token])
        self.assertEqual(args[:2], ["curl", "-q"])
        self.assertEqual(args[args.index("--max-filesize")+1], str(PAGE_BYTES_LIMIT))
        self.assertEqual(args[args.index("--max-time")+1], "12")
        self.assertNotIn("--location", args)
        self.assertNotIn("--retry", args)
        self.assertEqual(run.call_args.kwargs["timeout"], 13)
        run.assert_called_once()

    def test_reject_scope_before_request(self):
        run = Mock()
        for bad in ({"prefix": "refs.20261218/"}, {"max-keys": "1001"}, {"x": "other"},
                    {"continuation-token": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fetch_listing(urlencode({**PARAMS, **bad}), run)
        run.assert_not_called()

    def test_reject_redirect_oversize_and_timeout(self):
        fixtures = [Mock(stdout=b"redirect\n302"), Mock(stdout=b"x"*(PAGE_BYTES_LIMIT + 1)+b"\n200"),
                    subprocess.TimeoutExpired("curl", 13)]
        for response in fixtures:
            run = Mock(side_effect=[response])
            with self.assertRaises(OSError):
                fetch_listing(urlencode(PARAMS), run)
            run.assert_called_once()

    def test_versions(self):
        check_curl(Mock(return_value=Mock(stdout=b"curl 8.4.0")))
        with self.assertRaises(RuntimeError):
            check_curl(Mock(return_value=Mock(stdout=b"curl 8.3.9")))
