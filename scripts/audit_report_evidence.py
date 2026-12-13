"""Inventory August event rows by report state and hazard, without labels."""
import argparse
import json
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

if __package__:
    from .audit_august_episode_support import (
        CONUS, DETAILS_SHA, HAZARDS, PLAN_SHA, UTC, checked, load_reports, match_hour,
    )
    from .audit_observation_eligibility import IN_SCOPE, temporal_status
else:
    from audit_august_episode_support import (
        CONUS, DETAILS_SHA, HAZARDS, PLAN_SHA, UTC, checked, load_reports, match_hour,
    )
    from audit_observation_eligibility import IN_SCOPE, temporal_status


def summarize(reports, hours):
    by_state = defaultdict(lambda: defaultdict(Counter))
    for row, begin, end, state, classifications in reports:
        if not any(match_hour(begin, end, hour) for hour in hours):
            continue
        for hazard, qualifies in classifications.items():
            bucket = ("qualifying_rows" if qualifies is True else
                      "below_threshold_rows" if qualifies is False else "unknown_intensity_rows")
            counts = by_state[state][hazard]
            counts[bucket] += 1
            if hazard.startswith("wind_"):
                kind = row["MAGNITUDE_TYPE"].strip()
                counts["wind_type_" + (kind if kind in {"MG", "EG", "MS", "ES"} else "other_or_missing")] += 1
    totals = {hazard: Counter() for hazard in HAZARDS}
    for hazards in by_state.values():
        for hazard, counts in hazards.items():
            totals[hazard].update(counts)
    return {
        "by_report_state": {state: dict(hazards) for state, hazards in by_state.items()},
        "conus_report_totals": totals,
        "report_state_frame": sorted(CONUS.values()),
        "spatial_hazard_coverage": "unassessed",
        "labels_generated": False,
        "omitted_state_hazard_or_bucket": "no matching source rows in this inventory, not a negative observation",
    }


def audit(details, plan):
    with zipfile.ZipFile(checked(plan, PLAN_SHA)) as archive:
        cases = json.loads(archive.read("full-plan.json"))
    if len({row["id"] for row in cases}) != len(cases):
        raise ValueError("Duplicate fixed-plan IDs")
    in_scope = [row for row in cases if temporal_status([row["end"]]) == IN_SCOPE]
    hours = sorted({datetime.fromisoformat(row["end"]).astimezone(UTC) for row in in_scope})
    return {
        "schema_version": 1,
        "storm_events_sha256": DETAILS_SHA,
        "sampling_plan_sha256": PLAN_SHA,
        "ncei_schema": "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/Storm-Data-Bulk-csv-Format.pdf",
        "scope_cases_by_split": Counter(row["split"] for row in in_scope),
        "unique_target_hours": len(hours),
        "target_hour_ends_utc": [hour.isoformat() for hour in hours],
        "limitations": [
            "Reported geography is the NCEI state field, not a path, point match, or 25-mile footprint.",
            "A source row is counted once per hazard even if it overlaps more than one planned hour.",
            "Magnitude classes use the existing August inventory logic, not a new label rule.",
            "An event segment is not an independent storm, and the sampled fixed plan is not the archived subset.",
        ],
        **summarize(load_reports(details), hours),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("details", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.details, args.plan), indent=2, sort_keys=True))
