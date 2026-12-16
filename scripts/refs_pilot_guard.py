"""Guard and record a single metadata pilot attempt; no live transport or CLI."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path

from scripts.audit_prospective_reserve import pair_keys, stamp, utc
from scripts.refs_listing_adapter import collect_day

SOURCE = "noaa-rrfs-ops-pds"
DAY = "2026-12-17"
FINAL = utc("2026-12-19T06:00:00Z")
LAGS = (24, 72)
WINDOW = timedelta(hours=12)


def now_utc():
    return datetime.now(timezone.utc)


def pick_window(at):
    if at.utcoffset() != timedelta(0):
        raise ValueError("UTC clock required")
    for lag in LAGS:
        begin = FINAL + timedelta(hours=lag)
        end = begin + WINDOW
        if begin <= at < end:
            return lag, end
    raise ValueError("outside registered pilot windows")


def encoded(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode() + b"\n"


def tally(result):
    if result.get("complete") is not True:
        return None
    sizes = {o["key"]: o["size"] for p in result["listing_pages"] for o in p["objects"]}
    counts = dict(listed_not_read=0, missing_from_listing=0, zero_size_metadata=0)
    for cycle in (0, 6, 12, 18):
        init = utc(f"{DAY}T{cycle:02d}:00:00Z")
        for lead in range(1, 37):
            keys = pair_keys(init, lead)
            state = ("missing_from_listing" if any(k not in sizes for k in keys)
                     else "zero_size_metadata" if any(sizes[k] == 0 for k in keys)
                     else "listed_not_read")
            counts[state] += 1
    return counts


def run_pilot(state_dir, fetch_page, clock=now_utc):
    """Use one stable durable directory for all invocations and both windows.

    The injected synchronous transport must independently enforce read/time caps.
    A crash leaves its claim consumed rather than risking a duplicate traversal.
    """
    started = clock()
    lag, end = pick_window(started)
    root = Path(state_dir)
    root.mkdir(parents=True, exist_ok=True)
    claim = root / f"{DAY}-{lag}h.claim"
    destination = root / f"{DAY}-{lag}h.json"
    with claim.open("xb") as f:
        f.write(encoded({"source": SOURCE, "started_utc": stamp(started), "lag": lag}))
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(root, os.O_RDONLY)
    try:
        os.fsync(fd)
        def in_window(query):
            if not started <= clock() < end:
                raise OSError("pilot window expired or clock moved backward")
            return fetch_page(query)

        result = collect_day(DAY, in_window)
        finished = clock()
        counts = tally(result) if started <= finished < end else None
        snapshot = {"schema_version": 1, "source": SOURCE, "day": DAY, "lag": lag,
                    "started_utc": stamp(started), "finished_utc": stamp(finished),
                    "result": result, "counts": counts, "nominal_pairs": 144,
                    "window_complete": started <= finished < end, "payloads_read": False}
        payload = encoded(snapshot)
        temp = destination.with_suffix(".tmp")
        with temp.open("xb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, destination)
        os.fsync(fd)
        return destination, sha256(payload).hexdigest()
    finally:
        os.close(fd)


def replay(path, expected_digest):
    payload = Path(path).read_bytes()
    if sha256(payload).hexdigest() != expected_digest:
        raise ValueError("snapshot digest mismatch")
    snapshot = json.loads(payload)
    if (snapshot["schema_version"] != 1 or snapshot["source"] != SOURCE
            or snapshot["day"] != DAY or snapshot["nominal_pairs"] != 144
            or snapshot["payloads_read"] is not False):
        raise ValueError("wrong snapshot scope")
    start, finish = utc(snapshot["started_utc"]), utc(snapshot["finished_utc"])
    lag, end = pick_window(start)
    within = start <= finish < end
    if lag != snapshot["lag"] or within != snapshot["window_complete"]:
        raise ValueError("inconsistent window")
    counts = tally(snapshot["result"]) if within else None
    if counts != snapshot["counts"]:
        raise ValueError("inconsistent saved counts")
    return counts
