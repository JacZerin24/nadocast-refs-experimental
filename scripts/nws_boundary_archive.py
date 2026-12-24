"""Offline reader of pinned NWS boundary archives; no network or implicit fallback."""
from hashlib import md5,sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from pyproj import CRS, Transformer
import shapefile

CONFIG=Path(__file__).resolve().parents[1]/"config/nws-boundaries-2026.json"
MAX_BYTES=150_000_000
MAX_MEMBER=300_000_000
CONUS=set("AL AZ AR CA CO CT DE DC FL GA ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())


def read_archive(path,layer,select=None,config=None):
    """Verify catalog checksum and record count; return WGS84 polygon ring lines.

    NWS county records can share a FIPS; preserve every part. For CWA filter
    select='LIX'; for states/counties select is a set of exact layer IDs.
    """
    spec=(json.loads(CONFIG.read_text()) if config is None else config)["layers"][layer]
    path=Path(path)
    if path.stat().st_size>MAX_BYTES:
        raise ValueError("archive size exceeds cap")
    raw=path.read_bytes()
    if md5(raw,usedforsecurity=False).hexdigest()!=spec["md5"]:
        raise ValueError("NWS catalog checksum mismatch")
    with ZipFile(BytesIO(raw)) as z:
        members=z.infolist()
        if len(members)>30 or any(x.file_size>MAX_MEMBER for x in members) or sum(x.file_size for x in members)>MAX_MEMBER:
            raise ValueError("unsafe archive size or member count")
        parts={}
        for ext in (".shp",".shx",".dbf",".prj"):
            found=[x for x in members if Path(x.filename).suffix.lower()==ext]
            if len(found)!=1:
                raise ValueError("missing or ambiguous shapefile component")
            parts[ext]=found[0]
        if len({Path(v.filename).stem.lower() for v in parts.values()})!=1:
            raise ValueError("inconsistent shapefile components")
        # In-memory decoding: no ZIP path extraction.
        source=CRS.from_wkt(z.read(parts[".prj"]).decode("utf-8-sig"))
        trans=Transformer.from_crs(source,"EPSG:4326",always_xy=True)
        with shapefile.Reader(shp=BytesIO(z.read(parts[".shp"])),
                              shx=BytesIO(z.read(parts[".shx"])),
                              dbf=BytesIO(z.read(parts[".dbf"]))) as reader:
            if len(reader)!=spec["records"] or reader.shapeType not in (5,15,25):
                raise ValueError("unexpected record count or nonpolygon geometry")
            lines=[]
            wanted={select} if isinstance(select,str) else (set(select) if select is not None else None)
            found_ids=set()
            for sr in reader.iterShapeRecords():
                fields=sr.record.as_dict()
                key=str(fields[spec["id"]]).strip()
                if wanted is not None and key not in wanted:
                    continue
                if wanted is None and layer in ("states","counties") and fields.get("STATE") not in CONUS:
                    continue
                shape=sr.shape
                if shape.shapeType not in (5,15,25):
                    raise ValueError("missing polygon geometry")
                points=np.asarray(shape.points,dtype=float)
                if points.ndim!=2 or points.shape[1]!=2 or not np.isfinite(points).all():
                    raise ValueError("invalid source points")
                starts=list(shape.parts)+[len(points)]
                for a,b in zip(starts,starts[1:]):
                    ring=points[a:b]
                    if len(ring)<4 or not np.array_equal(ring[0],ring[-1]):
                        raise ValueError("invalid polygon ring")
                    x,y=trans.transform(ring[:,0],ring[:,1])
                    out=np.column_stack([x,y])
                    if not np.all(np.isfinite(out)&(np.abs(out)<=np.array([180,90]))):
                        raise ValueError("invalid transformed geometry")
                    lines.append(out)
                found_ids.add(key)
            if not lines or (wanted is not None and found_ids!=wanted):
                raise ValueError("requested geography unavailable")
    return lines,{"layer":layer,"source_url":spec["url"],"md5":spec["md5"],
                  "sha256":sha256(raw).hexdigest(),"source_record_count":spec["records"],
                  "selected_ids":sorted(found_ids),"rings":len(lines)}
