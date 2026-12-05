"""Audit additional predictors on real, same-cycle forecasts; no model fitting."""
import argparse,json
from datetime import datetime
from pathlib import Path
import numpy as np
from feature_schema import keys
from physical_features import key
from flow_features import upstream,spatial_plan,same_cycle_tendency
from infer_engineering import validate_input,digest

TEMPORAL_FIELDS=[key(v,l) for v,l in (("CAPE","surface"),("CAPE","90-0 mb above ground"),("CIN","90-0 mb above ground"),("DPT","2 m above ground"),("HLCY","3000-0 m above ground"),("TMP","2 m above ground"),("UGRD","700 mb"),("VGRD","700 mb"))]

def metrics(a):
    if np.isinf(a).any(): raise ValueError("Infinite feature")
    v=a[np.isfinite(a)]
    if not v.size: raise ValueError("All values missing")
    return dict(finite=int(v.size),missing=int(a.size-v.size),min=float(v.min()),max=float(v.max()),mean=float(v.mean()),p01=float(np.quantile(v,.01)),p99=float(np.quantile(v,.99)))

def load(root,init,lead):
    p=root/"predictors.npz";g=root/"grid.npz"
    with np.load(p,allow_pickle=False) as s,np.load(g,allow_pickle=False) as grid:
        x=s["X"];fields=json.loads(str(s["fields"]));lat=grid["lat"];lon=grid["lon"]
        names=validate_input(x,fields,lat,lon,init,lead)
        return dict(x=x,names=names,lat=lat,lon=lon,hashes={"predictors":digest(p),"grid":digest(g)})

def run(root,init,lead,out):
    if lead<4: raise ValueError("Require F04 or later for 3h tendency without F00")
    data={h:load(root/f"f{h:02d}",init,h) for h in (lead-3,lead-1,lead)}
    current=data[lead];lat,lon=current["lat"],current["lon"]
    for d in data.values():
        if not np.array_equal(lat,d["lat"]) or not np.array_equal(lon,d["lon"]): raise ValueError("Coordinate mismatch")
    def field(d,k): return d["x"][d["names"].index(k)]
    spatial=spatial_plan(current["names"])
    if len(spatial)!=12: raise ValueError("Expected 12 upstream fields")
    values={};metadata={}
    for spec in spatial:
        a=upstream(field(current,spec["field"]),field(current,spec["u"]),field(current,spec["v"]),spec["distance_km"])
        values[spec["name"]]=a;metadata[spec["name"]]=dict(kind="700mb_flow_proxy",**metrics(a))
    common=set.intersection(*(set(d["names"]) for d in data.values()))
    missing=sorted(set(TEMPORAL_FIELDS)-common)
    if missing: raise ValueError("Required instantaneous means absent: "+str(missing))
    for k in TEMPORAL_FIELDS:
        for hours in (1,3):
            a=same_cycle_tendency(field(data[lead-hours],k),field(current,k),init,init,lead-hours,lead)
            name=f"{k}|tendency_{hours}h_per_hour"
            values[name]=a.astype(np.float32);metadata[name]=dict(kind="same_cycle_tendency",**metrics(a))
    # Shear-vector magnitude derived consistently at each valid hour.
    from derived_features import bulk_shear
    shear_fields=[key(v,f"{p} mb") for p in (850,500) for v in ("UGRD","VGRD")]
    if not set(shear_fields)<=common: raise ValueError("Missing shear winds")
    shear={h:bulk_shear(*(field(d,k) for k in shear_fields)) for h,d in data.items()}
    for hours in (1,3):
        name=f"shear_850_500_m_s|tendency_{hours}h_per_hour"
        a=same_cycle_tendency(shear[lead-hours],shear[lead],init,init,lead-hours,lead)
        values[name]=a.astype(np.float32);metadata[name]=dict(kind="pressure_layer_shear_tendency",**metrics(a))
    out.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(out/"features.npz",X=np.stack(list(values.values())),names=np.array(list(values)),lat=lat,lon=lon,init=init.isoformat(),lead=lead)
    report=dict(init=init.isoformat(),lead=lead,source_leads=sorted(data),input_hashes={str(h):d["hashes"] for h,d in data.items()},feature_count=len(values),features=metadata,warning="Engineering feature audit only; 700 mb flow is not storm motion, pressure layer shear is not AGL shear, no calibrated forecast.")
    (out/"manifest.json").write_text(json.dumps(report,indent=2))
    print("Flow audit:",json.dumps(report),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("init");p.add_argument("lead",type=int);p.add_argument("output",type=Path)
    a=p.parse_args();run(a.root,datetime.fromisoformat(a.init),a.lead,a.output)
