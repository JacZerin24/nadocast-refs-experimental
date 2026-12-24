"""SPC exceedance labels for already matched, QC'd observations.

Caller must establish finalized, hazard-specific coverage and geometry/time
eligibility first. None is unknown, not a negative. This module does not read
reports, modify frozen samples or assert observing coverage.
"""
from math import isfinite
from numbers import Real
from scripts.spc_product_contract import TARGETS

THRESHOLDS = {"tornado": (0,1,2,3,4), "hail": (1.,1.5,2.,3.5),
              "wind": (50,56,65,74,83)}
UNITS = {"tornado":"EF", "hail":"inch", "wind":"kt"}
SIGNIFICANT = {"tornado":"EF2+", "hail":"2.0in+", "wind":"65kt+"}


def union(labels):
    if any(v is not None and (type(v) is not int or v not in (0,1)) for v in labels):
        raise ValueError("invalid ternary label")
    if 1 in labels:
        return 1
    return None if None in labels else 0


def label_hazard(hazard, matched, covered):
    """One cell/window/hazard: iterable of normalized, matched event magnitudes.

    Tornado None means confirmed tornado with unknown EF rating; EF0+ remains
    positive. Hail/wind None denotes unknown magnitude (including whether
    severe). A positive known exceedance overrides ambiguous other reports.
    Uncovered windows are entirely masked under this conservative policy.
    """
    thresholds=THRESHOLDS[hazard]
    if type(covered) is not bool:
        raise ValueError("explicit coverage boolean required")
    mags=list(matched)
    for m in mags:
        if m is None:
            continue
        if isinstance(m,bool) or not isinstance(m,Real) or not isfinite(m) or m<0:
            raise ValueError("invalid normalized magnitude")
        if hazard=="tornado" and (m!=int(m) or m>5):
            raise ValueError("invalid EF rating")
    result={}
    for name,t in zip(TARGETS[hazard],thresholds):
        if not covered:
            v=None
        elif any(m is not None and m>=t for m in mags) or (hazard=="tornado" and t==0 and mags):
            v=1
        elif None in mags:
            v=None
        else:
            v=0
        result[name]=v
    return result


def label_cell(matched, coverage):
    """Joint event unions; never use maximum severity across different hazards."""
    if set(matched)!=set(THRESHOLDS) or set(coverage)!=set(THRESHOLDS):
        raise ValueError("all three hazard families required")
    out={h:label_hazard(h,matched[h],coverage[h]) for h in THRESHOLDS}
    out["total"]={
        "severe":union([out[h][TARGETS[h][0]] for h in THRESHOLDS]),
        "significant_severe":union([out[h][SIGNIFICANT[h]] for h in THRESHOLDS]),
    }
    return out


def union_windows(windows):
    """Union actual labels for a complete, prevalidated partition of target time.
    
    Caller verifies exact contiguous intervals, same cell/radius, observation
    revision, units, coverage and no omitted constituent windows.
    """
    windows=list(windows)
    if not windows:
        raise ValueError("empty window collection")
    for w in windows:
        if set(w)!=set(TARGETS) or any(set(w[h])!=set(TARGETS[h]) for h in TARGETS):
            raise ValueError("incomplete label schema")
    return {h:{t:union([w[h][t] for w in windows]) for t in TARGETS[h]} for h in TARGETS}
