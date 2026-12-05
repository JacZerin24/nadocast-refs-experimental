"""Retrieve versioned official polygons for offline display and LIX grid-center statistics."""
import hashlib,io,json,urllib.request,zipfile
from pathlib import Path
import numpy as np

CWA_URL="https://www.weather.gov/source/gis/Shapefiles/WSOM/w_16ap26.zip"
CWA_MD5="b8614c30e80d68b7ccb74ff599c57c39"
STATE_URL="https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_state_5m.zip"
def retrieve(url,folder,md5=None):
    import shapefile
    from pyproj import CRS,Transformer
    from shapely.geometry import shape
    from shapely.ops import transform
    folder.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"REFS-research-viewer/1.0"}),timeout=90) as r:
        raw=r.read(50_000_001)
    if len(raw)>50_000_000: raise ValueError("Oversize geography archive")
    if md5 and hashlib.md5(raw).hexdigest()!=md5: raise ValueError("Published CWA checksum mismatch")
    z=zipfile.ZipFile(io.BytesIO(raw))
    names=z.namelist();shp=[n for n in names if n.lower().endswith(".shp")]
    if len(shp)!=1: raise ValueError("Expected one shapefile")
    stem=shp[0][:-4]
    lookup={n.lower():n for n in names}
    def read(ext): return z.read(lookup[(stem+ext).lower()])
    crs=CRS.from_wkt(read(".prj").decode("utf-8-sig"))
    tr=Transformer.from_crs(crs,"EPSG:4326",always_xy=True)
    reader=shapefile.Reader(shp=io.BytesIO(read(".shp")),shx=io.BytesIO(read(".shx")),dbf=io.BytesIO(read(".dbf")),encodingErrors="replace")
    rows=[]
    for sr in reader.iterShapeRecords():
        props={k.upper():v for k,v in sr.record.as_dict().items()}
        geom=transform(tr.transform,shape(sr.shape.__geo_interface__))
        rows.append((props,geom))
    file=folder/url.rsplit("/",1)[-1];file.write_bytes(raw)
    return rows,dict(url=url,sha256=hashlib.sha256(raw).hexdigest(),records=len(rows),source_crs=crs.to_string())

def build(folder,lat,lon):
    from shapely.geometry import mapping
    from shapely.ops import unary_union
    from shapely import intersects_xy,make_valid
    from build_trend_viewer import stats
    cwa,cm=retrieve(CWA_URL,folder,CWA_MD5)
    states,sm=retrieve(STATE_URL,folder)
    parts=[make_valid(g) for p,g in cwa if str(p.get("CWA","")).strip().upper()=="LIX"]
    if not parts: raise ValueError("LIX absent in official file")
    lix=unary_union(parts)
    if lix.is_empty or not lix.is_valid: raise ValueError("Invalid LIX geometry")
    west,south,east,north=lix.bounds
    if not (-94<west<east<-85 and 27<south<north<34): raise ValueError("Unexpected LIX bounds")
    mask=intersects_xy(lix,lon,lat)
    if not 10<mask.sum()<2000: raise ValueError("Unexpected LIX grid-center count")
    state_shapes=[mapping(make_valid(g).simplify(.015,preserve_topology=True)) for p,g in states if str(p.get("STUSPS","")).strip() not in {"AK","HI","PR","VI","GU","AS","MP"}]
    cities=[["Baton Rouge",-91.14,30.45],["New Orleans",-90.07,29.95],["Hammond",-90.46,30.50],["Slidell",-89.78,30.28],["Gulfport",-89.09,30.37],["Biloxi",-88.89,30.40],["McComb",-90.45,31.24],["Jackson",-90.18,32.30],["Mobile",-88.04,30.69],["Lafayette",-92.02,30.22]]
    return dict(lix=mapping(lix.simplify(.005,preserve_topology=True)),states=state_shapes,cities=cities,provenance=dict(cwa=cm,states=sm,cities="Approximate manually curated city reference points"),bounds=[west-.25,east+.25,south-.25,north+.25]),mask
