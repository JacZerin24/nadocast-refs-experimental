"""Inventory preliminary observations and select candidate forecast valid hours."""
import argparse,json
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from preliminary_spc import collect
from operational_inventory import scan_day

def inspect(day,out):
    folder=out/day.isoformat()
    manifest=collect(day,folder)
    if any(m["status"]!="parsed" for m in manifest):
        return {"day":day.isoformat(),"status":"incomplete","hours":[]}
    reports=json.loads((folder/"reports.json").read_text())
    hours={}
    for r in reports:
        t=datetime.fromisoformat(r["valid_time"]).replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
        counts=hours.setdefault(t.isoformat(),dict(tor=0,hail=0,sig_hail=0,wind=0,sig_wind=0,unknown_wind=0))
        h,m=r["hazard"],r["magnitude"]
        if h=="tor": counts["tor"]+=1
        elif h=="hail":
            counts["hail"]+=int(m>=1);counts["sig_hail"]+=int(m>=2)
        elif m is None: counts["unknown_wind"]+=1
        else:
            counts["wind"]+=int(m>=50);counts["sig_wind"]+=int(m>=65)
    return {"day":day.isoformat(),"status":"parsed","hours":[dict(end=t,**c) for t,c in sorted(hours.items())]}

def run(start,end,out):
    out.mkdir(parents=True,exist_ok=True)
    days=[start+timedelta(days=i) for i in range((end-start).days+1)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(lambda d:inspect(d,out),days))
    candidates=[]
    for row in rows:
        for h in row["hours"]:
            t=datetime.fromisoformat(h["end"])
            init=t-timedelta(hours=12)
            init=init.replace(hour=init.hour//6*6)
            lead=int((t-init).total_seconds()/3600)
            candidates.append(dict(h,init=init.isoformat(),lead=lead,report_day=row["day"]))
    candidates.sort(key=lambda h:(h["tor"]*5+h["sig_hail"]*3+h["sig_wind"]*3+h["hail"]+h["wind"]),reverse=True)
    # Ranking is only a candidate list, not a balanced training selection.
    (out/"inventory.json").write_text(json.dumps(rows,indent=2))
    (out/"candidates.json").write_text(json.dumps(candidates,indent=2))
    print("Days parsed:",sum(r["status"]=="parsed" for r in rows),"of",len(rows))
    print("Candidate hours:",len(candidates))
    print("Top candidates:",json.dumps(candidates[:20]))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("start",type=date.fromisoformat)
    p.add_argument("end",type=date.fromisoformat)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if not 0<=(a.end-a.start).days<=366: raise ValueError("Invalid range")
    run(a.start,a.end,a.output)
