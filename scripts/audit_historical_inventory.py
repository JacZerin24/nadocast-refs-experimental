"""Summarize a preserved REFS sampling-plan ZIP offline; no GRIB downloads."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

PINNED_PLAN_SHA256 = "574ed4bc888e70645ce3ae98cafc02016fd5a5d16ffccd7912545ab0da32cd73"
CYCLES = ("00", "06", "12", "18")
CUTOVER = datetime(2026, 11, 3, 12, tzinfo=timezone.utc)
BINS = ((1, 12), (13, 24), (25, 36), (37, 48), (49, 60))


def summarize(path):
    digest = sha256(path.read_bytes()).hexdigest()
    with ZipFile(path) as z:
        raw = z.read("inventory.json")
        manifest = json.loads(z.read("manifest.json"))
        plan = json.loads(z.read("full-plan.json"))
    rows = sorted(json.loads(raw), key=lambda r: r["date"])
    dates = [date.fromisoformat(r["date"]) for r in rows]
    if not dates or dates != [dates[0] + timedelta(days=i) for i in range(len(dates))]:
        raise ValueError("Inventory dates are missing or duplicated")
    windows = manifest["windows"]
    table, sample, totals = (defaultdict(Counter) for _ in range(3))
    gap_cycles, pre_cutover_plan = [], []
    for row in rows:
        if "error" in row or set(row.get("cycles", {})) != set(CYCLES):
            raise ValueError(f"Incomplete listing on {row['date']}")
        for cyc in CYCLES:
            init = datetime.fromisoformat(f"{row['date']}T{cyc}:00:00+00:00")
            era = "pre_cutover" if init < CUTOVER else "production_date_onward"
            block = row["cycles"][cyc]
            listed = set(block["paired"])
            missing = set(block["missing"])
            if listed & missing or listed | missing != set(range(1, 61)):
                raise ValueError(f"Inconsistent lead inventory at {init.isoformat()}")
            if missing:
                gap_cycles.append({"init": init.isoformat(), "missing_leads": sorted(missing)})
            for lo, hi in BINS:
                label = f"F{lo:02d}–F{hi:02d}"
                for h in range(lo, hi + 1):
                    end = (init + timedelta(hours=h)).date().isoformat()
                    part = next((k for k, (a, b) in windows.items() if a <= end < b), "outside")
                    state = "listed" if h in listed else "missing"
                    table[(era, cyc, label)][state] += 1
                    totals[(era, label)][state] += 1
                    sample[(part, era, label)][state] += 1
    eligible = Counter()
    for (part, _, lead), vals in sample.items():
        if part != "outside" and lead in ("F01–F12", "F13–F24", "F25–F36"):
            eligible.update(vals)
    frame = manifest["frame"]
    if (sum(eligible.values()), eligible["listed"], eligible["missing"]) != (
        frame["expected"], frame["available"], frame["missing"]
    ):
        raise ValueError("Recomputed F01–F36 counts disagree with archived sampling frame")
    for row in plan:
        if row["split"] == "verification" and datetime.fromisoformat(row["init"]) < CUTOVER:
            pre_cutover_plan.append({k: row[k] for k in ("id", "init", "end", "lead")})

    def output_counts(source, names):
        return [
            dict(zip(names, key)) | {"listed": counts["listed"], "expected": sum(counts.values())}
            for key, counts in sorted(source.items())
        ]

    return {
        "schema_version": 1,
        "scope": "Pair listing only; not GRIB readability, label coverage, or episode support.",
        "source_run_id": 47023740264 if digest == PINNED_PLAN_SHA256 else None,
        "source_artifact_id": 15680247125 if digest == PINNED_PLAN_SHA256 else None,
        "sampling_plan_zip_sha256": digest,
        "inventory_sha256": sha256(raw).hexdigest(),
        "initialization_date_range_inclusive": [dates[0].isoformat(), dates[-1].isoformat()],
        "cutover_reference_utc": CUTOVER.isoformat(),
        "cutover_scope": "NWS implementation reference, not per-file model version evidence",
        "issue_date_count": len(dates),
        "nominal_cycle_count": len(dates) * len(CYCLES),
        "f01_f36_sampling_frame": {
            "listed": eligible["listed"],
            "expected": sum(eligible.values()),
            "missing": eligible["missing"],
        },
        "by_initialization_era_and_lead": output_counts(totals, ("era", "lead_bin")),
        "by_initialization_era_cycle_and_lead": output_counts(table, ("era", "cycle_utc", "lead_bin")),
        "by_valid_date_partition_initialization_era_and_lead": output_counts(
            sample, ("partition", "era", "lead_bin")
        ),
        "cycles_with_gaps": gap_cycles,
        "full_plan_verification_samples_with_pre_cutover_initialization": pre_cutover_plan,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sampling_plan_zip", type=Path)
    print(json.dumps(summarize(cli.parse_args().sampling_plan_zip), indent=2))
