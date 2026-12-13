"""Bounded KMSY Page 1 audit: count archive timestamps, not physical coverage."""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC = timezone.utc
MINUTE = timedelta(minutes=1)
LST = timezone(timedelta(hours=-6))
DAT_SHA = "03873ccefc4b4e5799c3c14e146324c68bef0d7cdf53dad8947ce630dd107036"
FRAME_SHA = "101c900c3d3b7938c002789bde7733ac52a7c905eacc2e7aef79468dc1848e96"
SOURCE = "https://www.ncei.noaa.gov/data/automated-surface-observing-system-one-minute-pg1"
FORMAT_SHA = "ccd48036c89729f01b77253ae82f46e63aab5012036c04b6a62ee3bd5e8afdab"


def pinned(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"Pinned digest mismatch: {path.name}")
    return data


def parse(line):
    # These observed fixed columns are specific to the pinned KMSY revision.
    if len(line) != 112 or line[:13] != "12916KMSY MSY":
        raise ValueError("Unexpected length or station identity")
    if not re.fullmatch(r"202608[0-9]{10}", line[13:29]):
        raise ValueError("Unexpected KMSY August date/clock format")
    local = datetime.strptime(line[13:25], "%Y%m%d%H%M").replace(tzinfo=LST)
    utc = local.astimezone(UTC)
    if utc.strftime("%H%M") != line[25:29]:
        raise ValueError("Conflicting UTC clock")
    peak = line[84:89].strip()
    if peak in {"", "M", "[M]"}:
        flag = "missing_peak"
    elif re.fullmatch(r"[0-9]{1,3}", peak):
        flag = "numeric_peak"
    else:
        flag = "unusable_peak"
    return utc, flag


def audit_hour(rows, end, minute_end):
    counts = Counter()
    for i in range(60):
        key = end - (59 - i if minute_end else 60 - i) * MINUTE
        values = rows.get(key, ())
        if len(values) > 1 and len(set(values)) > 1:
            counts["conflicting_duplicate"] += 1
            continue
        if len(values) > 1:
            counts["identical_duplicate"] += 1
        counts[parse(values[0])[1] if values else "missing_minute"] += 1
    return dict(counts)


def audit(observations, frame):
    ends = [datetime.fromisoformat(s) for s in
            json.loads(pinned(frame, FRAME_SHA))["target_hour_ends_utc"]]
    if len(set(ends)) != 53 or any(
        x.utcoffset() != timedelta(0) or x.minute or x.second or x.microsecond for x in ends
    ):
        raise ValueError("Unexpected fixed hour frame")
    rows = defaultdict(list)
    for row in pinned(observations, DAT_SHA).decode("ascii").splitlines():
        rows[parse(row)[0]].append(row)
    output = []
    for end in ends:
        output.append({"valid_end_utc": end.isoformat(), "measurement_coverage": "unknown",
                       "if_timestamp_is_start": audit_hour(rows, end, False),
                       "if_timestamp_is_end": audit_hour(rows, end, True)})
    summary = {}
    for key in ("if_timestamp_is_start", "if_timestamp_is_end"):
        counts = Counter()
        for rec in output:
            counts.update(rec[key])
        summary[key] = {"counts": counts, "hours_with_60_numeric_timestamps":
                        sum(rec[key].get("numeric_peak") == 60 for rec in output)}
    return {
        "schema_version": 1, "station": "KMSY", "wban": "12916",
        "archive_url": SOURCE + "/access/2026/08/asos-1min-pg1-KMSY-202608.dat",
        "format_url": SOURCE + "/doc/asos-1min-pg1_documentation.pdf",
        "archive_sha256": DAT_SHA, "format_sha256": FORMAT_SHA, "frame_sha256": FRAME_SHA,
        "archive_rows": sum(map(len, rows.values())),
        "archive_distinct_utc_timestamps": len(rows),
        "preregistered_station_hours": len(output), "expected_minutes_per_hour": 60,
        "coverage_conclusion": "unknown: sampling-window timestamp semantics and sensor uptime unverified",
        "no_labels": True, "summary": summary, "hours": output,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("observations", type=Path)
    p.add_argument("frame", type=Path)
    args = p.parse_args()
    print(json.dumps(audit(args.observations, args.frame), indent=2, sort_keys=True))
