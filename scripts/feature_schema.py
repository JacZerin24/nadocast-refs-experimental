"""Stable field identifiers; preserve statistical windows and probability semantics."""
import json,re
import numpy as np

def keys(fields):
    result=[]
    for f in fields:
        source=f["source"]
        m=re.search(r"\.(mean|prob)\.",source)
        if not m: raise ValueError("Unknown product: "+source)
        inv=re.sub(r"^\d+(?:\.\d+)?:\d+:d=\d+:","",f["inventory"].strip())
        inv=re.sub(r"(?<=:)\d+ hour fcst(?=:|$)","instant fcst",inv)
        result.append(m[1]+":"+inv.rstrip(":"))
    if len(set(result))!=len(result): raise ValueError("Ambiguous duplicate field identifiers")
    return result

def align(X,fields,schema):
    names=keys(fields)
    if X.shape[0]!=len(names): raise ValueError("Field count mismatch")
    lookup={k:i for i,k in enumerate(names)}
    return np.stack([X[lookup[k]] if k in lookup else np.full(X.shape[1:],np.nan,dtype=np.float32) for k in schema])

def common_schema(samples):
    sets=[set(keys(json.loads(str(s["fields"])))) for s in samples]
    if not sets: raise ValueError("No samples")
    return sorted(set.intersection(*sets))
