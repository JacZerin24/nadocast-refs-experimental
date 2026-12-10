"""Count provisional report-dependence groups; never assign storm identities."""
import argparse
import json
import math
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

if __package__:
    from .audit_august_episode_support import (
        AUGUST_FIRST, SEPTEMBER_FIRST, DETAILS_SHA, HAZARDS, PLAN_SHA,
        checked, load_reports, match_hour,
    )
else:
    from audit_august_episode_support import (
        AUGUST_FIRST, SEPTEMBER_FIRST, DETAILS_SHA, HAZARDS, PLAN_SHA,
        checked, load_reports, match_hour,
    )


def endpoints(row):
    points = []
    for loc in ("BEGIN", "END"):
        try:
            lat, lon = float(row[loc+"_LAT"]), float(row[loc+"_LON"])
        except (KeyError, ValueError):
            continue
        if 24 <= lat <= 50 and -125 <= lon <= -66:
            points.append((math.radians(lat), math.radians(lon)))
    return set(points)


def separation_km(p, q):
    a, b = p
    c, d = q
    hav = math.sin((c-a)/2)**2 + math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2
    return 12742 * math.asin(math.sqrt(min(1, hav)))


def clusters(reports, hours, km, administrative=False):
    rows = sorted(reports, key=lambda r: (r[1], r[0]["EVENT_ID"]))
    coords = [endpoints(r[0]) for r in rows]
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        a, b = root(i), root(j)
        if a != b:
            parent[max(a,b)] = min(a,b)

    cap = timedelta(hours=hours)
    buckets = {}
    cross_office_edges = 0
    for i, (row, begin, end, _, _) in enumerate(rows):
        if administrative and row["EPISODE_ID"]:
            union(i, buckets.setdefault(row["EPISODE_ID"], i))
        for j in range(i+1, len(rows)):
            other, start, _, _, _ = rows[j]
            if start - end > cap:
                break
            if any(separation_km(a,b) <= km for a in coords[i] for b in coords[j]):
                union(i,j)
                cross_office_edges += bool(row["WFO"] and other["WFO"] and row["WFO"] != other["WFO"])

    groups = {}
    for i, row in enumerate(rows):
        groups.setdefault(root(i), []).append(row)
    return list(groups.values()), cross_office_edges, sum(not c for c in coords)


def summarize(groups, sampled):
    output = {}
    for hazard in HAZARDS:
        positives = [[r for r in g if r[4].get(hazard) is True] for g in groups]
        positive = [g for g in positives if g]
        output[hazard] = {
            "positive_dependence_groups": len(positive),
            "groups_intersecting_fixed_plan_hours": sum(
                any(any(match_hour(r[1], r[2], hour) for hour in sampled) for r in g)
                for g in positive
            ),
        }
    return output


def run(details, plan):
    rows = load_reports(details)
    with zipfile.ZipFile(checked(plan, PLAN_SHA)) as z:
        full = json.loads(z.read("full-plan.json"))
    valid = [datetime.fromisoformat(c["end"]) for c in full]
    sampled = sorted({h for h in valid if AUGUST_FIRST <= h <= SEPTEMBER_FIRST})
    scenarios = []
    for hours, km, administrative in ((1,40,False),(3,80,False),(6,160,False),(6,160,True)):
        groups, cross_office, missing = clusters(rows, hours, km, administrative)
        spans = [round((max(r[2] for r in g)-min(r[1] for r in g)).total_seconds()/3600, 3) for g in groups]
        scenarios.append(dict(max_pair_time_gap_h=hours, max_pair_endpoint_distance_km=km,
                              same_ncei_episode_links=administrative, groups=len(groups),
                              missing_usable_coordinate_rows=missing, cross_office_proximity_edges=cross_office,
                              single_row_groups=sum(len(g)==1 for g in groups),
                              max_group_rows=max(map(len,groups)),
                              groups_spanning_at_least_24h=sum(s>=24 for s in spans),
                              max_group_span_h=max(spans), hazards=summarize(groups,sampled)))
    return dict(schema_version=1, storm_events_sha256=DETAILS_SHA, sampling_plan_sha256=PLAN_SHA,
                utc_overlap=["2026-08-13T00:00:00Z","2026-09-01T00:00:00Z"],
                candidate_report_rows=len(rows), fixed_plan_august_forecast_cases=sum(h in sampled for h in valid),
                distinct_fixed_plan_august_hours=len(sampled), scenarios=scenarios,
                limitations=[
                    "Sensitivity on the August development overlap, not independently identified storms.",
                    "Edges use reported endpoint proximity and nonnegative interval separation; same episode ID links are tested separately. No claim of matching tornado paths.",
                    "Transitive chaining can merge unrelated systems; missing coordinates can split systems. Shared groups or same valid times must not cross future data partitions.",
                    "Fixed-plan intersection is time-only; it does not verify forecasts, complete spatial coverage, negatives, or independence in later partitions.",
                ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("details", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.details, args.plan), sort_keys=True, indent=2))
