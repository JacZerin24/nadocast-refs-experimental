"""Select matched-valid-hour training forecasts to fill lead-bin gaps."""
import argparse,json
from datetime import datetime,timedelta
from pathlib import Path
from representative_sampling import split

HAZARDS=("tor","sig_tor","hail","sig_hail","wind","sig_wind")

def select(manifest,archive):
    rows=manifest["training_samples"]
    existing={(r["init"],r["lead"]) for r in rows}
    available={r["date"]:r["cycles"] for r in archive if "cycles" in r}
    result=[]
    for b,limit in ((1,4),(3,8)):
        support={h:{r["end"][:10] for r in rows if r["bin"]==b and r["positive"][h]>0} for h in (0,2,3,4,5)}
        used_days=set()
        pool=[]
        for r in rows:
            end=datetime.fromisoformat(r["end"])
            if split(end)!="train" or not any(r["positive"]): continue
            if b==1 and not r["positive"][0]: continue
            for lead in range(12*(b-1)+1,12*b+1):
                init=end-timedelta(hours=lead)
                k=(init.isoformat(),lead)
                if init.minute or init.hour not in (0,6,12,18) or k in existing: continue
                if lead not in available.get(init.date().isoformat(),{}).get(f"{init.hour:02d}",{}).get("paired",[]): continue
                pool.append(dict(init=k[0],lead=lead,end=r["end"],bin=b,positive_reference=r["positive"],reference_init=r["init"],reference_lead=r["lead"]))
        while len([r for r in result if r["bin"]==b])<limit:
            def score(r):
                day=r["end"][:10]
                if day in used_days or (r["init"],r["lead"]) in existing: return -1
                return sum((3 if h==0 else 2 if h in (3,5) else 1)*max(0,5-len(support[h])) for h in support if r["positive_reference"][h]>0 and day not in support[h])
            candidates=sorted(pool,key=lambda r:(-score(r),abs(r["lead"]-(6 if b==1 else 30)),r["end"],r["init"]))
            if not candidates or score(candidates[0])<=0: break
            r=candidates[0];day=r["end"][:10];used_days.add(day);existing.add((r["init"],r["lead"]))
            for h in support:
                if r["positive_reference"][h]>0: support[h].add(day)
            result.append(dict(r,id=len(result)))
    if not result: raise ValueError("No archive-listed gap candidates")
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("manifest",type=Path);p.add_argument("archive",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();rows=select(json.loads(a.manifest.read_text()),json.loads(a.archive.read_text()))
    a.output.write_text(json.dumps(rows,indent=2))
    print("Gap selection:",json.dumps(rows),flush=True)
