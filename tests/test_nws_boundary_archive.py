import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
import shapefile
from pyproj import CRS
from scripts.nws_boundary_archive import read_archive


class BoundaryArchiveTests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"sample"
            ring=[[-91,30],[-90,30],[-90,31],[-91,31],[-91,30]]
            with shapefile.Writer(str(p),shapeType=shapefile.POLYGON) as writer:
                writer.field("CWA","C",3)
                writer.poly([ring]);writer.record("LIX")
                writer.poly([ring]);writer.record("OTHER"[:3])
            p.with_suffix(".prj").write_text(CRS.from_epsg(4326).to_wkt())
            zip_path=p.with_suffix(".zip")
            with ZipFile(zip_path,"w") as z:
                for ext in (".shp",".shx",".dbf",".prj"):
                    f=p.with_suffix(ext)
                    z.write(f,f.name)
            config={"layers":{"cwa":{"url":"synthetic","id":"CWA","records":2,
                   "md5":hashlib.md5(zip_path.read_bytes(),usedforsecurity=False).hexdigest()}}}
            lines,meta=read_archive(zip_path,"cwa","LIX",config)
            self.assertEqual(meta["selected_ids"],["LIX"])
            self.assertEqual(len(lines),1)
            self.assertEqual(lines[0].tolist(),ring)
            with self.assertRaises(ValueError):
                read_archive(zip_path,"cwa","ZZZ",config)
            config["layers"]["cwa"]["records"]=3
            with self.assertRaises(ValueError):
                read_archive(zip_path,"cwa","LIX",config)
            config["layers"]["cwa"]["md5"]="0"*32
            with self.assertRaises(ValueError):
                read_archive(zip_path,"cwa","LIX",config)
