# Predictor compatibility policy

NOAA describes REFS mean as simple ensemble mean, whereas the legacy HREF inventory specifies weighted ensemble mean. Even identical variable and level definitions therefore require distribution-shift validation. Never substitute an ensemble mean for a probability. Text matches are candidates, not approved predictors. Preserve thresholds, accumulation windows, neighborhood definitions, units and member composition. Train a REFS-only baseline and evaluate legacy transfer independently.

Source: https://www.weather.gov/media/notification/pdf_2026/scn26-48_RRFS_and_REFS_Implementation.pdf
