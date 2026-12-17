"""Offline preflight for the pilot's same-directory, fresh-process recovery."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from scripts.audit_prospective_reserve import utc
from scripts.refs_pilot_guard import run_pilot, replay, encoded

CLOCK = utc("2026-12-20T13:00:00Z")
FIXTURE = b"""<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">
<Name>noaa-rrfs-ops-pds</Name><Prefix>refs.20261217/</Prefix>
<IsTruncated>false</IsTruncated><KeyCount>0</KeyCount></ListBucketResult>"""


def offline_fixture(_):
    return FIXTURE


def never_fetch(_):
    raise AssertionError("duplicate invocation called the fixture transport")


def worker(root, phase):
    root = Path(root)
    state = root / "synthetic-state"
    evidence = root / "synthetic-evidence.json"
    if phase == "write":
        path, digest = run_pilot(state, offline_fixture, lambda: CLOCK)
        # Kept outside the snapshot and read by a second independent process.
        with evidence.open("xb") as f:
            f.write(encoded({"name": path.name, "sha256": digest, "synthetic": True}))
        return {"written": True, "sha256": digest}
    meta = json.loads(evidence.read_bytes())
    counts = replay(state / meta["name"], meta["sha256"])
    try:
        run_pilot(state, never_fetch, lambda: CLOCK)
    except FileExistsError:
        return {"duplicate_rejected": True, "counts": counts, "sha256": meta["sha256"]}
    raise AssertionError("duplicate invocation was not rejected")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path, help="Dedicated synthetic test directory, never production state")
    ap.add_argument("--phase", choices=("write", "read"))
    a = ap.parse_args()
    if a.phase:
        print(json.dumps(worker(a.root, a.phase), sort_keys=True))
        return
    a.root.mkdir(parents=True, exist_ok=False)
    for phase in ("write", "read"):
        subprocess.run([sys.executable, "-m", "scripts.refs_pilot_state_preflight",
                        str(a.root), "--phase", phase], check=True, timeout=15)


if __name__ == "__main__":
    main()
