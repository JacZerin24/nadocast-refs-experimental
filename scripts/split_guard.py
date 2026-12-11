"""Detect shared valid hours and candidate dependence groups across splits."""
from collections import defaultdict
from datetime import datetime, timezone


def split_conflicts(cases):
    """Cases contain case_id, split, valid_ends and optional namespaced group_keys.

    Multi-hour windows must supply every verified hour end. Empty input is allowed;
    this structural check does not certify coverage or independent events.
    """
    seen_ids = set()
    by_hour, by_group = defaultdict(list), defaultdict(list)
    for case in cases:
        identifier, split = case["case_id"], case["split"]
        if not isinstance(identifier, str) or not identifier.strip() or identifier in seen_ids:
            raise ValueError("Missing or duplicate case ID")
        if not isinstance(split, str) or not split.strip():
            raise ValueError("Missing split")
        seen_ids.add(identifier)
        ends = case["valid_ends"]
        if not ends or isinstance(ends, str):
            raise ValueError("Case has no valid-hour list")
        normalized = set()
        for end in ends:
            t = datetime.fromisoformat(end)
            if t.utcoffset() is None:
                raise ValueError("Valid hour must carry an explicit UTC offset")
            t = t.astimezone(timezone.utc)
            if t.minute or t.second or t.microsecond:
                raise ValueError("Valid-hour end must fall on a UTC hour")
            normalized.add(t.isoformat())
        keys = set()
        for raw in case.get("group_keys", ()):
            if not isinstance(raw, (list, tuple)) or len(raw) != 3 or any(not isinstance(x,str) or not x.strip() for x in raw):
                raise ValueError("Group key must contain snapshot, scenario and component ID")
            keys.add(tuple(raw))
        for key in normalized:
            by_hour[key].append((split, identifier))
        for key in keys:
            by_group[key].append((split, identifier))

    def conflicts(index):
        return [{"key": k, "splits": sorted({p[0] for p in values}),
                 "case_ids": sorted({p[1] for p in values})}
                for k, values in sorted(index.items()) if len({p[0] for p in values}) > 1]

    return {"shared_valid_hours": conflicts(by_hour), "shared_candidate_groups": conflicts(by_group)}
