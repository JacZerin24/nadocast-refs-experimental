"""Training-only engineering comparison: pooled and lead-bin models.

Enriched and random samples are not a known-probability joint sample. Scores
are not calibrated probabilities. Never use calibration/verification inputs.
"""
import argparse,json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np
from feature_schema import keys,align
from physical_features import build_plan,apply
from representative_sampling import split
from train_expanded import HAZARDS
MIN_POSITIVE_DAYS=3 # engineering gate, not a scientific sufficiency criterion

def inventory(roots):
    selected={};counts=defaultdict(int)
    for origin,root in roots:
        for p in sorted(root.rglob("training.npz")):
            with np.load(p,allow_pickle=False) as s:
                init=str(s["init"]);lead=int(s["lead"]);end=str(s["valid_end"])
                if split(datetime.fromisoformat(end))!="train": continue
                k=(init,lead)
                if k in selected:
                    counts["duplicates"]+=1;continue
                if not 1<=lead<=36: continue
                y=s["y"].astype(bool);v=s["provisional_valid"]
                if tuple(s["hazards"])!=HAZARDS or y.shape!=(6,211,358) or v.shape!=y.shape or s["finalized_valid"].any(): raise ValueError("Invalid sample")
                selected[k]=dict(path=str(p),origin=origin,init=init,end=end,lead=lead,bin=(lead-1)//12+1,fields=keys(json.loads(str(s["fields"]))),positive=(y&v).sum(axis=(1,2)).tolist())
                counts[origin]+=1
    return list(selected.values()),dict(counts)

def support(rows,h):
    return dict(positive_cells=sum(r["positive"][h] for r in rows),positive_hours=len({r["end"] for r in rows if r["positive"][h]}),positive_days=len({r["end"][:10] for r in rows if r["positive"][h]}))

def train(rows,out,name):
    import lightgbm as lgb
    if not rows: return {"status":"empty"}
    schema=sorted(set.intersection(*(set(r["fields"]) for r in rows)))
    plan=build_plan(schema)
    rng=np.random.default_rng(42)
    active=[i for i in range(6) if i!=1 and support(rows,i)["positive_days"]>=MIN_POSITIVE_DAYS]
    result={HAZARDS[h]:dict(support(rows,h),status="eligible" if h in active else "skipped_no_finalized_intensity" if h==1 else "skipped_sparse_positive_days") for h in range(6)}
    metadata=dict(group=name,samples=len(rows),native=len(schema),derived=len(plan),features=len(schema)+len(plan)+1,schema=schema,physical_plan=plan,results=result)
    if not active: return metadata
    xs={h:[] for h in active};ys={h:[] for h in active}
    for r in rows:
        with np.load(r["path"],allow_pickle=False) as s:
            x=align(s["X"],json.loads(str(s["fields"])),schema)
            z=apply(x,schema,plan)
            x=np.concatenate([x,z,np.full((1,*x.shape[1:]),r["lead"],dtype=np.float32)]).reshape(len(schema)+len(plan)+1,-1).T
            y=s["y"].reshape(6,-1);v=s["provisional_valid"].reshape(6,-1)
            for h in active:
                pos=np.flatnonzero(v[h]&(y[h]==1));neg=np.flatnonzero(v[h]&(y[h]==0))
                neg=rng.choice(neg,min(1500,len(neg)),replace=False)
                ids=np.concatenate([pos,neg])
                xs[h].append(np.ascontiguousarray(x[ids]));ys[h].append(y[h,ids])
    for h in active:
        x=np.concatenate(xs.pop(h));y=np.concatenate(ys.pop(h))
        if len(np.unique(y))!=2: result[HAZARDS[h]]["status"]="skipped_single_class";continue
        model=lgb.LGBMClassifier(n_estimators=100,num_leaves=15,min_child_samples=30,learning_rate=.05,random_state=42,n_jobs=2,verbosity=-1)
        model.fit(x,y)
        model.booster_.save_model(str(out/f"{name}-{HAZARDS[h]}.txt"))
        result[HAZARDS[h]].update(status="trained_engineering_only",negative_cells=int(len(y)-y.sum()))
        del x,y
    return metadata

def main():
    p=argparse.ArgumentParser();p.add_argument("--representative",type=Path,nargs="+",required=True);p.add_argument("--enriched",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    rows,counts=inventory([("representative",r) for r in a.representative]+[("enriched",a.enriched)])
    if not rows: raise ValueError("No training samples")
    groups={"pooled":rows,**{f"lead{b}":[r for r in rows if r["bin"]==b] for b in (1,2,3)}}
    print("Training support:",json.dumps({k:{"samples":len(v),"hazards":{h:support(v,i) for i,h in enumerate(HAZARDS)}} for k,v in groups.items()}),flush=True)
    result={k:train(v,a.output,k) for k,v in groups.items()}
    (a.output/"manifest.json").write_text(json.dumps(dict(warning="Training-only, uncalibrated engineering models; no skill estimates. Unknown joint sampling weights. Positive days are not independent episodes.",source_counts=counts,groups=result,training_samples=[{k:v for k,v in r.items() if k!="fields"} for r in rows]),indent=2))
    print("Model results:",json.dumps({k:{z:v for z,v in r.items() if z not in ("schema","physical_plan")} for k,r in result.items()}),flush=True)
if __name__=="__main__": main()
