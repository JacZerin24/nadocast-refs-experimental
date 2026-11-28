"""Run upstream regridding on a local GRIB2 file; requires Ruby and wgrib2."""
import argparse
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=pathlib.Path)
    args = p.parse_args()
    if not args.input.is_file():
        p.error("Input GRIB2 file does not exist")
    # Upstream utility generates 15, 12 and 9 km products and validates records.
    subprocess.run(["ruby", str(ROOT / "third_party/nadocast/refs_downsample_grid_commands.rb"), str(args.input.resolve())], check=True)

if __name__ == "__main__":
    main()
