"""Pair one operational REFS hour with preliminary SPC targets."""
import argparse,json
from pathlib import Path
from datetime import datetime,timedelta,timezone
import numpy as np
from preliminary_spc import collect
from label_events import labels,xyz,HAZARDS,RADIUS_KM,EARTH_KM,utc
from scipy.spatial import cKDTree

def build(predictors,grid,init,lead,out):
    end=init+timedelta(hours=lead)
    day=(end-timedelta(hours=1,minutes=720)).date()
    manifest=collect(day,out.parent/"observations")
    if any(m["status"]!="parsed" for m in manifest):
        raise RuntimeError("Incomplete preliminary report retrieval")
    reports=json.loads((out.parent/"observations/reports.json").read_text())
    # Unknown wind magnitude is not a confirmed threshold exceedance.
    known=[r for r in reports if r["magnitude"] is not None]
    with np.load(grid) as g,np.load(predictors) as p:
        lat,lon=g["lat"],g["lon"]
        X=p["X"]
        if X.shape[1:]!=lat.shape or lat.shape!=lon.shape: raise ValueError("Grid mismatch")
        y=labels(lat,lon,known,end)
        valid=np.ones(y.shape,dtype=bool)
        tree=cKDTree(xyz(lat.ravel(),lon.ravel()))
        chord=2*np.sin(RADIUS_KM/(2*EARTH_KM))
        for r in reports:
            if not end-timedelta(hours=1)<=utc(r["valid_time"])<end: continue
            affected=["sig_tor"] if r["hazard"]=="tor" else ["wind","sig_wind"] if r["hazard"]=="wind" and r["magnitude"] is None else []
            ids=tree.query_ball_point(xyz(r["lat"],r["lon"]),chord)
            for h in affected:
                i=HAZARDS.index(h)
                valid[i].flat[ids]=y[i].flat[ids]>0
        # Preliminary absence is not independently verified observation coverage.
        # Keep provisional masks separate from finalized training eligibility.
        np.savez_compressed(out,X=X,y=y,provisional_valid=valid,finalized_valid=np.zeros_like(valid),fields=p["fields"],lat=lat,lon=lon,hazards=HAZARDS,init=init.isoformat(),lead=lead,valid_end=end.isoformat(),source="SPC preliminary")
        print("Sample",end.isoformat(),"positive cells",dict(zip(HAZARDS,y.sum(axis=(1,2)).tolist())),"provisional only")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("predictors",type=Path)
    p.add_argument("grid",type=Path)
    p.add_argument("init")
    p.add_argument("lead",type=int)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    build(a.predictors,a.grid,utc(a.init),a.lead,a.output)
