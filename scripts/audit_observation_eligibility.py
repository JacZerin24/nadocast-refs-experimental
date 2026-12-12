"""Audit temporal scope of pinned observations without assigning hazard labels."""
import argparse
import json
import zipfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from .audit_august_episode_support import DETAILS_SHA, PLAN_SHA, checked
else:
    from audit_august_episode_support import DETAILS_SHA, PLAN_SHA, checked


UTC = timezone.utc
HOUR = timedelta(hours=1)
REVIEWED_START = datetime(2026, 8, 13, tzinfo=UTC)
REVIEWED_STOP = datetime(2026, 9, 1, tzinfo=UTC)
IN_SCOPE = "inside_temporal_audit_scope"
OUTSIDE = "outside_temporal_audit_scope"


def temporal_status(valid_ends):
    """Check every hour of one contiguous product window, not just its final end."""
    if not isinstance(valid_ends, (tuple, list)) or not valid_ends:
        raise ValueError("Provide a nonempty sequence of hourly valid ends")
    ends = []
    for raw in valid_ends:
        value = datetime.fromisoformat(raw)
        if value.utcoffset() is None:
            raise ValueError("Valid ends must carry an explicit offset")
        value = value.astimezone(UTC)
        if value.minute or value.second or value.microsecond:
            raise ValueError("Valid ends must align to whole UTC hours")
        ends.append(value)
    ends.sort()
    if any(b - a != HOUR for a, b in zip(ends, ends[1:])):
        raise ValueError("Target hours must be contiguous with no duplicates")
    if ends[0] - HOUR >= REVIEWED_START and ends[-1] <= REVIEWED_STOP:
        return IN_SCOPE
    return OUTSIDE


def audit(details, plan):
    checked(details, DETAILS_SHA)
    with zipfile.ZipFile(checked(plan, PLAN_SHA)) as archive:
        cases = json.loads(archive.read("full-plan.json"))
    if len({row["id"] for row in cases}) != len(cases):
        raise ValueError("Duplicate fixed-plan IDs")
    counts = Counter(
        (row["split"], row["lead_bin"], temporal_status([row["end"]]))
        for row in cases
    )
    records = [
        {"split": split, "lead_bin": lead, "inside": counts[split, lead, IN_SCOPE],
         "outside": counts[split, lead, OUTSIDE]}
        for split, lead in sorted({(split, lead) for split, lead, _ in counts})
    ]
    return {
        "schema_version": 1, "policy_version": "2026-12-12-v1",
        "storm_events_sha256": DETAILS_SHA, "sampling_plan_sha256": PLAN_SHA,
        "temporal_audit_scope": {
            "from_inclusive_utc": REVIEWED_START.isoformat(),
            "through_exclusive_utc": REVIEWED_STOP.isoformat(),
        },
        "full_plan_count": len(cases), "by_split_and_lead_bin": records,
        "coverage_verified": False, "labeling_authorized_by_this_audit": False,
        "limitation": "Inside means eligible for candidate report inventory only. "
                      "Coverage, intensity certainty, spatial match and independence are separate.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("details", type=Path)
    parser.add_argument("plan", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.details, args.plan), indent=2, sort_keys=True))
