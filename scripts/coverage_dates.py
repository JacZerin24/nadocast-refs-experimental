"""Inventory candidate archive dates without downloading forecast payloads."""
import json,re,argparse
from pathlib import Path
from audit_archive import prefixes,SOURCES

def scan(bucket,prefix,depth=3):
    pending=[(prefix,0)]
    dates={}
    errors=[]
    visited=set()
    while pending:
        p,d=pending.pop()
        if p in visited: continue
        visited.add(p)
        try:
            children=list(prefixes(bucket,p))
        except Exception as e:
            errors.append({"prefix":p,"error":str(e)})
            continue
        for child in children:
            match=re.search(r"(?:refs|href)\.(\d{8})/",child)
            if match:
                dates.setdefault(match.group(1),[]).append(child)
            elif d<depth and len(visited)+len(pending)<200:
                pending.append((child,d+1))
    return {"dates":dates,"errors":errors,"visited":len(visited),"status":"candidate_dates_only"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("bucket")
    p.add_argument("prefix")
    a=p.parse_args()
    print(json.dumps(scan(a.bucket,a.prefix),indent=2))
