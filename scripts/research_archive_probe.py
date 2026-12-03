"""Bounded, delimiter-free S3 probes; do not assume retrospective directory names."""
import json,urllib.request,urllib.parse,xml.etree.ElementTree as ET
from pathlib import Path

def probe(bucket,prefix,limit=100):
    query=urllib.parse.urlencode({"list-type":"2","prefix":prefix,"max-keys":limit})
    url=f"https://{bucket}.s3.amazonaws.com/?{query}"
    try:
        with urllib.request.urlopen(url,timeout=45) as response:
            root=ET.fromstring(response.read())
        keys=[{"key":x.findtext("{*}Key"),"size":int(x.findtext("{*}Size"))} for x in root.findall("{*}Contents")]
        return dict(bucket=bucket,prefix=prefix,keys=keys,truncated=root.findtext("{*}IsTruncated"),status="listed")
    except Exception as e:
        return dict(bucket=bucket,prefix=prefix,status="error",error=str(e))

if __name__=="__main__":
    sources=[("noaa-rrfs-pds",p) for p in ("","retro_output_final/","rrfs_public/refs.202405","rrfs_a/refs.202405","rrfs_a/refs.202407","rrfs_a/refs.202401")]
    # Check ensemble-specific prefixes separately from the deterministic RRFS files.
    for season in ("spring","summer","winter"):
        for product in ("refs","rrfsens","rrfs_ens","rrfs."):
            sources.append(("noaa-rrfs-pds",f"retro_output_final/{season}/{product}"))
    rows=[probe(b,p) for b,p in sources]
    Path("archive-probe.json").write_text(json.dumps(rows,indent=2))
    for r in rows:
        print(json.dumps(dict(r,keys=r.get("keys",[])[:8],listed_count=len(r.get("keys",[])))))
