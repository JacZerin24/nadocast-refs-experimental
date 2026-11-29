"""Audit operational REFS mean/prob pairs, without downloading payloads."""
import argparse, json, re, urllib.request, urllib.parse
from datetime import date,timedelta
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
NS={"s":"http://s3.amazonaws.com/doc/2006-03-01/"}
BASE="https://noaa-rrfs-ops-pds.s3.amazonaws.com/"
def scan_day(day):
    prefix=f"refs.{day:%Y%m%d}/"
    token=None
    found=set()
    try:
        while True:
            params={"list-type":"2","prefix":prefix}
            if token: params["continuation-token"]=token
            with urllib.request.urlopen(BASE+"?"+urllib.parse.urlencode(params),timeout=60) as r:
                root=ET.fromstring(r.read())
            for item in root.findall("s:Contents",NS):
                key=item.findtext("s:Key",namespaces=NS)
                m=re.fullmatch(re.escape(prefix)+r"(00|06|12|18)/ensprod/refs\.t\1z\.(mean|prob)\.f(\d+)\.conus\.grib2",key)
                if m and int(item.findtext("s:Size",namespaces=NS))>0:
                    found.add((m[1],m[2],int(m[3])))
            token=root.findtext("s:NextContinuationToken",namespaces=NS)
            if not token:
                if root.findtext("s:IsTruncated",namespaces=NS)=="true": raise RuntimeError("Incomplete listing")
                break
    except Exception as e:
        return {"date":day.isoformat(),"error":str(e)}
    cycles={}
    for c in ("00","06","12","18"):
        paired=[h for h in range(1,61) if (c,"mean",h) in found and (c,"prob",h) in found]
        cycles[c]={"paired":paired,"missing":[h for h in range(1,61) if h not in paired]}
    return {"date":day.isoformat(),"cycles":cycles}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("start",type=date.fromisoformat)
    p.add_argument("end",type=date.fromisoformat)
    a=p.parse_args()
    n=(a.end-a.start).days+1
    if not 1<=n<=366: p.error("Choose 1–366 days")
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(scan_day,[a.start+timedelta(days=i) for i in range(n)]))
    print(json.dumps(rows,indent=2))
