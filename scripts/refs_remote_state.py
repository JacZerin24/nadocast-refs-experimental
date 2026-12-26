"""Offline-testable remote state boundary. No live transport or scheduling."""
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from uuid import uuid4


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def read_canonical(payload):
    """Reject ambiguous or noncanonical JSON before trusting its fields."""
    value = json.loads(payload)
    if canonical(value) != payload:
        raise ValueError("noncanonical evidence JSON")
    return value


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def attempt(store, protocol, day, lag, start, end, clock, collect):
    """store.create(path, bytes) must be create-only and return literal True
    only on confirmed success; store.read(path) returns exact bytes.
    collect receives a checked clock callback, and must use it before each
    bounded request. No retry or recovery of ownership is allowed.
    """
    validate_scope(protocol, day, lag, start, end)
    first = clock()
    if first.utcoffset() != timedelta(0):
        raise ValueError("UTC clock required")
    last = first

    def checked_clock():
        nonlocal last
        now = clock()
        if now.utcoffset() != timedelta(0) or not start <= last <= now < end:
            raise RuntimeError("outside registered window or clock rollback")
        last = now
        return now

    checked_clock()
    # Slot identity must not include the contender nonce or protocol revision:
    # a changed protocol cannot accidentally authorize a second attempt.
    root = f"refs-state/{day}/{lag}h"
    claim_path = root + "/claim.json"
    claim = canonical({"protocol": protocol, "source": "noaa-rrfs-ops-pds", "day": day,
                       "lag": lag, "owner": uuid4().hex, "started": first.isoformat(),
                       "window_start": start.isoformat(), "window_end": end.isoformat()})
    # Exceptions (including lost acknowledgements) propagate before collection.
    if store.create(claim_path, claim) is not True or store.read(claim_path) != claim:
        raise RuntimeError("claim not confirmed")
    checked_clock()
    result = collect(checked_clock)
    finished = checked_clock()
    validate_listing(result, day)
    snapshot = canonical({"claim_sha256": digest(claim), "finished": finished.isoformat(), "result": result})
    snapshot_path = root + "/snapshot.json"
    if store.create(snapshot_path, snapshot) is not True or store.read(snapshot_path) != snapshot:
        raise RuntimeError("snapshot not confirmed")
    manifest = canonical({"claim_sha256": digest(claim), "snapshot_sha256": digest(snapshot)})
    if store.create(root + "/digest.json", manifest) is not True or store.read(root + "/digest.json") != manifest:
        raise RuntimeError("digest not confirmed")
    return digest(manifest)


