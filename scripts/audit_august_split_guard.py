"""Reproduce the longest August groups and apply a structural split guard."""
import argparse
import json
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

if __package__:
    from .audit_august_dependence import clusters
    from .audit_august_episode_support import AUGUST_FIRST, SEPTEMBER_FIRST, DETAILS_SHA, PLAN_SHA, checked, load_reports, match_hour
    from .split_guard import split_conflicts
else:
    from audit_august_dependence import clusters
    from audit_august_episode_support import AUGUST_FIRST, SEPTEMBER_FIRST, DETAILS_SHA, PLAN_SHA, checked, load_reports, match_hour
    from split_guard import split_conflicts


def group_id(group):
    return min(r[0]["EVENT_ID"] for r in group)


def metrics(group):
    start = min(r[1] for r in group)
    end = max(r[2] for r in group)
    observed_end, gap = start, 0.0
    for _, begin, finish, _, _ in sorted(group, key=lambda r: r[1]):
        gap = max(gap, (begin - observed_end).total_seconds() / 3600)
        observed_end = max(observed_end, finish)
    return {
        "begin_utc": start.isoformat(), "end_utc": end.isoformat(),
        "span_h": round((end-start).total_seconds()/3600, 4),
        "largest_report_free_gap_h": round(gap, 4), "rows": len(group),
        "event_ids": sorted(r[0]["EVENT_ID"] for r in group),
        "office_count": len({r[0]["WFO"] for r in group if r[0]["WFO"]}),
    }


def run(details, plan):
    rows = load_reports(details)
    with zipfile.ZipFile(checked(plan, PLAN_SHA)) as archive:
        full = json.loads(archive.read("full-plan.json"))
    proximity, _, _ = clusters(rows, 6, 160)
    mixed, _, _ = clusters(rows, 6, 160, True)
    prox_by_event = {r[0]["EVENT_ID"]: group_id(g) for g in proximity for r in g}
    top = sorted(mixed, key=lambda g: (-(max(r[2] for r in g)-min(r[1] for r in g)).total_seconds(), group_id(g)))[:3]
    diagnostics = []
    for group in top:
        parts = defaultdict(list)
        episodes = defaultdict(set)
        for row in group:
            part = prox_by_event[row[0]["EVENT_ID"]]
            parts[part].append(row)
            if row[0]["EPISODE_ID"]:
                episodes[row[0]["EPISODE_ID"]].add(part)
        diagnostics.append({**metrics(group),
                            "proximity_subgroups": {k: metrics(v) for k, v in parts.items()},
                            "bridging_episode_ids": {k: sorted(v) for k,v in episodes.items() if len(v)>1}})

    cases = []
    with_observed_window = 0
    for item in full:
        h = datetime.fromisoformat(item["end"])
        keys = []
        if AUGUST_FIRST <= h <= SEPTEMBER_FIRST:
            with_observed_window += 1
            for scenario, groups in (("6h_160km", proximity), ("6h_160km_plus_admin", mixed)):
                for group in groups:
                    if any(match_hour(r[1], r[2], h) for r in group):
                        keys.append((DETAILS_SHA, scenario, group_id(group)))
        cases.append(dict(case_id=str(item["id"]), split=item["split"], valid_ends=[item["end"]], group_keys=keys))
    return {"schema_version":1, "storm_events_sha256":DETAILS_SHA, "sampling_plan_sha256":PLAN_SHA,
            "longest_mixed_groups":diagnostics, "fixed_plan_cases":len(cases),
            "cases_eligible_for_report_matching":with_observed_window,
            "cases_with_any_candidate_group":sum(bool(c["group_keys"]) for c in cases),
            "cross_split_conflicts":split_conflicts(cases),
            "limitations":["All report-matched cases are in August training; no observation-based check of fall independence.",
                           "Bridges are administrative IDs spanning proximity subgroups, not verified storm tracks.",
                           "Report-free gaps mean gaps in candidate reports, not verified quiet weather."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("details", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.details, args.plan), sort_keys=True, indent=2))
