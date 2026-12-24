"""Plot calibrated fields only; caller supplies projected axes and verified metadata.

No live invocation is enabled. GIS RGB colors are fixed; hatch spacing and
map projection/layout still need direct SPC graphic comparison.
"""
import numpy as np
from scripts.spc_product_contract import (PALETTES, HATCH, MAX_CIG, TARGETS,
                                          require_probability_metadata)


def draw_probability(ax, x, y, p, hazard, meta, cig=None, **kwargs):
    """Plot fractions on the caller's coordinate grid; NaN means unknown."""
    require_probability_metadata(meta)
    if meta['hazard']!=hazard or meta['target']!=TARGETS[hazard][0]:
        raise ValueError('no verified palette for this target')
    if hazard=='total':
        raise ValueError('Day 3 renderer parity not independently verified')
    if any(k in kwargs for k in ('corner_mask','levels','colors','hatches','alpha','cmap','norm')):
        raise ValueError('cannot override product symbology')
    p=np.asarray(p,dtype=float)
    if p.ndim!=2 or np.any(np.isinf(p)) or np.any((p<0)|(p>1)):
        raise ValueError("expected 2-D calibrated fractions or NaN")
    levels=list(sorted(PALETTES[hazard]))
    rgb=lambda c: tuple(v/255 for v in c)
    if cig is not None:
        if not meta.get("cig_validation_id"):
            raise ValueError("conditional intensity validation required")
        cig=np.asarray(cig,dtype=float)
        if cig.shape!=p.shape or np.any(np.isinf(cig)):
            raise ValueError("invalid CIG shape or values")
        known=np.isfinite(cig)
        if np.any(known & (~np.isin(cig,np.arange(MAX_CIG[hazard]+1)))) or np.any(known & ~np.isfinite(p)):
            raise ValueError("invalid CIG values or coverage")
        if np.any((cig>0)&(p<levels[0]/100)):
            raise ValueError("CIG outside displayed probability contour")
    # Contour upper bounds are half-open for discrete color bins. 1.01 includes 100%.
    bounds=[np.nextafter(v/100,-np.inf) for v in levels]+[1.01]
    field=np.ma.masked_invalid(p)
    if not field.count():
        raise ValueError("no known probabilities")
    fills=ax.contourf(x,y,field,levels=bounds,
                      colors=[rgb(PALETTES[hazard][v][0]) for v in levels],corner_mask=False,**kwargs)
    for v in levels:
        _,stroke,width=PALETTES[hazard][v]
        if width and np.nanmin(p)<v/100<np.nanmax(p):
            ax.contour(x,y,field,levels=[v/100],colors=[rgb(stroke)],linewidths=width,corner_mask=False,**kwargs)
    if cig is not None:
        import matplotlib as mpl
        for n in range(1,MAX_CIG[hazard]+1):
            if not np.any(cig==n):
                continue
            _,color,_,hatch=HATCH[n]
            # Draw mutually exclusive CIG classes; no cumulative double hatching.
            mask=np.ma.masked_where(~np.isfinite(cig), (cig==n).astype(float))
            with mpl.rc_context({"hatch.color":rgb(color)}):
                ax.contourf(x,y,mask,levels=[0.5,1.5],colors="none",hatches=[hatch],corner_mask=False,**kwargs)
    return fills
