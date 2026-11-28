"""Create hourly 25-statute-mile binary labels on supplied grid coordinates.
Input CSV: valid_time (ISO UTC), lat, lon, hazard (tor,hail,wind),
magnitude (EF rating, inches, knots respectively). Reports must be QC'd upstream.
"""
import argparse
import csv
from datetime import datetime, timezone, timedelta
import numpy as np
from scipy.spatial import cKDTree

HAZARDS = ("tor","sig_tor","hail","sig_hail","wind","sig_wind")
RADIUS_KM = 25 * 1.609344
EARTH_KM = 6371.0088

def xyz(lat, lon):
    lat, lon = np.deg2rad(lat), np.deg2rad(lon)
    return np.stack([np.cos(lat)*np.cos(lon),np.cos(lat)*np.sin(lon),np.sin(lat)],axis=-1)

def utc(value):
    dt = datetime.fromisoformat(value.replace("Z","+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timezone required")
    return dt.astimezone(timezone.utc)

def categories(hazard, magnitude):
    if hazard == "tor":
        return ["tor"] + (["sig_tor"] if magnitude >= 2 else [])
    if hazard == "hail":
        return (["hail"] if magnitude >= 1 else []) + (["sig_hail"] if magnitude >= 2 else [])
    if hazard == "wind":
        return (["wind"] if magnitude >= 50 else []) + (["sig_wind"] if magnitude >= 65 else [])
    raise ValueError("Unknown hazard")

def labels(lat, lon, reports, end):
    if lat.shape != lon.shape or not np.isfinite(lat).all() or not np.isfinite(lon).all():
        raise ValueError("Invalid grid")
    tree = cKDTree(xyz(lat.ravel(),lon.ravel()))
    result = np.zeros((len(HAZARDS),lat.size),dtype=np.uint8)
    chord = 2*np.sin(RADIUS_KM/(2*EARTH_KM))
    for report in reports:
        if not end-timedelta(hours=1) <= utc(report["valid_time"]) < end:
            continue
        rlat, rlon = float(report["lat"]),float(report["lon"])
        mag = float(report["magnitude"])
        if not np.isfinite([rlat,rlon,mag]).all() or not -90<=rlat<=90 or not -180<=rlon<=180:
            raise ValueError("Invalid report")
        ids = tree.query_ball_point(xyz(rlat,rlon),chord)
        for hazard in categories(report["hazard"],mag):
            result[HAZARDS.index(hazard),ids] = 1
    return result.reshape((len(HAZARDS),)+lat.shape)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("grid",help="NPZ containing lat and lon arrays")
    p.add_argument("reports")
    p.add_argument("end")
    p.add_argument("output")
    a = p.parse_args()
    with np.load(a.grid) as grid, open(a.reports) as f:
        y = labels(grid["lat"],grid["lon"],csv.DictReader(f),utc(a.end))
    np.savez_compressed(a.output,labels=y,hazards=HAZARDS,valid_end=a.end)
