"""Grid-relative flow sampling and same-cycle temporal differences.

Use a pressure-level steering-flow proxy, not a diagnosed storm motion.
No new features are fed into previously frozen models.
"""
import numpy as np
from scipy.ndimage import map_coordinates
from feature_schema import keys
from physical_features import key

def upstream(field,u,v,distance_km,spacing_km=15,min_speed=1):
    f,u,v=(np.asarray(a,dtype=np.float32) for a in (field,u,v))
    if f.ndim!=2 or u.shape!=f.shape or v.shape!=f.shape or distance_km<=0 or spacing_km<=0: raise ValueError("Invalid upstream inputs")
    speed=np.hypot(u,v);good=np.isfinite(speed)&(speed>=min_speed)
    y,x=np.indices(f.shape,dtype=np.float32)
    dx=np.divide(u,speed,out=np.zeros_like(u),where=good)*distance_km/spacing_km
    dy=np.divide(v,speed,out=np.zeros_like(v),where=good)*distance_km/spacing_km
    result=map_coordinates(f,[y-dy,x-dx],order=1,mode="constant",cval=np.nan,prefilter=False)
    return np.where(good,result,np.nan)

def same_cycle_tendency(previous,current,previous_init,current_init,previous_lead,current_lead):
    if previous_init!=current_init or current_lead<=previous_lead: raise ValueError("Require ordered hours from the same cycle")
    a,b=np.asarray(previous),np.asarray(current)
    if a.shape!=b.shape: raise ValueError("Mismatched grids")
    return (b-a)/(current_lead-previous_lead)

def spatial_plan(schema):
    required=[key("UGRD","700 mb"),key("VGRD","700 mb")]
    if not set(required)<=set(schema): return []
    return [dict(field=f,u=required[0],v=required[1],distance_km=mi*1.609344,name=f"{f}|700mb_flow_upstream_{mi}mi") for f in (key("CAPE","90-0 mb above ground"),key("CIN","90-0 mb above ground"),key("DPT","2 m above ground"),key("HLCY","3000-0 m above ground")) if f in schema for mi in (25,50,100)]
