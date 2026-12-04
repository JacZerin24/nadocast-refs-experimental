"""Deterministic features from exact instantaneous ensemble-mean metadata.

Derived fields are functions of ensemble means, not means of member-level derived
fields. Pressure-level shear is not AGL bulk shear. Grid-relative wind components
are consistent on the existing Lambert grid.
"""
import numpy as np
from derived_features import lapse_rate,bulk_shear,mixing_ratio,gradient
from feature_engine import neighborhood_mean,disk
from scipy.ndimage import maximum_filter

def key(var,level):
    return f"mean:{var}:{level}:instant fcst:wt ens mean"

def build_plan(schema):
    available=set(schema);plan=[]
    def add(name,op,inputs,arg=None):
        if set(inputs)<=available: plan.append(dict(name=name,op=op,inputs=inputs,arg=arg))
    for lower,upper in ((925,850),(850,700),(700,500),(850,500)):
        l=f"{lower} mb";u=f"{upper} mb"
        add(f"lapse_{lower}_{upper}_K_km","lapse",[key("TMP",l),key("TMP",u),key("HGT",l),key("HGT",u)])
        add(f"shear_{lower}_{upper}_m_s","shear",[key("UGRD",l),key("VGRD",l),key("UGRD",u),key("VGRD",u)])
    for p in (925,850,700,500):
        level=f"{p} mb"
        add(f"mixing_ratio_{p}_g_kg","mix",[key("DPT",level)],p)
    selected=[key("CAPE","surface"),key("CAPE","90-0 mb above ground"),key("CIN","90-0 mb above ground"),key("HLCY","3000-0 m above ground"),key("DPT","2 m above ground"),key("TMP","2 m above ground"),key("HGT","500 mb")]
    for k in selected:
        for mi in (25,50,100):
            for op in ("mean","max","std"):
                add(f"{k}|{op}_{mi}mi",op,[k],mi*1.609344)
        for axis in (0,1): add(f"{k}|grid_gradient_{axis}","gradient",[k],axis)
    return plan

def apply(x,schema,plan):
    idx={k:i for i,k in enumerate(schema)}
    values=[]
    for p in plan:
        a=[x[idx[k]] for k in p["inputs"]];op=p["op"];arg=p["arg"]
        if op=="lapse": v=lapse_rate(*a)
        elif op=="shear": v=bulk_shear(*a)
        elif op=="mix": v=mixing_ratio(a[0],arg)
        elif op=="mean": v=neighborhood_mean(a[0],arg)
        elif op=="max":
            v=maximum_filter(np.where(np.isfinite(a[0]),a[0],-np.inf),footprint=disk(arg).astype(bool),mode="constant",cval=-np.inf)
            v=np.where(np.isfinite(v),v,np.nan)
        elif op=="std":
            mean=neighborhood_mean(a[0],arg)
            v=np.sqrt(np.maximum(0,neighborhood_mean(a[0]**2,arg)-mean**2))
        elif op=="gradient": v=gradient(a[0])[arg]
        else: raise ValueError(op)
        v=np.asarray(v,dtype=np.float32)
        if np.isinf(v).any(): raise ValueError("Infinite derived field "+p["name"])
        values.append(v)
    return np.stack(values) if values else np.empty((0,*x.shape[1:]),dtype=np.float32)
