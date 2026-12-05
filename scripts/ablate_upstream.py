"""Paired upstream-only feature ablation within the existing training window.

Calendar-block development validation, not independent operational verification.
No October calibration or November verification samples enter this experiment.
"""
import argparse,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
import numpy as np
from train_lead_hybrid import inventory,support
from train_expanded import HAZARDS
from feature_schema import align
from physical_features import build_plan,apply
from flow_features import spatial_plan,upstream

BLOCKS=(("2026-08-13","2026-08-28"),("2026-08-28","2026-09-12"),("2026-09-12","2026-09-29"))
ACTIVE=(0,2,3,4,5)
def partitions(rows,fold):
    lo,hi=[datetime.fromisoformat(s).replace(tzinfo=timezone.utc) for s in BLOCKS[fold]]
    train=[];dev=[];buffer=[]
    for r in rows:
        end=datetime.fromisoformat(r["end"])
        if lo<=end<hi: dev.append(r)
        elif lo-timedelta(days=2)<=end<hi+timedelta(days=2): buffer.append(r)
        else: train.append(r)
    return train,dev,buffer

def matrix(s,row,schema,physical,flow):
    x=align(s["X"],json.loads(str(s["fields"])),schema)
    z=apply(x,schema,physical)
    idx={k:i for i,k in enumerate(schema)}
    a=[upstream(x[idx[p["field"]]],x[idx[p["u"]]],x[idx[p["v"]]],p["distance_km"]) for p in flow]
    extra=np.stack(a)
    result=np.concatenate([x,z,np.full((1,*x.shape[1:]),row["lead"],dtype=np.float32),extra])
    if np.isinf(result).any(): raise ValueError("Infinite feature")
    return result.reshape(result.shape[0],-1).T

def run(rows,fold,out):
    import lightgbm as lgb
    from sklearn.metrics import average_precision_score,roc_auc_score
    tr,dv,buf=partitions(rows,fold)
    if not tr or not dv: raise ValueError("Empty fold")
    if {r["end"] for r in tr}&{r["end"] for r in dv}: raise ValueError("Leaked valid times")
    schema=sorted(set.intersection(*(set(r["fields"]) for r in tr)))
    if any(not set(schema)<=set(r["fields"]) for r in dv): raise ValueError("Missing development predictors")
    physical=build_plan(schema);flow=spatial_plan(schema)
    if len(flow)!=12: raise ValueError("Incomplete upstream feature plan")
    n=len(schema)+len(physical)+1
    rng=np.random.default_rng(42)
    support_info={HAZARDS[h]:dict(train=support(tr,h),development=support(dv,h)) for h in ACTIVE}
    active=[h for h in ACTIVE if support(tr,h)["positive_days"]>=3 and support(dv,h)["positive_hours"]>=1]
    report=dict(fold=fold,block=BLOCKS[fold],buffer_hours=48,train_samples=len(tr),development_samples=len(dv),buffer_samples=len(buf),baseline_features=n,expanded_features=n+len(flow),support=support_info,results={},warning="Paired engineering development comparison on observation-enriched data; correlated samples; not operational skill or calibration.")
    xs={h:[] for h in active};ys={h:[] for h in active}
    for r in tr if active else []:
        with np.load(r["path"],allow_pickle=False) as s:
            x=matrix(s,r,schema,physical,flow)
            y=s["y"].reshape(6,-1);v=s["provisional_valid"].reshape(6,-1)
            for h in active:
                pos=np.flatnonzero(v[h]&(y[h]==1));neg=np.flatnonzero(v[h]&(y[h]==0))
                neg=rng.choice(neg,min(1000,len(neg)),replace=False)
                ids=np.concatenate([pos,neg])
                xs[h].append(np.ascontiguousarray(x[ids]));ys[h].append(y[h,ids])
    models={}
    for h in ACTIVE:
        if h not in active:
            report["results"][HAZARDS[h]]={"status":"skipped_sparse_support"}
            continue
        x=np.concatenate(xs.pop(h));y=np.concatenate(ys.pop(h))
        if len(np.unique(y))!=2: raise ValueError("Single training class")
        for kind,k in (("baseline",n),("upstream",n+len(flow))):
            model=lgb.LGBMClassifier(n_estimators=100,num_leaves=15,min_child_samples=30,learning_rate=.05,random_state=42,n_jobs=2,verbosity=-1)
            model.fit(np.ascontiguousarray(x[:,:k]),y)
            models[h,kind]=model.booster_
        del x,y
    truth={h:[] for h in active};pred={k:[] for k in models}
    for r in dv if active else []:
        with np.load(r["path"],allow_pickle=False) as s:
            x=matrix(s,r,schema,physical,flow)
            y=s["y"].reshape(6,-1);v=s["provisional_valid"].reshape(6,-1)
            for h in active:
                truth[h].append(y[h,v[h]])
                for kind,k in (("baseline",n),("upstream",n+len(flow))):
                    a=models[h,kind].predict(np.ascontiguousarray(x[v[h],:k]),num_threads=2).astype(np.float32)
                    if not np.isfinite(a).all(): raise ValueError("Nonfinite score")
                    pred[h,kind].append(a)
    for h in active:
        y=np.concatenate(truth[h])
        if len(np.unique(y))!=2: raise ValueError("Single development class")
        r=dict(status="exploratory",cells=len(y),prevalence=float(y.mean()))
        for kind in ("baseline","upstream"):
            p=np.concatenate(pred[h,kind])
            r[kind]=dict(average_precision=float(average_precision_score(y,p)),roc_auc=float(roc_auc_score(y,p)))
        r["delta_average_precision"]=r["upstream"]["average_precision"]-r["baseline"]["average_precision"]
        gain=models[h,"upstream"].feature_importance(importance_type="gain")
        r["upstream_gain_fraction"]=float(gain[n:].sum()/gain.sum()) if gain.sum()>0 else 0.
        report["results"][HAZARDS[h]]=r
    out.mkdir(parents=True,exist_ok=True)
    (out/"report.json").write_text(json.dumps(report,indent=2))
    print("Ablation report:",json.dumps(report),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--representative",type=Path,nargs="+",required=True);p.add_argument("--enriched",type=Path,required=True);p.add_argument("--fold",type=int,choices=(0,1,2),required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();rows,_=inventory([("representative",r) for r in a.representative]+[("enriched",a.enriched)])
    if len(rows)!=59: raise ValueError("Expected frozen 59-sample training inventory")
    run(rows,a.fold,a.output)
