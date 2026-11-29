"""Initial spatial feature primitives on the 15 km grid."""
import numpy as np
from scipy.ndimage import convolve

def disk(radius_km,spacing_km=15):
    n=int(np.ceil(radius_km/spacing_km))
    y,x=np.mgrid[-n:n+1,-n:n+1]
    return ((x*x+y*y)*spacing_km**2<=radius_km**2).astype(np.float32)

def neighborhood_mean(field,radius_km,spacing_km=15):
    field=np.asarray(field,dtype=np.float32)
    if field.ndim!=2: raise ValueError("Expected 2D field")
    kernel=disk(radius_km,spacing_km)
    valid=np.isfinite(field)
    numerator=convolve(np.where(valid,field,0),kernel,mode="constant",cval=0)
    denominator=convolve(valid.astype(np.float32),kernel,mode="constant",cval=0)
    return np.divide(numerator,denominator,out=np.full_like(numerator,np.nan),where=denominator>0)

def spatial_features(field):
    result={"raw":field}
    for miles in (25,50,100):
        result[f"mean_{miles}mi"]=neighborhood_mean(field,miles*1.609344)
    return result
