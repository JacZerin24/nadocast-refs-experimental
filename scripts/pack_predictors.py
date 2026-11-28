"""Pack regridded GRIB fields into a reproducible float32 sample."""
import argparse, json, subprocess, tempfile
from pathlib import Path
import numpy as np

def pack(paths,output):
    fields=[]
    arrays=[]
    with tempfile.TemporaryDirectory() as tmp:
        for path in paths:
            inventory=subprocess.check_output(["wgrib2",str(path),"-s"],text=True).splitlines()
            binary=Path(tmp)/"fields.bin"
            subprocess.run(["wgrib2",str(path),"-order","we:sn","-no_header","-bin",str(binary)],check=True)
            data=np.fromfile(binary,dtype=np.float32)
            if data.size!=len(inventory)*211*358:
                raise ValueError("Unexpected field count or dimensions")
            if not np.isfinite(data).all() or np.any(abs(data)>1e20):
                raise ValueError("Invalid predictor values")
            arrays.append(data.reshape(-1,211,358))
            fields.extend([{"source":Path(path).name,"inventory":line} for line in inventory])
    np.savez_compressed(output,X=np.concatenate(arrays),fields=json.dumps(fields))
    print("Packed",len(fields),"fields")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output")
    p.add_argument("inputs",nargs="+")
    a=p.parse_args()
    pack(a.inputs,a.output)
