"""Bounded pilot selection with report-day diversity and verified paired leads."""
import argparse,json,random
from pathlib import Path
from datetime import datetime,timedelta,date
from operational_inventory import scan_day

def select(rows,limit=50):
    rng=random.Random(42)
    cache={}
    chosen=[]
    used=set()
    per_day={}
    def add(h,kind):
        t=datetime.fromisoformat(h["end"])
        if t in used or per_day.get(h["report_day"],0)>=2: return False
        init=(t-timedelta(hours=12))
        init=init.replace(hour=init.hour//6*6)
        lead=int((t-init).total_seconds()/3600)
        day=init.date()
        if day not in cache: cache[day]=scan_day(day)
        if lead not in cache[day].get("cycles",{}).get(f"{init.hour:02d}",{}).get("paired",[]): return False
        chosen.append(dict(h,init=init.isoformat(),lead=lead,kind=kind))
        used.add(t);per_day[h["report_day"]]=per_day.get(h["report_day"],0)+1
        return True
    active=[dict(h,report_day=r["day"]) for r in rows if r["status"]=="parsed" for h in r["hours"]]
    for key in ("tor","sig_hail","sig_wind","hail","wind"):
        count=0
        for h in sorted(active,key=lambda x:x[key],reverse=True):
            if h[key]<=0 or count>=6 or len(chosen)>=limit: break
            count+=int(add(h,key))
    quiet=[]
    for r in rows:
        if r["status"]!="parsed": continue
        seen={datetime.fromisoformat(h["end"]) for h in r["hours"]}
        start=datetime.fromisoformat(r["day"]+"T12:00:00+00:00")
        for n in range(1,25):
            t=start+timedelta(hours=n)
            if t not in seen: quiet.append(dict(end=t.isoformat(),report_day=r["day"]))
    rng.shuffle(quiet)
    for h in quiet:
        if len(chosen)>=limit: break
        add(h,"no_reports")
    return chosen

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("inventory",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    cases=select(json.loads(a.inventory.read_text()))
    a.output.write_text(json.dumps(cases,indent=2))
    print("Selected",len(cases),"cases across",len({x["report_day"] for x in cases}),"report days")
    print(json.dumps(cases))
