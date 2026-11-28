# Phase 1 acceptance gates

- Inventory operational and retrospective REFS and historical HREF; distinguish listing errors from absent data.
- Inspect actual GRIB inventories for paired cycles and record exact level, units, probability threshold, time interval and ensemble statistic. No automatic equivalence from variable name alone.
- Regrid paired samples; validate record count, vector pairing, missing values, projection and physical ranges.
- Archive compact data in durable storage before enabling scheduled acquisition. GitHub artifacts are not a permanent archive.
- Train only after coverage, labels and episode-blocked splits are established.

Sources: https://registry.opendata.aws/noaa-rrfs-ops/ ; https://registry.opendata.aws/noaa-rrfs/ ; https://www.nco.ncep.noaa.gov/pmb/products/refs/ ; https://github.com/brianhempel/nadocast
