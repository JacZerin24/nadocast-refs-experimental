"""Inventory S3 prefixes without downloading GRIB files."""
import argparse
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET

NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
SOURCES = {
    "refs_prototype": ("noaa-rrfs-pds", "rrfs_public/"),
    "refs_retrospective": ("noaa-rrfs-pds", "retro_output_final/"),
    "refs_operational": ("noaa-rrfs-ops-pds", ""),
    "href": ("noaa-href-pds", ""),
}

def prefixes(bucket, prefix):
    token = None
    while True:
        params = {"list-type": "2", "prefix": prefix, "delimiter": "/"}
        if token:
            params["continuation-token"] = token
        url = f"https://{bucket}.s3.amazonaws.com/?" + urllib.parse.urlencode(params)
        with urllib.request.urlopen(url, timeout=45) as response:
            root = ET.fromstring(response.read())
        yield from (x.findtext("s:Prefix", namespaces=NS) for x in root.findall("s:CommonPrefixes", NS))
        token = root.findtext("s:NextContinuationToken", namespaces=NS)
        if not token:
            if root.findtext("s:IsTruncated", namespaces=NS) == "true":
                raise RuntimeError("Incomplete listing")
            break

def audit():
    result = {}
    for name, (bucket, prefix) in SOURCES.items():
        try:
            result[name] = {"bucket": bucket, "prefix": prefix, "children": list(prefixes(bucket, prefix)), "status": "listed"}
        except Exception as exc:
            result[name] = {"bucket": bucket, "prefix": prefix, "status": "error", "error": str(exc)}
    return result

if __name__ == "__main__":
    report = audit()
    print(json.dumps(report, indent=2))
    raise SystemExit(int(any(x["status"] == "error" for x in report.values())))
