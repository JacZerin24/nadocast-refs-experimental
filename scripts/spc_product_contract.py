"""SPC 2026 product contract; no inference, calibration or release authority.

Colors are exact NWS SPC_wx_outlks GIS renderer RGB values (2026-12-24),
not a claim of pixel-for-pixel SPC website PNG parity.
"""
from math import isfinite
from numbers import Real
from bisect import bisect_right
from datetime import datetime, timedelta

TARGETS = {
    "tornado": ("EF0+", "EF1+", "EF2+", "EF3+", "EF4+"),
    "hail": ("1.0in+", "1.5in+", "2.0in+", "3.5in+"),
    "wind": ("50kt+", "56kt+", "65kt+", "74kt+", "83kt+"),
    "total": ("severe", "significant_severe"),
}
# percent: (fill RGB, stroke RGB, GIS outline width)
TOR = {
    2: ((121,186,122),(26,115,29),1),
    5: ((189,153,138),(127,63,39),0.4),
    10: ((255,228,129),(253,138,43),1),
    15: ((255,128,128),(255,0,0),1),
    30: ((255,128,255),(255,0,255),1),
    45: ((200,150,247),(145,44,238),1),
    60: ((16,78,139),(16,78,139),1),
}
HAIL = {
    5: ((197,163,146),(139,71,38),1),
    15: ((255,235,127),(255,150,0),1),
    30: ((255,127,127),(255,0,0),1),
    45: ((255,127,255),(255,0,255),1),
    60: ((200,149,246),(145,44,238),1),
}
WIND = {**HAIL,75:((92,133,214),(41,82,163),1),
        90:((26,255,255),(0,204,204),1)}
PALETTES = {"tornado":TOR,"hail":HAIL,"wind":WIND,"total":HAIL}
CATEGORY_PALETTE = {
    1: ((102,163,102),(0,85,0),1),
    2: ((255,224,102),(221,170,0),1),
    3: ((255,163,102),(255,102,0),1),
    4: ((224,102,102),(204,0,0),1),
    5: ((238,153,238),(204,0,204),1),
}
GENERAL_THUNDER = ((193,233,193),(85,187,85),1)
# GIS hatch style, RGB, outline width; matplotlib hatch direction analogue.
HATCH = {1:("esriSFSBackwardDiagonal",(0,0,0),0.5,"\\"),
         2:("esriSFSForwardDiagonal",(51,51,51),1,"/"),
         3:("esriSFSDiagonalCross",(0,0,0),1,"x")}
MAX_CIG = {"tornado":3,"hail":2,"wind":3,"total":2}
# SPC training presentation slides 12–15, columns <CIG1,CIG1,CIG2,CIG3.
# None is a combination SPC does not use; never silently downgrade.
CATEGORY = {
    "tornado":{2:(1,1,2,None),5:(2,2,3,None),10:(2,3,3,3),
               15:(3,3,4,4),30:(3,4,5,5),45:(3,4,5,5),60:(3,5,5,5)},
    "wind":{5:(1,1,2,None),15:(2,2,3,None),30:(2,3,3,None),
            45:(3,3,4,5),60:(3,4,5,5),75:(3,4,5,5),90:(3,4,5,5)},
    "hail":{5:(1,1,2),15:(2,2,3),30:(2,3,3),45:(3,3,4),60:(3,4,4)},
}
CATEGORY["total"] = CATEGORY["hail"].copy()


def probability(value):
    if isinstance(value,bool) or not isinstance(value,Real) or not isfinite(value) or not 0 <= value <= 1:
        raise ValueError("expected finite probability fraction [0,1]")
    return float(value)


def nested_probabilities(hazard, values):
    """Require complete, calibrated exceedance family; never repair by clipping."""
    names=TARGETS[hazard]
    if set(values)!=set(names):
        raise ValueError("missing or extra exceedance fields")
    p=[probability(values[k]) for k in names]
    if any(a<b for a,b in zip(p,p[1:])):
        raise ValueError("non-nested probabilities")
    return dict(zip(names,p))


def probability_bin(hazard, value):
    """Largest published contour not exceeding calibrated fraction; 0 is below display minimum."""
    p=probability(value)
    levels=sorted(PALETTES[hazard])
    i=bisect_right([x/100 for x in levels],p)
    return levels[i-1] if i else 0


def category(hazard, value, cig):
    """SPC daily category lookup, not an hourly risk-category endorsement."""
    if type(cig) is not int or not 0<=cig<=MAX_CIG[hazard]:
        raise ValueError("unsupported or unknown CIG")
    level=probability_bin(hazard,value)
    if level==0:
        if cig:
            raise ValueError("CIG outside displayed probability area")
        return 0
    result=CATEGORY[hazard][level][cig]
    if result is None:
        raise ValueError("SPC does not use this probability/CIG combination")
    return result


def require_probability_metadata(meta):
    """Structural guard only; verify immutable provenance before release."""
    if (meta.get("field_kind")!="calibrated_probability" or
        meta.get("units")!="fraction" or meta.get("radius_statute_miles")!=25):
        raise ValueError("not a calibrated 25-mile probability product")
    for key in ("model_id","calibration_id","validation_id","observation_revision","grid_id"):
        if not isinstance(meta.get(key),str) or not meta[key].strip():
            raise ValueError("missing provenance: "+key)
    hazard=meta.get("hazard")
    if hazard not in TARGETS or meta.get("target") not in TARGETS[hazard]:
        raise ValueError("unknown hazard or target")
    try:
        issue,start,end=(datetime.fromisoformat(meta[k].replace("Z","+00:00"))
                         for k in ("issue_utc","valid_start_utc","valid_end_utc"))
    except (KeyError,ValueError,AttributeError,TypeError) as exc:
        raise ValueError("invalid time metadata") from exc
    if any(t.utcoffset()!=timedelta(0) for t in (issue,start,end)) or not issue<=start<end:
        raise ValueError("require ordered UTC issue/start/end")
    kind=meta.get("window_kind")
    if kind=="hourly":
        if end-start!=timedelta(hours=1):
            raise ValueError("hourly duration mismatch")
    elif kind=="multi_hour":
        if end-start<=timedelta(hours=1):
            raise ValueError("multi-hour duration mismatch")
    elif kind=="spc_matched_outlook":
        if not isinstance(meta.get("matched_spc_outlook_id"),str) or not meta["matched_spc_outlook_id"].strip():
            raise ValueError("matched outlook provenance required")
    else:
        raise ValueError("explicit target interval required")
