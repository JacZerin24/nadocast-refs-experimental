"""Retrieve one operational REFS lead and compare index metadata."""
import argparse
import json
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from datetime import datetime

BASE = "https://noaa-rrfs-ops-pds.s3.amazonaws.com/"
ROOT = Path(__file__).resolve().parents[1]

def url(date, cycle, product, hour):
    datetime.strptime(date, "%Y%m%d")
    if cycle not in ("00","06","12","18") or product not in ("mean","prob") or not 1 <= hour <= 60:
        raise ValueError("Invalid cycle, product or hour")
    return BASE + f"refs.{date}/{cycle}/ensprod/refs.t{cycle}z.{product}.f{hour:02d}.conus.grib2"

def normalize(line):
    line = re.sub(r"^\d+(?:\.\d+)?:\d+:d=\d+:", "", line.strip())
    return re.sub(r"(?<=:)\d+ hour fcst(?=:)", "hour fcst", line).rstrip(":")

def compare(product, index):
    observed = {normalize(line) for line in index.splitlines() if line.strip()}
    expected = (ROOT / f"config/href_{product}_inventory.txt").read_text().splitlines()
    rows = []
    for line in expected:
        if not line.strip():
            continue
        key = normalize(line)
        candidates = sorted(x for x in observed if x.split(":")[:2] == key.split(":")[:2])
        rows.append({"href": key, "status": "text_match_needs_semantic_review" if key in observed else "unmatched", "refs_candidates": candidates})
    return rows

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("date")
    p.add_argument("--cycle", default="12")
    p.add_argument("--hour", type=int, default=1)
    p.add_argument("--output", type=Path, default=Path("sample"))
    p.add_argument("--download", action="store_true")
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    report = {}
    for product in ("mean","prob"):
        source = url(a.date,a.cycle,product,a.hour)
        filename = source.rsplit("/",1)[-1]
        try:
            with urllib.request.urlopen(source+".idx", timeout=60) as response:
                index = response.read().decode()
        except urllib.error.HTTPError as exc:
            if exc.code != 404 or not a.download:
                raise
            index = None
            print("Missing remote index:",source+".idx")
        if a.download:
            target = a.output/filename
            partial = target.with_suffix(".part")
            with urllib.request.urlopen(source, timeout=120) as response, partial.open("wb") as out:
                shutil.copyfileobj(response,out)
            with partial.open("rb") as inp:
                if inp.read(4) != b"GRIB":
                    raise RuntimeError("Not a GRIB file")
                inp.seek(-4,2)
                if inp.read() != b"7777":
                    raise RuntimeError("Incomplete GRIB file")
            partial.replace(target)
            if index is None:
                index = subprocess.check_output(['wgrib2',str(target),'-s'],text=True)
        if not index or not index.strip():
            raise RuntimeError('Empty index')
        (a.output/(filename+'.idx')).write_text(index)
        report[product] = compare(product,index)
    (a.output/"crosswalk.json").write_text(json.dumps(report,indent=2))

if __name__ == "__main__":
    main()
