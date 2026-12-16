"""Read only the registered public S3 listing, with bounded curl transport."""
import re
import subprocess
from urllib.parse import parse_qs, urlencode

from scripts.refs_listing_adapter import PAGE_BYTES_LIMIT, PAGE_SIZE

ENDPOINT = "https://noaa-rrfs-ops-pds.s3.amazonaws.com/"
PREFIX = "refs.20261217/"
TIMEOUT_SECONDS = 12


def check_curl(run=subprocess.run):
    # curl 8.4.0+ enforces --max-filesize on transfers of unknown length.
    result = run(["curl", "-q", "--version"], capture_output=True, timeout=3, check=True)
    match = re.match(rb"curl (\d+)\.(\d+)\.(\d+)", result.stdout)
    if not match or tuple(map(int, match.groups())) < (8, 4, 0):
        raise RuntimeError("curl 8.4.0 or newer is required")


def fetch_listing(query, run=subprocess.run):
    params = parse_qs(query, strict_parsing=True, keep_blank_values=True, max_num_fields=4)
    mandatory = {"list-type": ["2"], "prefix": [PREFIX], "max-keys": [str(PAGE_SIZE)]}
    token = params.pop("continuation-token", None)
    if params != mandatory or (token is not None and
                                 (len(token) != 1 or not token[0] or len(token[0]) > 8192)):
        raise ValueError("request outside registered listing scope")
    if token:
        params["continuation-token"] = token
    url = ENDPOINT + "?" + urlencode(params, doseq=True)
    args = ["curl", "-q", "--silent", "--show-error", "--fail",
            "--proto", "=https", "--connect-timeout", "4",
            "--max-time", str(TIMEOUT_SECONDS), "--max-filesize", str(PAGE_BYTES_LIMIT),
            "--write-out", "\\n%{http_code}", url]
    try:
        response = run(args, capture_output=True, timeout=TIMEOUT_SECONDS + 1, check=True)
    except (subprocess.SubprocessError, OSError) as exc:
        raise OSError("listing request failed or timed out") from exc
    body, sep, code = response.stdout.rpartition(b"\n")
    if not sep or code != b"200" or len(body) > PAGE_BYTES_LIMIT:
        raise OSError("unexpected listing status or body size")
    return body


def prepare_transport():
    """Preflight local curl before returning the fixed transport callable."""
    check_curl()
    return fetch_listing
