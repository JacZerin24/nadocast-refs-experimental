"""Normalize SPC annual historical tornado/hail/wind CSVs.
SPC historical files use fixed CST (UTC-6); verify source documentation
before using other datasets. Unrated tornadoes (-9) are retained for the general tornado target.
"""
import argparse
import csv
import json
from datetime import datetime, timezone, timedelta
import math

CST = timezone(timedelta(hours=-6))
FIELDS = ["valid_time","lat","lon","hazard","magnitude"]

def normalize(rows, hazard):
    seen = set()
    counts = {"accepted":0,"rejected":0,"duplicates":0}
    output = []
    for row in rows:
        try:
            dt = datetime.fromisoformat(row["date"]+"T"+row["time"]).replace(tzinfo=CST).astimezone(timezone.utc)
            lat, lon, mag = (float(row[k]) for k in ("slat","slon","mag"))
            if not all(map(math.isfinite,(lat,lon,mag))) or not 15<=lat<=60 or not -180<=lon<=-50 or (mag<0 and not (hazard=="tor" and mag==-9)):
                raise ValueError("invalid coordinates or magnitude")
            if hazard=="tor" and mag not in (*range(6),-9):
                raise ValueError("unknown tornado rating")
            key = (dt.isoformat(),lat,lon,hazard,mag)
        except (ValueError,KeyError,TypeError):
            counts["rejected"]+=1
            continue
        if key in seen:
            counts["duplicates"]+=1
            continue
        seen.add(key)
        output.append(dict(zip(FIELDS,key)))
        counts["accepted"]+=1
    return output,counts

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("hazard",choices=["tor","hail","wind"])
    p.add_argument("input")
    p.add_argument("output")
    a=p.parse_args()
    with open(a.input,encoding="utf-8-sig",newline="") as f:
        rows,counts=normalize(csv.DictReader(f),a.hazard)
    with open(a.output,"w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(counts))
