"""Versioned Storm Events tornado starts, for label research, not coverage certification."""
import argparse,csv,gzip,hashlib,io,json,re,urllib.request
from datetime import datetime,timedelta,timezone
from pathlib import Path
from collections import Counter
BASE="https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/"

def parse(row):
    offset=re.fullmatch(r"[A-Z]+([+-]\d{1,2})",row["CZ_TIMEZONE"].strip())
    if not offset: raise ValueError("timezone")
    hhmm=str(row["BEGIN_TIME"]).zfill(4)
    dt=datetime.strptime(row["BEGIN_YEARMONTH"]+row["BEGIN_DAY"].zfill(2)+hhmm,"%Y%m%d%H%M").replace(tzinfo=timezone(timedelta(hours=int(offset[1])))).astimezone(timezone.utc)
    lat,lon=float(row["BEGIN_LAT"]),float(row["BEGIN_LON"])
    if not (15<=lat<=60 and -180<=lon<=-50): raise ValueError("coordinates")
    rating=re.fullmatch(r"EF([0-5])",row["TOR_F_SCALE"].strip())
    return dict(event_id=row["EVENT_ID"],episode_id=row["EPISODE_ID"],valid_time=dt.isoformat(),lat=lat,lon=lon,hazard="tor",magnitude=int(rating[1]) if rating else -9,local_month=row["BEGIN_YEARMONTH"],rating=row["TOR_F_SCALE"])

def collect(year,out):
    out.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen(BASE,timeout=60) as r: index=r.read().decode()
    files=sorted(set(re.findall(r"StormEvents_details-ftp_v1\.0_d"+str(year)+r"_c\d{8}\.csv\.gz",index)))
    if not files: raise RuntimeError("No annual compilation")
    url=BASE+files[-1]
    with urllib.request.urlopen(url,timeout=120) as r: raw=r.read()
    rows=[];reject=Counter();months=Counter();seen=set()
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        for row in csv.DictReader(io.TextIOWrapper(f,encoding="utf-8-sig",errors="replace")):
            months[row["BEGIN_YEARMONTH"]]+=1
            if row["EVENT_TYPE"]!="Tornado": continue
            try: item=parse(row)
            except (ValueError,KeyError,TypeError) as e:
                reject[str(e)]+=1;continue
            if item["event_id"] in seen: continue
            seen.add(item["event_id"]);rows.append(item)
    manifest=dict(source=url,sha256=hashlib.sha256(raw).hexdigest(),retrieved=datetime.now(timezone.utc).isoformat(),all_event_months=dict(months),accepted=len(rows),rejected=dict(reject),rating_counts=dict(Counter(str(r["magnitude"]) for r in rows)),overlap_ratings=dict(Counter(str(r["magnitude"]) for r in rows if "2026-08-13"<=r["valid_time"][:10]<="2026-11-28")),warning="Event starts/segments only; month presence does not establish completeness or certify negative labels.")
    (out/files[-1]).write_bytes(raw)
    (out/"tornado-starts.json").write_text(json.dumps(rows,indent=2))
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    print(json.dumps(manifest))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("year",type=int);p.add_argument("output",type=Path)
    a=p.parse_args();collect(a.year,a.output)
