# Nadocast REFS Experimental

Independent experimental severe-weather ML research inspired by [Brian Hempel's Nadocast](https://github.com/brianhempel/nadocast). Not an official NWS or Nadocast product. No validated forecast skill yet.

## Quick start
Python 3.10+; Ruby and wgrib2 for regridding.

```sh
python -m unittest discover -s tests -v
python scripts/audit_archive.py
python scripts/scan_refs.py 20261128
python scripts/regrid_refs.py path/to/sample.grib2
```

The cycle scanner currently targets the prototype bucket. The archive audit discovers candidate prefixes in operational, prototype, retrospective and HREF buckets. Neither downloads GRIB files. Regridding writes 15, 12 and 9 km outputs locally.

## Design
Provisional 15 km CONUS grid, six severe hazards, 25 statute mile radius, hourly guidance. Historical HREF and REFS must be harmonized before training. See [acceptance gates](docs/phase-1.md). Upstream code and MIT notice are in `third_party/nadocast`.

## Workflows
CI runs offline unit and syntax tests. Archive audit is manually dispatched. No scheduled data collection or persistent archive is configured yet.

## Required future products (SPC 2026)
The [SPC-aligned product contract](docs/spc-2026-product-contract.md) supersedes the six-hazard pilot as the **future** product objective: 14 calibrated hazard exceedances, any severe/significant severe, separate conditional intensity groups and official NOAA GIS probability colors. Existing models and graphics remain engineering-only. No live SPC-style probability product is enabled.
