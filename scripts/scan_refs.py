"""Read-only inventory of public REFS cycles."""
import argparse
import json
import re
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime

BUCKET = "https://noaa-rrfs-pds.s3.amazonaws.com/"
NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}

def list_keys(prefix):
    token = None
    while True:
        params = {"list-type": "2", "prefix": prefix}
        if token:
            params["continuation-token"] = token
        with urllib.request.urlopen(BUCKET + "?" + urllib.parse.urlencode(params), timeout=60) as response:
            root = ET.fromstring(response.read())
        for item in root.findall("s:Contents", NS):
            yield {"key": item.findtext("s:Key", namespaces=NS),
                   "bytes": int(item.findtext("s:Size", namespaces=NS))}
        token = root.findtext("s:NextContinuationToken", namespaces=NS)
        if not token:
            if root.findtext("s:IsTruncated", namespaces=NS) == "true":
                raise RuntimeError("Truncated listing without continuation token")
            break

def scan(date):
    datetime.strptime(date, "%Y%m%d")
    result = []
    for cycle in ("00", "06", "12", "18"):
        prefix = f"rrfs_public/refs.{date}/{cycle}/"
        for product in ("mean", "prob"):
            files = []
            for directory in ("ensprod", "enspost"):
                stem = f"{prefix}{directory}/refs.t{cycle}z.{product}."
                for item in list_keys(stem):
                    match = re.fullmatch(re.escape(stem) + r"f(\d+)\.conus\.grib2", item["key"])
                    if match and item["bytes"] > 0:
                        files.append(dict(item, hour=int(match[1])))
            hours = {f["hour"] for f in files}
            result.append({"cycle": cycle, "product": product, "files": files,
                           "missing_hours": sorted(set(range(1,61)) - hours)})
    return {"date": date, "cycles": result}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("date", help="YYYYMMDD")
    args = parser.parse_args()
    print(json.dumps(scan(args.date), indent=2))
