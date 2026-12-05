"""Label-free engineering inference from frozen hybrid models.

Outputs are uncalibrated classifier scores, never severe weather probabilities.
No observation retrieval, calibration, model selection, or operational dissemination.
"""
import argparse,hashlib,json,re
from datetime import datetime,timedelta
from pathlib import Path
import numpy as np
from feature_schema import keys,align
from physical_features import apply

HAZARDS=("tor","hail","sig_hail","wind","sig_wind")

def lead_group(lead):
    if not 1<=lead<=36: raise ValueError("Supported leads are F01–F36")
    return f"lead{(lead-1)//12+1}"

def digest(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def validate_input(x,fields,lat,lon,init,lead):
    if init.utcoffset()!=timedelta(0) or init.hour not in (0,6,12,18) or init.minute or init.second or init.microsecond:
        raise ValueError("Expected exact UTC REFS initialization")
    lead_group(lead)
    names=keys(fields)
    if lat.shape!=(211,358) or lon.shape!=lat.shape or not np.isfinite(lat).all() or not np.isfinite(lon).all():
        raise ValueError("Invalid grid")
    if np.any(abs(lat)>90) or np.any(abs(lon)>180): raise ValueError("Invalid coordinates")
    if x.shape!=(len(names),*lat.shape) or not np.isfinite(x).all() or np.max(np.abs(x))>1e20: raise ValueError("Invalid native predictors")
    for f in fields:
        d=re.search(r":d=(\d{10}):",f["inventory"])
        s=re.search(r"\.t(\d{2})z\.(?:mean|prob)\.f(\d+)\.",f["source"])
        if not d or d[1]!=init.strftime("%Y%m%d%H") or not s or int(s[1])!=init.hour or int(s[2])!=lead:
            raise ValueError("GRIB initialization or lead mismatch")
    return names

def feature_matrix(x,fields,meta,lead):
    schema=meta["schema"];plan=meta["physical_plan"]
    missing=sorted(set(schema)-set(keys(fields)))
    if missing: raise ValueError("Missing required predictor(s): "+json.dumps(missing))
    a=align(x,fields,schema)
    b=apply(a,schema,plan)
    z=np.concatenate([a,b,np.full((1,*a.shape[1:]),lead,dtype=np.float32)])
    if z.shape[0]!=meta["features"] or np.isinf(z).any(): raise ValueError("Feature contract mismatch")
    return z.reshape(z.shape[0],-1).T

def run(models,predictors,grid,init,lead,out):
    import lightgbm as lgb
    manifest=json.loads((models/"manifest.json").read_text())
    end=init+timedelta(hours=lead)
    out.mkdir(parents=True,exist_ok=True)
    with np.load(predictors,allow_pickle=False) as p,np.load(grid,allow_pickle=False) as g:
        x=p["X"];fields=json.loads(str(p["fields"]));lat=g["lat"];lon=g["lon"]
        validate_input(x,fields,lat,lon,init,lead)
        scores=dict(lat=lat,lon=lon,init=init.isoformat(),lead=lead,valid_end=end.isoformat())
        report=dict(warning="UNCALIBRATED ENGINEERING SCORES — NOT OPERATIONAL FORECASTS",init=init.isoformat(),lead=lead,valid_end=end.isoformat(),model_manifest_sha256=digest(models/"manifest.json"),predictors_sha256=digest(predictors),grid_sha256=digest(grid),groups={})
        for group in ("pooled",lead_group(lead)):
            meta=manifest["groups"][group]
            matrix=feature_matrix(x,fields,meta,lead)
            detail=dict(features=matrix.shape[1],hazards={})
            for h in HAZARDS:
                status=meta["results"][h]["status"]
                if status!="trained_engineering_only": raise ValueError(f"Unavailable required model {group}/{h}: {status}")
                path=models/f"{group}-{h}.txt"
                model=lgb.Booster(model_file=str(path))
                if model.num_feature()!=matrix.shape[1]: raise ValueError("Model feature count mismatch")
                pred=model.predict(matrix,num_threads=2).astype(np.float32)
                if not np.isfinite(pred).all() or np.any((pred<0)|(pred>1)): raise ValueError("Invalid classifier scores")
                a=pred.reshape(lat.shape);scores[f"{group}_{h}"]=a
                detail["hazards"][h]=dict(min=float(a.min()),max=float(a.max()),mean=float(a.mean()),sha256=digest(path))
            detail["nesting_diagnostics"]={h:int(np.count_nonzero(scores[f"{group}_sig_{h}"]>scores[f"{group}_{h}"])) for h in ("hail","wind")}
            report["groups"][group]=detail
        np.savez_compressed(out/"scores.npz",**scores)
    (out/"manifest.json").write_text(json.dumps(report,indent=2))
    print("Inference:",json.dumps(report),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("models",type=Path);p.add_argument("predictors",type=Path);p.add_argument("grid",type=Path);p.add_argument("init");p.add_argument("lead",type=int);p.add_argument("output",type=Path)
    a=p.parse_args();run(a.models,a.predictors,a.grid,datetime.fromisoformat(a.init),a.lead,a.output)
