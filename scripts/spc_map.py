"""Projected CONUS map layer, offline with caller-supplied boundary linework.

Coordinates are lon/lat WGS84. Boundary provenance must be supplied by caller.
No live data, no automatic publication, no claim of SPC website parity.
"""
import numpy as np
from scripts.plot_spc_probabilities import draw_probability
from scripts.spc_product_contract import PALETTES,HATCH,MAX_CIG


def render(ax,lon,lat,p,hazard,meta,boundaries,cig=None):
    from pyproj import Transformer
    from matplotlib.patches import Patch
    xform=Transformer.from_crs("EPSG:4326",
        "+proj=lcc +lat_1=33 +lat_2=45 +lat_0=39 +lon_0=-96 +datum=WGS84 +units=m +no_defs",
        always_xy=True)
    lon,lat,p=(np.asarray(v,dtype=float) for v in (lon,lat,p))
    if lon.shape!=lat.shape or lon.shape!=p.shape or p.ndim!=2 or min(p.shape)<2:
        raise ValueError("matching 2D geographic grids required")
    if not np.all(np.isfinite(lon)&np.isfinite(lat)&(abs(lon)<=180)&(abs(lat)<=90)):
        raise ValueError("invalid geographic coordinates")
    x,y=xform.transform(lon,lat)
    draw_probability(ax,x,y,p,hazard,meta,cig)
    unknown=~np.isfinite(p)
    if np.any(unknown):
        ax.contourf(x,y,unknown.astype(float),levels=[.5,1.5],colors=["#d9d9d9"],alpha=1)
    if cig is not None:
        missing=np.isfinite(p)&(p>=min(PALETTES[hazard])/100)&~np.isfinite(cig)
        if np.any(missing):
            ax.contourf(x,y,missing.astype(float),levels=[.5,1.5],colors="none",hatches=[".."])
    for line in boundaries:
        line=np.asarray(line,dtype=float)
        if line.ndim!=2 or line.shape[1]!=2 or len(line)<2 or not np.isfinite(line).all():
            raise ValueError("invalid WGS84 boundary line")
        bx,by=xform.transform(line[:,0],line[:,1])
        ax.plot(bx,by,color="#555555",linewidth=.6)
    rgb=lambda c:tuple(v/255 for v in c)
    handles=[Patch(facecolor=rgb(fill),edgecolor=rgb(stroke),label=f"{v}%")
             for v,(fill,stroke,width) in sorted(PALETTES[hazard].items())]
    handles.append(Patch(facecolor="#d9d9d9",label="Probability unknown"))
    if cig is not None:
        handles.extend(Patch(facecolor="white",edgecolor=rgb(HATCH[n][1]),
                             hatch=HATCH[n][3],label=f"CIG{n}") for n in range(1,MAX_CIG[hazard]+1))
        handles.append(Patch(facecolor="white",hatch="..",label="Intensity unknown"))
    ax.legend(handles=handles,loc="lower center",bbox_to_anchor=(.5,-.16),ncol=5,fontsize=7)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title(f"Independent research | {hazard.title()} | {meta['target']}\n{meta['valid_start_utc']} – {meta['valid_end_utc']} | within 25 mi")
    return ax
