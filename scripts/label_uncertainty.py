"""Label targets with a separate uncertainty mask."""
import numpy as np
from scipy.spatial import cKDTree
from datetime import timedelta
from label_events import labels,xyz,utc,HAZARDS,RADIUS_KM,EARTH_KM

def masked_labels(lat,lon,reports,end,coverage_confirmed=False):
    reports=list(reports)
    y=labels(lat,lon,reports,end)
    valid=np.full(y.shape,bool(coverage_confirmed),dtype=bool)
    if not coverage_confirmed:
        return y,valid
    tree=cKDTree(xyz(lat.ravel(),lon.ravel()))
    uncertain=np.zeros(lat.size,dtype=bool)
    chord=2*np.sin(RADIUS_KM/(2*EARTH_KM))
    for r in reports:
        if r["hazard"]=="tor" and float(r["magnitude"])==-9 and end-timedelta(hours=1)<=utc(r["valid_time"])<end:
            uncertain[tree.query_ball_point(xyz(float(r["lat"]),float(r["lon"])),chord)]=True
    i=HAZARDS.index("sig_tor")
    valid[i]=~(uncertain.reshape(lat.shape)&(y[i]==0))
    return y,valid
