"""Audit nested report-independent samples without using observations to select cases."""
import argparse,json,re
from collections import defaultdict
from datetime import datetime,timedelta
from pathlib import Path
import numpy as np
from feature_schema import keys
from representative_sampling import split

HAZARDS=("tor","sig_tor","hail","sig_hail","wind","sig_wind")

def prefix_plan(rows,n):
    if len(rows)!=250 or len({r["id"] for r in rows})!=250:
        raise ValueError("Expected fixed 250-case plan")
    groups=defaultdict(list)
    for r in sorted(rows,key=lambda r:r["id"]):
        init=datetime.fromisoformat(r["init"])
        end=datetime.fromisoformat(r["end"])
        if end!=init+timedelta(hours=r["lead"]) or r["split"]!=split(end) or r["lead_bin"]!=(r["lead"]-1)//12+1:
            raise ValueError("Invalid plan metadata")
        groups[(r["split"],r["lead_bin"])].append(r)
    if len(groups)!=9 or any(len(g)<n for g in groups.values()):
        raise ValueError("Unexpected strata")
    return [dict(r,inclusion=r["pilot_inclusion"]*n/3) for g in groups.values() for r in g[:n]]

def audit(plan,paths):
    expected={(r["init"],r["lead"]):r for r in plan}
    if len(expected)!=len(plan): raise ValueError("Duplicate forecast in plan")
    seen=set();rows=[];reference=None;valid_times=defaultdict(list)
    for path in paths:
        with np.load(path,allow_pickle=False) as s:
            key=(str(s["init"]),int(s["lead"]))
            if key not in expected or key in seen: raise ValueError("Unexpected or duplicate sample "+str(path))
            r=expected[key];seen.add(key)
            if str(s["valid_end"])!=r["end"]: raise ValueError("Valid time mismatch")
            init=datetime.fromisoformat(key[0]);lead=key[1]
            fields=json.loads(str(s["fields"]));names=keys(fields)
            for f in fields:
                m=re.search(r":d=(\d{10}):",f["inventory"])
                q=re.search(r"\.t(\d{2})z\.(?:mean|prob)\.f(\d+)\.",f["source"])
                if not m or m[1]!=init.strftime("%Y%m%d%H") or not q or int(q[1])!=init.hour or int(q[2])!=lead:
                    raise ValueError("Predictor provenance mismatch")
            lat,lon=s["lat"],s["lon"]
            if lat.shape!=(211,358) or lon.shape!=lat.shape or not np.isfinite(lat).all() or not np.isfinite(lon).all(): raise ValueError("Invalid coordinates")
            if reference is None: reference=(lat,lon)
            if not all(np.allclose(a,b,rtol=0,atol=1e-5) for a,b in zip((lat,lon),reference)): raise ValueError("Grid mismatch")
            x,y,v,f=s["X"],s["y"],s["provisional_valid"],s["finalized_valid"]
            if x.shape!=(len(names),*lat.shape) or not np.isfinite(x).all() or np.max(np.abs(x))>1e20: raise ValueError("Invalid predictors")
            if tuple(s["hazards"])!=HAZARDS or y.shape!=(6,*lat.shape) or v.shape!=y.shape or f.shape!=y.shape or v.dtype!=bool or f.dtype!=bool or not np.isin(y,[0,1]).all(): raise ValueError("Invalid labels")
            if f.any() or np.any(y[1]>y[0]) or np.any(y[3]>y[2]) or np.any(y[5]>y[4]): raise ValueError("Label nesting or finalized mask violation")
            positive=(y.astype(bool)&v).sum(axis=(1,2)).tolist()
            valid_times[r["end"]].append(r["id"])
            rows.append(dict(r,fields=names,positive=positive,valid=v.sum(axis=(1,2)).tolist()))
    if seen!=set(expected): raise ValueError("Missing planned forecast samples")
    return rows,valid_times

def summarize(rows,valid_times):
    result={}
    for part in ("train","calibration","verification"):
        rr=[r for r in rows if r["split"]==part]
        weight=np.array([1/r["inclusion"] for r in rr])[:,None]
        pos=np.array([r["positive"] for r in rr]);valid=np.array([r["valid"] for r in rr])
        result[part]=dict(samples=len(rr),distinct_valid_hours=len({r["end"] for r in rr}),positives=dict(zip(HAZARDS,pos.sum(axis=0).tolist())),positive_hours={h:len({r["end"] for r in rr if r["positive"][i]>0}) for i,h in enumerate(HAZARDS)},weighted_report_prevalence=dict(zip(HAZARDS,((pos*weight).sum(axis=0)/(valid*weight).sum(axis=0)).tolist())))
    schemas={}
    for b in (1,2,3):
        train=[set(r["fields"]) for r in rows if r["split"]=="train" and r["lead_bin"]==b]
        schema=sorted(set.intersection(*train))
        if not schema: raise ValueError("Empty training schema")
        schemas[str(b)]=schema
    return dict(partitions=result,training_schema_counts={b:len(s) for b,s in schemas.items()},schemas=schemas,repeated_valid_hours={t:ids for t,ids in valid_times.items() if len(ids)>1},warning="Preliminary report labels; conditional on archive availability. No model tuning or skill claims.")

def main():
    p=argparse.ArgumentParser();p.add_argument("plan",type=Path);p.add_argument("input",type=Path,nargs="+");p.add_argument("--per-stratum",type=int,choices=(3,6),required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    plan=prefix_plan(json.loads(a.plan.read_text()),a.per_stratum)
    rows,times=audit(plan,sorted(p for root in a.input for p in root.rglob("training.npz")))
    result=summarize(rows,times)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"audit.json").write_text(json.dumps(rows,indent=2))
    (a.output/"summary.json").write_text(json.dumps(result,indent=2))
    print("Representative audit:",json.dumps({k:v for k,v in result.items() if k!="schemas"}),flush=True)
if __name__=="__main__": main()
