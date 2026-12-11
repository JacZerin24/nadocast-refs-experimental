"""Dry-run exclusions for the frozen REFS plan; does not certify truth coverage."""
import argparse
import json
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

if __package__:
    from .audit_august_dependence import clusters
    from .audit_august_episode_support import (
        AUGUST_FIRST, DETAILS_SHA, HAZARDS, HOUR, PLAN_SHA, SEPTEMBER_FIRST,
        checked, load_reports, match_hour,
    )
    from .split_guard import split_conflicts
else:
    from audit_august_dependence import clusters
    from audit_august_episode_support import (
        AUGUST_FIRST, DETAILS_SHA, HAZARDS, HOUR, PLAN_SHA, SEPTEMBER_FIRST,
        checked, load_reports, match_hour,
    )
    from split_guard import split_conflicts


SCENARIOS = ((1, 40, False), (3, 80, False), (6, 160, False), (6, 160, True))
BUFFER_HOURS = 48


def manifest(cases):
    """Return an overlay on the original assignments, never edit the cases."""
    cases = sorted(cases, key=lambda c: c["case_id"])
    conflicts = split_conflicts(cases)
    reasons = defaultdict(list)
    for check, collisions in conflicts.items():
        for collision in collisions:
            for case_id in collision["case_ids"]:
                reasons[case_id].append({"reason": check, **collision})

    spans = []
    for c in cases:
        ends = sorted({datetime.fromisoformat(t).astimezone(timezone.utc) for t in c["valid_ends"]})
        start = datetime.fromisoformat(c["init"])
        if start.utcoffset() is None:
            raise ValueError("Initialization must carry an explicit UTC offset")
        if start > ends[0] - HOUR:
            raise ValueError("Initialization is after the start of the first target hour")
        spans.append((c, start, ends[-1]))

    minimum_gap = None
    buffer_pairs = 0
    for (a, a_start, a_end), (b, b_start, b_end) in combinations(spans, 2):
        if a["split"] == b["split"]:
            continue
        gap = max(0, (max(a_start, b_start) - min(a_end, b_end)).total_seconds() / 3600)
        minimum_gap = gap if minimum_gap is None else min(gap, minimum_gap)
        if gap < BUFFER_HOURS:
            buffer_pairs += 1
            for c, other in ((a, b), (b, a)):
                reasons[c["case_id"]].append({
                    "reason": "forecast_span_buffer",
                    "other_case_id": other["case_id"], "other_split": other["split"],
                    "gap_hours": gap,
                })

    exclusions = [
        {"case_id": c["case_id"], "split": c["split"], "lead_bin": c["lead_bin"],
         "reasons": reasons[c["case_id"]]}
        for c in cases if c["case_id"] in reasons
    ]

    strata = sorted({(c["split"], c["lead_bin"]) for c in cases})

    def support(selected):
        by_stratum = defaultdict(list)
        for c in selected:
            by_stratum[(c["split"], c["lead_bin"])].append(c)
        return [
            {"split": split, "lead_bin": lead, "case_count": len(subset),
             "cases_inside_august_report_matching_window": sum(
                 c["august_matching_window"] for c in subset),
             "cases_with_candidate_report_by_hazard": {
                 h: sum(h in c["candidate_hazards"] for c in subset) for h in HAZARDS
             } if any(c["august_matching_window"] for c in subset) else None}
            for split, lead in strata for subset in [by_stratum[(split, lead)]]
        ]

    kept = [c for c in cases if c["case_id"] not in reasons]
    return {
        "buffer_hours": BUFFER_HOURS, "buffer_cross_split_pairs": buffer_pairs,
        "buffer_definition": "Gap between closed initialization-to-last-valid-end spans",
        "minimum_cross_split_forecast_span_gap_hours": minimum_gap,
        "case_count_before": len(cases), "case_count_after": len(kept),
        "excluded_case_count": len(exclusions), "exclusions": exclusions,
        "support_before": support(cases), "support_after": support(kept),
    }


def run(details, plan):
    rows = load_reports(details)
    with zipfile.ZipFile(checked(plan, PLAN_SHA)) as archive:
        full = json.loads(archive.read("full-plan.json"))

    group_by_event = defaultdict(list)
    scenario_names = []
    for hours, km, administrative in SCENARIOS:
        name = f"{hours}h_{km}km" + ("_plus_admin" if administrative else "")
        scenario_names.append(name)
        groups, _, _ = clusters(rows, hours, km, administrative)
        for group in groups:
            component = min(r[0]["EVENT_ID"] for r in group)
            for row, *_ in group:
                group_by_event[row["EVENT_ID"]].append((DETAILS_SHA, name, component))

    match_by_hour = {}
    cases = []
    for c in full:
        end = datetime.fromisoformat(c["end"])
        overlap = AUGUST_FIRST <= end <= SEPTEMBER_FIRST
        if overlap and end not in match_by_hour:
            match_by_hour[end] = [r for r in rows if match_hour(r[1], r[2], end)]
        matched = match_by_hour.get(end, [])
        cases.append({
            "case_id": str(c["id"]), "split": c["split"], "init": c["init"],
            "lead_bin": c["lead_bin"], "valid_ends": [c["end"]],
            "august_matching_window": overlap,
            "candidate_hazards": {h for r in matched for h in HAZARDS if r[4].get(h) is True},
            "group_keys": {key for r in matched for key in group_by_event[r[0]["EVENT_ID"]]},
        })

    return {
        "schema_version": 1, "storm_events_sha256": DETAILS_SHA, "sampling_plan_sha256": PLAN_SHA,
        "candidate_group_scenarios": scenario_names, "overlay": manifest(cases),
        "limitations": [
            "The frozen plan is unchanged. Exclusions are not replacement sampling.",
            "Hazard counts are time-only candidate positive case counts, not spatial labels, independent events, or verified negatives.",
            "No eligible report-matching windows outside August training; null means not assessed, not zero hazard support.",
            "This historical audit does not certify later independence or authorize fitting.",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("details", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.details, args.plan), sort_keys=True, indent=2))
