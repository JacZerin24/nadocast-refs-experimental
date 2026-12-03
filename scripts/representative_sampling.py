"""Report-independent stratified sampling of available operational forecast pairs."""
import argparse,json,random
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from operational_inventory import scan_day

SEED=20261202
WINDOWS={"train":("2026-08-13","2026-09-29"),"calibration":("2026-10-03","2026-10-29"),"verification":("2026-11-03","2026-11-29")}
CYCLES=("00","06","12","18")
def split(end):
    for name,(lo,hi) in WINDOWS.items():
        if lo<=end.date().isoformat()<hi: return name
    return None

def frame(rows):
    groups=defaultdict(list)
    counts={"expected":0,"available":0,"missing":0,"outside_windows":0}
    for row in sorted(rows,key=lambda r:r["date"]):
        if "error" in row: raise RuntimeError("Incomplete listing: "+row["date"])
        for c in CYCLES:
            init=datetime.fromisoformat(row["date"]+"T"+c+":00:00+00:00")
            paired=set(row["cycles"][c]["paired"])
            for lead in range(1,37):
                end=init+timedelta(hours=lead)
                part=split(end)
                if part is None:
                    counts["outside_windows"]+=1;continue
                counts["expected"]+=1
                if lead not in paired:
                    counts["missing"]+=1;continue
                counts["available"]+=1
                bin_id=(lead-1)//12+1
                groups[(part,bin_id)].append(dict(init=init.isoformat(),end=end.isoformat(),lead=lead,split=part,lead_bin=bin_id))
    return groups,counts

def select(groups):
    rng=random.Random(SEED)
    full=[];pilot=[];strata=[]
    for part in ("train","calibration","verification"):
        for b in (1,2,3):
            population=groups[(part,b)]
            n=len(population)
            target=50 if part=="train" else (17 if b<3 else 16)
            if n<target: raise ValueError(f"Insufficient frame {part}/{b}: {n}")
            chosen=rng.sample(population,target)
            strata.append(dict(split=part,lead_bin=b,available=n,full_n=target,pilot_n=3))
            for i,row in enumerate(chosen):
                item=dict(row,id=len(full),full_inclusion=target/n,pilot_inclusion=3/n,in_pilot=i<3)
                full.append(item)
                if i<3: pilot.append(item)
    return full,pilot,strata

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    start=date(2026,8,12);end=date(2026,11,28)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(scan_day,[start+timedelta(days=i) for i in range((end-start).days+1)]))
    (out/"inventory.json").write_text(json.dumps(rows,indent=2))
    groups,counts=frame(rows)
    full,pilot,strata=select(groups)
    assert len(full)==250 and len(pilot)==27
    (out/"full-plan.json").write_text(json.dumps(full,indent=2))
    (out/"pilot-plan.json").write_text(json.dumps(pilot,indent=2))
    manifest=dict(seed=SEED,windows=WINDOWS,frame=counts,strata=strata,warning="Conditional on listed pairs; selection independent of reports. Previous pilot overlaps these dates, so verification is exploratory, not blind.")
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print("Sampling manifest:",json.dumps(manifest))
    print("Selected",len(full),"full plan;",len(pilot),"initial pilot")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);run(p.parse_args().output)