def validate_scope(protocol, day, lag, start, end):
    if not isinstance(protocol, str) or not re.fullmatch(r"[0-9a-f]{64}", protocol):
        raise ValueError("invalid protocol digest")
    if date.fromisoformat(day).isoformat() != day or type(lag) is not int or lag not in (24, 72):
        raise ValueError("invalid scope")
    if any(t.utcoffset() != timedelta(0) for t in (start, end)) or end-start != timedelta(hours=12):
        raise ValueError("invalid UTC window")
    expected = date.fromisoformat(day) + timedelta(days=2 + lag//24)
    if start.date() != expected or (start.hour, start.minute, start.second, start.microsecond) != (6, 0, 0, 0):
        raise ValueError("window not consistent with day and lag")


def validate_listing(result, day):
    """Validate normalized adapter output; incomplete data cannot become counts."""
    if type(result) is not dict or set(result) != {"complete", "error", "listing_pages", "partial_pages"}:
        raise ValueError("invalid result schema")
    complete = result["complete"]
    if type(complete) is not bool:
        raise ValueError("invalid completion flag")
    full, partial = result["listing_pages"], result["partial_pages"]
    if type(full) is not list or type(partial) is not list:
        raise ValueError("invalid pages")
    if complete:
        if result["error"] is not None or partial or not full:
            raise ValueError("inconsistent complete listing")
        pages = full
    else:
        if full or not isinstance(result["error"], str) or not result["error"]:
            raise ValueError("inconsistent incomplete listing")
        pages = partial
    if len(pages) > 100:
        raise ValueError("page cap")
    prefix = "refs." + date.fromisoformat(day).strftime("%Y%m%d") + "/"
    pattern = re.compile(re.escape(prefix) + r"(00|06|12|18)/ensprod/refs\.t\1z\.(mean|prob)\.f(0[1-9]|[12][0-9]|3[0-6])\.conus\.grib2")
    token, seen, keys = None, set(), set()
    previous = None
    for i, page in enumerate(pages):
        if type(page) is not dict or set(page) != {"prefix","token","next_token","truncated","objects"}:
            raise ValueError("invalid page schema")
        if page["prefix"] != prefix or page["token"] != token or type(page["truncated"]) is not bool:
            raise ValueError("invalid scope or token chain")
        nxt = page["next_token"]
        if page["truncated"]:
            if not isinstance(nxt, str) or not nxt or nxt in seen or len(nxt) > 8192:
                raise ValueError("invalid continuation")
            seen.add(nxt)
        elif nxt is not None or i != len(pages)-1:
            raise ValueError("invalid terminal page")
        objects = page["objects"]
        if type(objects) is not list or len(objects) > 1000:
            raise ValueError("invalid objects")
        page_keys = []
        for obj in objects:
            if type(obj) is not dict or set(obj) != {"key","size","last_modified","etag"}:
                raise ValueError("invalid object schema")
            key, size = obj["key"], obj["size"]
            if not isinstance(key, str) or not pattern.fullmatch(key) or key in keys:
                raise ValueError("invalid or duplicate key")
            if type(size) is not int or not 0 <= size < 10**20:
                raise ValueError("invalid size")
            for field in ("last_modified","etag"):
                value = obj[field]
                if value is not None and (not isinstance(value,str) or len(value)>1024):
                    raise ValueError("invalid metadata")
            keys.add(key)
            page_keys.append(key)
        if page_keys:
            if previous is not None and min(page_keys) <= previous:
                raise ValueError("unordered pages")
            previous = max(page_keys)
        token = nxt
    if complete and pages[-1]["truncated"]:
        raise ValueError("missing terminal page")
    if not complete and pages and not pages[-1]["truncated"]:
        raise ValueError("incomplete listing has terminal page")
    return complete


def replay(store, day, lag, expected_manifest_digest):
    """Read from a fresh client using an independently pinned digest."""
    if date.fromisoformat(day).isoformat() != day or type(lag) is not int or lag not in (24,72):
        raise ValueError("invalid scope")
    root = f"refs-state/{day}/{lag}h"
    manifest_bytes = store.read(root + "/digest.json")
    if digest(manifest_bytes) != expected_manifest_digest:
        raise ValueError("manifest digest mismatch")
    manifest = read_canonical(manifest_bytes)
    claim = store.read(root + "/claim.json")
    snapshot = store.read(root + "/snapshot.json")
    if manifest != {"claim_sha256": digest(claim), "snapshot_sha256": digest(snapshot)}:
        raise ValueError("evidence digest mismatch")
    scope, data = read_canonical(claim), read_canonical(snapshot)
    if type(scope) is not dict or set(scope) != {"protocol","source","day","lag","owner","started","window_start","window_end"}:
        raise ValueError("invalid claim schema")
    if scope["day"] != day or type(scope["lag"]) is not int or scope["lag"] != lag or scope["source"] != "noaa-rrfs-ops-pds":
        raise ValueError("claim scope mismatch")
    if not isinstance(scope["owner"],str) or not re.fullmatch(r"[0-9a-f]{32}",scope["owner"]):
        raise ValueError("invalid claim owner")
    start,end,first = (datetime.fromisoformat(scope[key]) for key in ("window_start","window_end","started"))
    validate_scope(scope["protocol"],day,lag,start,end)
    if type(data) is not dict or set(data) != {"claim_sha256","finished","result"} or data["claim_sha256"] != digest(claim):
        raise ValueError("snapshot claim mismatch")
    finished=datetime.fromisoformat(data["finished"])
    if first.utcoffset() != timedelta(0) or finished.utcoffset() != timedelta(0) or not start <= first <= finished < end:
        raise ValueError("invalid capture timestamps")
    validate_listing(data["result"],day)
    return data["result"]
