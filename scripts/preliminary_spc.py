"""Retrieve SPC daily filtered reports; never infer coverage from missing files."""
import csv,io,json,urllib.request,hashlib,argparse
from datetime import datetime,date,timedelta,timezone
from pathlib import Path

def parse(raw,day,hazard):
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required={"Time","Lat","Lon"}
    if not required.issubset(reader.fieldnames or []): raise ValueError("Unexpected report schema")
    result=[]
    for row in reader:
        hhmm=row["Time"].strip().zfill(4)
        hour,minute=int(hhmm[:2]),int(hhmm[2:])
        dt=datetime.combine(day,datetime.min.time(),tzinfo=timezone.utc)+timedelta(days=int(hour<12),hours=hour,minutes=minute)
        lat,lon=float(row["Lat"]),float(row["Lon"])
        if not 15<=lat<=60 or not -180<=lon<=-50 or not 0<=hour<24 or not 0<=minute<60: raise ValueError("Invalid report")
        magnitude=-9
        if hazard=="hail": magnitude=float(row["Size"])/100
        if hazard=="wind":
            try: magnitude=float(row["Speed"])
            except ValueError: magnitude=None
        result.append(dict(valid_time=dt.isoformat(),lat=lat,lon=lon,hazard=hazard,magnitude=magnitude))
    return result

def collect(day,out):
    out.mkdir(parents=True,exist_ok=True)
    manifest=[]
    reports=[]
    for hazard,suffix in [("tor","torn"),("hail","hail"),("wind","wind")]:
        url=f"https://www.spc.noaa.gov/climo/reports/{day:%y%m%d}_rpts_filtered_{suffix}.csv"
        try:
            with urllib.request.urlopen(url,timeout=45) as r: raw=r.read()
            rows=parse(raw,day,hazard)
            (out/f"{suffix}.csv").write_bytes(raw)
            reports.extend(rows)
            manifest.append(dict(url=url,status="parsed",count=len(rows),sha256=hashlib.sha256(raw).hexdigest()))
        except Exception as e:
            manifest.append(dict(url=url,status="error",error=str(e)))
    (out/"reports.json").write_text(json.dumps(reports,indent=2))
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print(json.dumps(manifest,indent=2))
    return manifest

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("day",type=date.fromisoformat)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    collect(a.day,a.output)
