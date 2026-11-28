"""Extract coordinates from the first GRIB record in WE:SN order."""
import argparse
import csv
import subprocess
import tempfile
from pathlib import Path
import numpy as np

def extract(source, output):
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/"grid.csv"
        subprocess.run(["wgrib2",str(source),"-d","1","-order","we:sn","-csv",str(target)],check=True)
        with target.open() as f:
            rows=list(csv.reader(f))
        if len(rows)!=358*211:
            raise ValueError(f"Expected 75538 points, got {len(rows)}")
        lon=np.array([float(r[4]) for r in rows]).reshape(211,358)
        lat=np.array([float(r[5]) for r in rows]).reshape(211,358)
        lon=(lon+180)%360-180
        if not np.isfinite(lat).all() or not np.isfinite(lon).all() or np.any(abs(lat)>90):
            raise ValueError("Invalid coordinates")
        np.savez_compressed(output,lat=lat,lon=lon)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("output")
    a=p.parse_args()
    extract(a.source,a.output)
