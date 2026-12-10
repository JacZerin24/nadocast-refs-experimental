"""Offline August report support audit, not a label builder or a verified split."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC = timezone.utc
HOUR = timedelta(hours=1)
AUGUST_FIRST = datetime(2026, 8, 13, 1, tzinfo=UTC)
SEPTEMBER_FIRST = datetime(2026, 9, 1, tzinfo=UTC)
CONUS = dict(zip(
    (1,4,5,6,8,9,10,11,12,13,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,44,45,46,47,48,49,50,51,53,54,55,56),
    "AL AZ AR CA CO CT DE DC FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(),
))
HAZARDS = ("tornado", "ef2_plus", "hail_1in", "hail_2in", "wind_50kt", "wind_65kt")
DETAILS_SHA = "dc9f5ada3c40a567a3035a01617c400135fbc4fa64ed79ab9f00aeff1169a237"
PLAN_SHA = "574ed4bc888e70645ce3ae98cafc02016fd5a5d16ffccd7912545ab0da32cd73"


def checked(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Pinned SHA-256 did not match: {path.name}")
    return path


def classify(row):
    kind = row["EVENT_TYPE"]
    if kind == "Tornado":
        rating = row["TOR_F_SCALE"]
        return {"tornado": True, "ef2_plus": int(rating[-1]) >= 2 if re.fullmatch(r"EF[0-5]", rating) else None}
    prefix, thresholds = ("hail", ((1, "in"), (2, "in"))) if kind == "Hail" else ("wind", ((50, "kt"), (65, "kt")))
    value = float(row["MAGNITUDE"]) if row["MAGNITUDE"].strip() else math.nan
    eligible = math.isfinite(value) and value > 0 and (prefix == "hail" or row["MAGNITUDE_TYPE"] in {"EG", "MG"})
    return {f"{prefix}_{limit}{unit}": value >= limit if eligible else None for limit, unit in thresholds}


def match_hour(begin, end, valid_end):
    # Inclusive recorded event end; point reports exactly at valid_end go into next hour.
    return begin < valid_end and end >= valid_end - HOUR


def load_reports(path):
    reports = []
    with gzip.open(checked(path, DETAILS_SHA), "rt", encoding="latin-1", newline="") as f:
        for row in csv.DictReader(f):
            postal = CONUS.get(int(row["STATE_FIPS"])) if row["STATE_FIPS"].isdigit() else None
            if not postal or row["EVENT_TYPE"] not in {"Tornado", "Hail", "Thunderstorm Wind"}:
                continue
            if row["BEGIN_YEARMONTH"] not in {"202608", "202607"}:
                continue
            offset = re.fullmatch(r"[A-Z]{2,5}([+-]\d{1,2})", row["CZ_TIMEZONE"].strip())
            if not offset:
                raise ValueError(f"Unusable offset for {row['EVENT_ID']}")
            zone = timezone(timedelta(hours=int(offset[1])))
            begin, end = [datetime.strptime(row[f"{field}_DATE_TIME"], "%d-%b-%y %H:%M:%S").replace(tzinfo=zone).astimezone(UTC) for field in ("BEGIN", "END")]
            if begin >= SEPTEMBER_FIRST or end < AUGUST_FIRST - HOUR:
                continue
            if end < begin:
                raise ValueError(f"Reversed report interval: {row['EVENT_ID']}")
            reports.append((row, begin, end, postal, classify(row)))
    if len({r[0]["EVENT_ID"] for r in reports}) != len(reports):
        raise ValueError("Duplicate event IDs")
    return reports


def distance_km(source, target):
    try:
        a, b, c, d = [float(x) for x in (source["END_LAT"], source["END_LON"], target["BEGIN_LAT"], target["BEGIN_LON"])]
    except ValueError:
        return math.inf
    if not (-90 <= a <= 90 and -90 <= c <= 90 and -180 <= b <= 180 and -180 <= d <= 180):
        return math.inf
    a, b, c, d = map(math.radians, (a, b, c, d))
    hav = math.sin((c-a)/2)**2 + math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2
    return 12742 * math.asin(math.sqrt(min(1, hav)))


def continuation_audit(tornadoes, minutes, km):
    edges = defaultdict(list)
    referenced = set()
    for src, begin, end, _postal, _ in tornadoes:
        src_id = src["EVENT_ID"]
        other_zone = src["TOR_OTHER_CZ_FIPS"].lstrip("0")
        if not any(src[k].strip() for k in ("TOR_OTHER_CZ_FIPS", "TOR_OTHER_CZ_STATE", "TOR_OTHER_CZ_NAME", "TOR_OTHER_WFO")):
            continue
        referenced.add(src_id)
        if not other_zone or not src["TOR_OTHER_CZ_STATE"]:
            continue
        for dst, start, _end, state, _ in tornadoes:
            if src_id != dst["EVENT_ID"] and start >= begin and abs((start-end).total_seconds()) <= 60*minutes and other_zone == dst["CZ_FIPS"].lstrip("0") and state == src["TOR_OTHER_CZ_STATE"] and (not src["TOR_OTHER_WFO"] or src["TOR_OTHER_WFO"] == dst["WFO"]) and distance_km(src, dst) <= km:
                edges[src_id].append(dst["EVENT_ID"])
    incoming = Counter(d for ds in edges.values() for d in ds)
    pairs = {s: ds[0] for s, ds in edges.items() if len(ds) == 1 and incoming[ds[0]] == 1 and s not in edges.get(ds[0], [])}
    return {"referenced_rows": len(referenced), "unique_candidate_links": len(pairs),
            "unresolved_source_rows": sorted(referenced - pairs.keys()),
            "candidate_event_id_pairs": sorted(pairs.items())}


def summarize(rows, matched_ids):
    result = {}
    for hazard in HAZARDS:
        positive = [r[0] for r in rows if r[4].get(hazard) is True]
        result[hazard] = dict(
            positive_rows=len(positive),
            unknown_rows=sum(hazard in r[4] and r[4][hazard] is None for r in rows),
            below_threshold_rows=sum(r[4].get(hazard) is False for r in rows),
            administrative_episode_ids=len({r["EPISODE_ID"] for r in positive if r["EPISODE_ID"]}),
            positive_rows_without_episode_id=sum(not r["EPISODE_ID"] for r in positive),
            positive_rows_intersecting_sampled_hours=sum(r["EVENT_ID"] in matched_ids for r in positive),
        )
    return result


def split_conflicts(cases, buffer_hours):
    parsed = [(datetime.fromisoformat(c["init"]), datetime.fromisoformat(c["end"]), c["split"]) for c in cases]
    same_valid = same_init = target_too_close = span_too_close = 0
    minimum_target_gap = minimum_span_gap = None
    for i, (init, end, split) in enumerate(parsed):
        for j in range(i + 1, len(parsed)):
            other_init, other_end, other_split = parsed[j]
            if split == other_split:
                continue
            same_init += init == other_init
            same_valid += end == other_end
            gap = abs((end-other_end).total_seconds()) / 3600
            span_gap = max(0, (max(init, other_init)-min(end, other_end)).total_seconds() / 3600)
            minimum_target_gap = gap if minimum_target_gap is None else min(minimum_target_gap, gap)
            minimum_span_gap = span_gap if minimum_span_gap is None else min(minimum_span_gap, span_gap)
            target_too_close += gap < buffer_hours
            span_too_close += span_gap < buffer_hours
    return dict(forecast_only_buffer_hours=buffer_hours, same_valid_cross_split_pairs=same_valid,
                same_init_cross_split_pairs=same_init, target_gap_below_buffer_pairs=target_too_close,
                init_to_end_span_gap_below_buffer_pairs=span_too_close,
                minimum_target_gap_hours=minimum_target_gap, minimum_init_to_end_span_gap_hours=minimum_span_gap)


def run(details, plan, combined):
    rows = load_reports(details)
    with zipfile.ZipFile(checked(plan, PLAN_SHA)) as z:
        full = json.loads(z.read("full-plan.json"))
    combined_digest = "3faa8d6520add77440d359ff3c19121e5c19c7039fa2920cc11a58228b0f0e47"
    with zipfile.ZipFile(checked(combined, combined_digest)) as z:
        pilot = json.loads(z.read("audit.json"))
    keys = lambda row: (row["id"], row["init"], row["end"], row["lead"], row["split"])
    if len({keys(row) for row in pilot}) != 54 or not {keys(row) for row in pilot} <= {keys(row) for row in full}:
        raise ValueError("Combined 54 cases do not match the fixed plan")
    valid = [datetime.fromisoformat(c["end"]) for c in pilot]
    hours = sorted({h for h in valid if AUGUST_FIRST <= h <= SEPTEMBER_FIRST})
    matched = {h: [r for r in rows if match_hour(r[1], r[2], h)] for h in hours}
    tornadoes = [r for r in rows if r[4].get("tornado")]
    return dict(schema_version=1, storm_events_sha256=DETAILS_SHA, sampling_plan_sha256=PLAN_SHA,
                combined_audit_sha256=combined_digest,
                source_schema="https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/Storm-Data-Bulk-csv-Format.pdf",
                interval_start_inclusive="2026-08-13T00:00:00Z", interval_end_exclusive="2026-09-01T00:00:00Z",
                pilot_cases=len(pilot), pilot_cases_in_august_overlap=sum(h in matched for h in valid),
                unique_august_pilot_valid_hours=len(hours), full_plan_forecast_only_split_audit=split_conflicts(full, 48),
                positive_support=summarize(rows, {r[0]["EVENT_ID"] for rs in matched.values() for r in rs}),
                positive_pilot_hours_by_hazard={h: sum(any(r[4].get(h) is True for r in rs) for rs in matched.values()) for h in HAZARDS},
                wind_candidate_rows_by_magnitude_type=dict(Counter(r[0]["MAGNITUDE_TYPE"] or "missing" for r in rows if r[0]["EVENT_TYPE"]=="Thunderstorm Wind")),
                tornado_continuation_sensitivity={f"{m}min_{k}km": continuation_audit(tornadoes,m,k) for m,k in ((0,0),(5,5),(10,10),(20,20))},
                limitations=[
                    "Overlap uses UTC hourly windows and only August coverage. Not a spatial matchup, valid-cell mask, or negative label.",
                    "Candidate reported rows and administrative episode IDs are not independently verified storms. Tornado links are candidate-only; no unflagged segment merging.",
                    "Wind positives use gusts in knots only; sustained-only and unknown wind types stay unknown. Estimated gusts remain included and counted separately by row type.",
                    "The split audit checks forecast metadata only. No observation grouping across fall partitions is possible from this snapshot; a pass cannot certify independence.",
                ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("details", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("combined_audit", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.details, args.plan, args.combined_audit), indent=2, sort_keys=True))
