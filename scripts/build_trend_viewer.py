"""Package verified, matched-valid-time engineering scores into an offline viewer."""
import argparse,base64,json
from datetime import datetime,timedelta
from pathlib import Path
import numpy as np
from infer_engineering import HAZARDS,lead_group

REGIONS={"domain":None,"gulf":[-94,-85,27,34],"lix_box":[-92,-88,28.5,32.5]}
def encoded(a):
    return base64.b64encode(np.ascontiguousarray(a,dtype="<f4").tobytes()).decode("ascii")
def region_mask(lat,lon,bounds):
    if bounds is None: return np.ones(lat.shape,dtype=bool)
    west,east,south,north=bounds
    return (lon>=west)&(lon<=east)&(lat>=south)&(lat<=north)
def stats(a,lat,lon,mask):
    ids=np.flatnonzero(mask)
    if not len(ids): raise ValueError("Empty region")
    v=a.ravel()[ids];i=ids[np.argmax(v)]
    return dict(max=float(v.max()),mean=float(v.mean()),p99=float(np.quantile(v,.99)),peak_lat=float(lat.ravel()[i]),peak_lon=float(lon.ravel()[i]),cells=len(ids))
def collect(paths):
    runs=[];reference=None;valid=None;model=None;seen=set();pooled_hash=None
    for p in paths:
        m=json.loads((p.parent/"manifest.json").read_text())
        with np.load(p,allow_pickle=False) as s:
            lead=int(s["lead"]);init=str(s["init"]);end=str(s["valid_end"])
            if lead in seen or lead not in (6,18,30) or datetime.fromisoformat(init)+timedelta(hours=lead)!=datetime.fromisoformat(end): raise ValueError("Duplicate or inconsistent lead")
            if (init,lead,end)!=(m["init"],m["lead"],m["valid_end"]): raise ValueError("Manifest time mismatch")
            seen.add(lead)
            lat,lon=s["lat"],s["lon"]
            if lat.shape!=(211,358) or lon.shape!=lat.shape or not np.isfinite(lat).all() or not np.isfinite(lon).all(): raise ValueError("Invalid grid")
            if reference is None: reference=(lat,lon);valid=end;model=m["model_manifest_sha256"];pooled_hash={h:m["groups"]["pooled"]["hazards"][h]["sha256"] for h in HAZARDS}
            if end!=valid or m["model_manifest_sha256"]!=model or any(not np.array_equal(a,b) for a,b in zip(reference,(lat,lon))): raise ValueError("Incompatible runs")
            if pooled_hash!={h:m["groups"]["pooled"]["hazards"][h]["sha256"] for h in HAZARDS}: raise ValueError("Pooled weights changed")
            fields={};metrics={}
            masks={k:region_mask(lat,lon,b) for k,b in REGIONS.items()}
            for kind,g in (("pooled","pooled"),("specific",lead_group(lead))):
                for h in HAZARDS:
                    a=s[f"{g}_{h}"]
                    if a.shape!=lat.shape or not np.isfinite(a).all() or np.any((a<0)|(a>1)): raise ValueError("Invalid score field")
                    if not np.isclose(a.max(),m["groups"][g]["hazards"][h]["max"],rtol=1e-6): raise ValueError("Manifest score mismatch")
                    name=f"{kind}_{h}";fields[name]=encoded(a)
                    metrics[name]={k:stats(a,lat,lon,mask) for k,mask in masks.items()}
            runs.append(dict(lead=lead,init=init,fields=fields,metrics=metrics,nesting={k:m["groups"][g]["nesting_diagnostics"] for k,g in (("pooled","pooled"),("specific",lead_group(lead)))}))
    if seen!={6,18,30}: raise ValueError("Expected all three matched valid-hour runs")
    lat,lon=reference
    return dict(valid_end=valid,model_sha256=model,lat=encoded(lat),lon=encoded(lon),regions=REGIONS,runs=sorted(runs,key=lambda r:-r["lead"]),warning="Uncalibrated engineering scores; not probabilities or operational forecasts. LIX box is an approximate geographic window, not the official CWA.")
def main():
    p=argparse.ArgumentParser();p.add_argument("input",type=Path);p.add_argument("output",type=Path);p.add_argument("--geography",action="store_true");a=p.parse_args()
    data=collect(sorted(a.input.rglob("scores.npz")))
    a.output.mkdir(parents=True,exist_ok=True)
    if a.geography:
        from viewer_geography import build
        lat=np.frombuffer(base64.b64decode(data["lat"]),dtype="<f4").reshape(211,358)
        lon=np.frombuffer(base64.b64decode(data["lon"]),dtype="<f4").reshape(211,358)
        geo,mask=build(a.output/"geography-source",lat,lon)
        data["geography"]=geo
        data["regions"]["lix_cwa"]=geo["bounds"]
        data["lix_mask"]=encoded(mask)
        for r in data["runs"]:
            for k,a64 in r["fields"].items():
                v=np.frombuffer(base64.b64decode(a64),dtype="<f4").reshape(lat.shape)
                r["metrics"][k]["lix_cwa"]=stats(v,lat,lon,mask)
        print("Official LIX metrics:",json.dumps([{"lead":r["lead"],"pooled_tor":r["metrics"]["pooled_tor"]["lix_cwa"],"specific_tor":r["metrics"]["specific_tor"]["lix_cwa"]} for r in data["runs"]]),flush=True)
    template=(Path(__file__).resolve().parents[1]/"viewer/trends.html").read_text()
    if template.count("__PAYLOAD__")!=1: raise ValueError("Missing viewer payload placeholder")
    (a.output/"index.html").write_text(template.replace("__PAYLOAD__",json.dumps(data,separators=(",",":"))))
    summary={k:v for k,v in data.items() if k not in ("lat","lon","runs","lix_mask")}
    summary["runs"]=[{k:v for k,v in r.items() if k!="fields"} for r in data["runs"]]
    (a.output/"summary.json").write_text(json.dumps(summary,indent=2))
    print("Regional metrics:",json.dumps([{"lead":r["lead"],"pooled_tor":r["metrics"]["pooled_tor"]["lix_box"],"specific_tor":r["metrics"]["specific_tor"]["lix_box"]} for r in data["runs"]]),flush=True)
if __name__=="__main__": main()
