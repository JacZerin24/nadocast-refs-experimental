"""Build the nominal prospective reserve and audit offline listing metadata only."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

HOUR = timedelta(hours=1)
BINS = ((1, 12), (13, 24), (25, 36))
ROLES = ("calibration_reserve", "embargo_excluded", "blind_verification_reserve")


def utc(s):
    value = datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    if value.strftime("%Y-%m-%dT%H:%M:%SZ") != s:
        raise ValueError("Expected canonical UTC timestamp")
    return value


def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def make_frame(reg):
    forecast = reg["forecast"]
    if (reg["schema_version"] != 1 or forecast["domain"] != "conus"
            or forecast["components"] != ["mean", "probability"]
            or forecast["initialization_utc_hours"] != [0, 6, 12, 18]
            or forecast["lead_bins_hours_inclusive"] != [list(b) for b in BINS]
            or forecast["target_hour"] != "[valid_end-1h,valid_end)"
            or forecast["require_initialization_and_valid_end_in_same_period"] is not True
            or any(reg[k] is not False for k in ("conditioning_on_objects_listed",
                                                "conditioning_on_reports_or_scores",
                                                "authorized_for_scoring"))):
        raise ValueError("Unsupported reserve registration")
    windows = reg["windows"]
    if tuple(w["role"] for w in windows) != ROLES:
        raise ValueError("Unexpected reserve roles or order")
    prior_stop = None
    for w in windows:
        start = utc(w["start_inclusive_utc"])
        stop = utc(w["stop_exclusive_utc"])
        if (start >= stop or (stop-start).days > 366
                or any(t.hour or t.minute or t.second for t in (start, stop))
                or (prior_stop is not None and start != prior_stop)):
            raise ValueError("Unsupported reserve windows")
        prior_stop = stop
        if w["role"] == "embargo_excluded":
            continue
        init = start
        while init < stop:
            for lo, hi in BINS:
                for lead in range(lo, hi + 1):
                    end = init + lead * HOUR
                    if end < stop:
                        yield (w["role"], init, lead, end, f"F{lo:02d}-F{hi:02d}")
            init += 6 * HOUR


def pair_keys(init, lead):
    base = f"refs.{init:%Y%m%d}/{init:%H}/ensprod/refs.t{init:%H}z."
    return tuple(f"{base}{kind}.f{lead:02d}.conus.grib2" for kind in ("mean", "prob"))


def complete_listing(day, pages):
    """Validate one full traversal of a daily prefix; fail closed on partial data."""
    prefix = f"refs.{date.fromisoformat(day):%Y%m%d}/"
    if not pages or pages[0].get("token") is not None:
        raise ValueError("Missing first listing page")
    token = None
    seen = set()
    sizes = {}
    for i, page in enumerate(pages):
        if (page["prefix"] != prefix or page["token"] != token
                or token in seen or page.get("error")):
            raise ValueError("Listing error, repeated token or wrong prefix")
        seen.add(token)
        next_token = page["next_token"]
        truncated = page["truncated"]
        if (type(truncated) is not bool
                or (truncated and (not isinstance(next_token, str) or not next_token))
                or (not truncated and next_token is not None)
                or truncated != (i < len(pages) - 1)):
            raise ValueError("Incomplete or invalid listing pagination")
        for entry in page["objects"]:
            key, size = entry["key"], entry["size"]
            if not key.startswith(prefix) or key in sizes or type(size) is not int or size < 0:
                raise ValueError("Invalid or duplicate object metadata")
            sizes[key] = size
        token = next_token
    return sizes


def audit(reg, listings, as_of):
    days = {}
    rows = []
    counts = {}
    for role, init, lead, end, lead_bin in make_frame(reg):
        day = init.date().isoformat()
        keys = pair_keys(init, lead)
        if as_of < end:
            status = "target_not_ended"
        elif day not in listings:
            status = "not_checked"
        else:
            if day not in days:
                try:
                    entry = listings[day]
                    if utc(entry["observed_at_utc"]) > as_of:
                        raise ValueError("Listing after as-of time")
                    days[day] = (utc(entry["observed_at_utc"]),
                                 complete_listing(day, entry["pages"]))
                except (KeyError, ValueError, TypeError, AttributeError):
                    days[day] = None
            result = days[day]
            if result is None:
                status = "listing_error"
            elif result[0] < end:
                status = "listing_before_target_end"
            else:
                sizes = result[1]
                if any(key not in sizes for key in keys):
                    status = "missing_from_listing"
                elif any(sizes[key] == 0 for key in keys):
                    status = "zero_size_metadata"
                else:
                    status = "listed_not_read"
        counts.setdefault(role, {}).setdefault(lead_bin, Counter())[status] += 1
        rows.append([role, stamp(init), lead, stamp(end), status])
    return {"schema_version": 1, "as_of_utc": stamp(as_of), "nominal_pairs": len(rows),
            "counts": counts, "columns": ["role", "init_utc", "lead_h", "valid_end_utc", "status"],
            "rows": rows, "payloads_read": False, "version_checked": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("registration", type=Path)
    p.add_argument("--as-of", required=True, type=utc)
    p.add_argument("--listings", type=Path, help="Optional normalized offline listing JSON")
    a = p.parse_args()
    reg = a.registration.read_bytes()
    snapshot = a.listings.read_bytes() if a.listings else b"{}"
    listings = json.loads(snapshot)
    if not isinstance(listings, dict):
        p.error("Listings must be keyed by UTC initialization date")
    result = audit(json.loads(reg), listings, a.as_of)
    result["registration_sha256"] = hashlib.sha256(reg).hexdigest()
    result["listing_sha256"] = hashlib.sha256(snapshot).hexdigest() if a.listings else None
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
