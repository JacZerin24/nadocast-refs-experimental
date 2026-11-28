"""Download annual SPC historical CSVs and build provenance manifest."""
import csv, io, hashlib, json, argparse, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from normalize_spc import normalize

def collect(year,out):
    out.mkdir(parents=True,exist_ok=True)
    manifest=[]
    merged=[]
    for hazard,suffix in [("tor","torn"),("hail","hail"),("wind","wind")]:
        url=f"https://www.spc.noaa.gov/wcm/data/{year}_{suffix}.csv"
        with urllib.request.urlopen(url,timeout=90) as r:
            raw=r.read()
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not {"date","time","slat","slon","mag","tz"}.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected SPC schema")
        rows=list(reader)
        # Existing normalizer assumes CST; refuse other timezones rather than silently shift.
        eligible=[r for r in rows if r["tz"].strip()=="3" and (hazard!="tor" or r.get("sg","1")=="1")]
        normalized,counts=normalize(eligible,hazard)
        merged.extend(normalized)
        (out/f"{year}_{suffix}.csv").write_bytes(raw)
        manifest.append(dict(url=url,sha256=hashlib.sha256(raw).hexdigest(),retrieved=datetime.now(timezone.utc).isoformat(),raw_rows=len(rows),excluded_before_normalization=len(rows)-len(eligible),**counts))
    with (out/"reports.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["valid_time","lat","lon","hazard","magnitude"])
        w.writeheader()
        w.writerows(sorted(merged,key=lambda r:r["valid_time"]))
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print(json.dumps(manifest,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("year",type=int)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    collect(a.year,a.output)
