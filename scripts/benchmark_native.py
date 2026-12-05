"""Compare fixed native REFS proxy scores against existing paired-fold results.

No fitting or threshold selection, no calibration/verification-period data.
Native ensemble exceedance fields are proxies, not probabilities of report labels.
"""
import argparse,json
from pathlib import Path
import numpy as np
from ablate_upstream import partitions,ACTIVE
from train_lead_hybrid import inventory,support
from train_expanded import HAZARDS
from feature_schema import keys
from physical_features import key

# Declared before looking at development metrics. No fallback substitutions.
UH="prob:MXUPHL:5000-2000 m above ground:instant fcst:prob >25:prob fcst 0/14:Neighborhood Probability"
SRH="prob:HLCY:3000-0 m above ground:instant fcst:prob >200:prob fcst 0/14"
WIND="prob:WIND:10 m above ground:instant fcst:prob >20.6:prob fcst 0/14:Neighborhood Probability"
PROXIES={
    "tor":{"uh25_neighborhood":UH,"srh200":SRH,"mean_srh":key("HLCY","3000-0 m above ground")},
    "hail":{"uh25_neighborhood":UH,"mean_mlcape":key("CAPE","90-0 mb above ground")},
    "sig_hail":{"uh25_neighborhood":UH,"mean_mlcape":key("CAPE","90-0 mb above ground")},
    "wind":{"wind20p6_neighborhood":WIND,"mean_10m_wind":key("WIND","10 m above ground")},
    "sig_wind":{"wind20p6_neighborhood":WIND,"mean_10m_wind":key("WIND","10 m above ground")},
}

def compare(y,score):
    from sklearn.metrics import average_precision_score,roc_auc_score
    if y.shape!=score.shape or not np.isfinite(score).all() or len(np.unique(y))!=2: raise ValueError("Invalid paired scores/labels")
    return dict(average_precision=float(average_precision_score(y,score)),roc_auc=float(roc_auc_score(y,score)))

def run(rows,reports,out):
    results=[]
    for fold in range(3):
        tr,dv,buf=partitions(rows,fold)
        ref=reports[fold]
        if ref["fold"]!=fold or (len(tr),len(dv),len(buf))!=(ref["train_samples"],ref["development_samples"],ref["buffer_samples"]):
            raise ValueError("Development fold mismatch")
        if any(ref["support"][HAZARDS[h]]!=dict(train=support(tr,h),development=support(dv,h)) for h in ACTIVE): raise ValueError("Development support mismatch")
        active=[h for h in ACTIVE if ref["results"][HAZARDS[h]]["status"]=="exploratory"]
        common=set.intersection(*(set(r["fields"]) for r in dv))
        available={h:{n:k for n,k in PROXIES[HAZARDS[h]].items() if k in common} for h in active}
        truth={h:[] for h in active};pred={(h,n):[] for h in active for n in available[h]}
        for row in dv:
            with np.load(row["path"],allow_pickle=False) as s:
                names=keys(json.loads(str(s["fields"])));idx={k:i for i,k in enumerate(names)}
                x=s["X"];y=s["y"].reshape(6,-1);v=s["provisional_valid"].reshape(6,-1)
                for h in active:
                    truth[h].append(y[h,v[h]])
                    for n,k in available[h].items():
                        a=x[idx[k]].reshape(-1)[v[h]]
                        if k.startswith("prob:") and (np.any(a<0) or np.any(a>100)): raise ValueError("Invalid native exceedance score")
                        pred[h,n].append(a)
        entries={}
        for h in active:
            haz=HAZARDS[h];y=np.concatenate(truth[h]);base=ref["results"][haz]
            if len(y)!=base["cells"] or not np.isclose(y.mean(),base["prevalence"],rtol=1e-12,atol=1e-15): raise ValueError("Reference mask/prevalence mismatch")
            entry=dict(cells=len(y),prevalence=float(y.mean()),ml_baseline=base["baseline"],ml_upstream=base["upstream"],native={},unavailable={n:k for n,k in PROXIES[haz].items() if n not in available[h]})
            for n,k in available[h].items():
                r=compare(y,np.concatenate(pred[h,n]));r["field"]=k
                r["ml_minus_native_ap"]=base["baseline"]["average_precision"]-r["average_precision"]
                entry["native"][n]=r
            entries[haz]=entry
        results.append(dict(fold=fold,block=ref["block"],results=entries,common_candidate_inventory=sorted(k for k in common if any(":"+v+":" in k for v in ("MXUPHL","HLCY","WIND","GUST","HAIL","REFC","MAXUVV","CAPE")))))
    out.mkdir(parents=True,exist_ok=True)
    report=dict(warning="Report-enriched, previously examined development folds. Native threshold proxies are not directly equivalent to severe-report targets; no calibrated probability or operational skill claims.",folds=results)
    (out/"benchmark.json").write_text(json.dumps(report,indent=2))
    print("Native benchmark:",json.dumps([dict(fold=r["fold"],results=r["results"]) for r in results]),flush=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--representative",type=Path,nargs="+",required=True);p.add_argument("--enriched",type=Path,required=True);p.add_argument("--reports",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();rows,_=inventory([("representative",r) for r in a.representative]+[("enriched",a.enriched)])
    if len(rows)!=59: raise ValueError("Expected same 59 training cases")
    reports={}
    for f in a.reports.rglob("report.json"):
        r=json.loads(f.read_text())
        if r["fold"] in reports: raise ValueError("Duplicate fold report")
        reports[r["fold"]]=r
    if set(reports)!={0,1,2}: raise ValueError("Missing fold report")
    run(rows,reports,a.output)
if __name__=="__main__": main()
