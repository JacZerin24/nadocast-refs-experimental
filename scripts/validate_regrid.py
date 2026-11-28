"""Validate upstream regrid output; fail on record loss or undefined values."""
import argparse
import subprocess
import re
from pathlib import Path

def inventory(path, *args):
    return subprocess.check_output(["wgrib2", str(path), *args], text=True)

def validate(source):
    source = Path(source)
    subprocess.run(["ruby", "third_party/nadocast/refs_downsample_grid_commands.rb", str(source)], check=True)
    count = len(inventory(source).splitlines())
    if count == 0:
        raise ValueError("Empty source")
    for km, nx, ny in [(15,358,211),(12,448,264),(9,597,353)]:
        target = source.with_name(source.stem + f".{km}km" + source.suffix)
        if len(inventory(target).splitlines()) != count:
            raise ValueError(f"Record loss: {target}")
        stats = inventory(target, "-stats")
        undefined = re.findall(r"undef=(\d+)", stats)
        if len(undefined) != count or any(int(x) for x in undefined):
            raise ValueError(f"Undefined or missing statistics: {target}")
        grid = inventory(target, "-grid")
        if not re.search(rf"\({nx}\s*x\s*{ny}\)", grid):
            raise ValueError(f"Unexpected grid: {target}")
        unpaired = source.with_name(source.stem + f".{km}km.unpaired" + source.suffix)
        if unpaired.exists() and unpaired.stat().st_size:
            raise ValueError(f"Unpaired winds: {target}")
        print(f"PASS {target}: {count} records, {nx}x{ny}, zero undefined")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", nargs="+")
    for source in p.parse_args().source:
        validate(source)
