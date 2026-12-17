"""Explicit entry point for the registered metadata-only pilot, never a scheduled job."""
import argparse
from datetime import timedelta
import json
import os
from pathlib import Path

from scripts.refs_pilot_guard import now_utc, pick_window, replay, run_pilot
from scripts.refs_pilot_transport import TIMEOUT_SECONDS, prepare_transport

STATE_NAME = "refs-pilot-live-20261217"
PAGE_BUDGET = timedelta(seconds=TIMEOUT_SECONDS + 2)


def execute(state, *, clock=now_utc, prepare=prepare_transport):
    started = clock()
    lag, end = pick_window(started)
    if started + PAGE_BUDGET >= end:
        raise ValueError("insufficient time before registered window closes")
    state = Path(state)
    if (not state.is_absolute() or state.name != STATE_NAME or state.resolve() != state
            or not state.is_dir() or state.stat().st_mode & 0o077
            or state.stat().st_uid != os.geteuid()):
        raise ValueError("use the existing, owner-only canonical pilot state directory")
    fetch = prepare()
    ready = clock()
    if not started <= ready or pick_window(ready) != (lag, end) or ready + PAGE_BUDGET >= end:
        raise ValueError("window changed or too little time remains after preflight")

    def bounded(query):
        now = clock()
        if not ready <= now or now + PAGE_BUDGET >= end:
            raise OSError("too little time for another bounded listing request")
        return fetch(query)

    first = True

    def guard_clock():
        nonlocal first
        at = clock()
        if first:
            first = False
            if not ready <= at or pick_window(at) != (lag, end) or at + PAGE_BUDGET >= end:
                raise ValueError("window changed before claiming the attempt")
        return at

    path, digest = run_pilot(state, bounded, guard_clock)
    return {"snapshot": path.name, "sha256": digest, "counts": replay(path, digest),
            "payloads_read": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, required=True)
    args = parser.parse_args()
    result = execute(args.state_dir)
    print(json.dumps(result, sort_keys=True))
    if result["counts"] is None:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
