# Training dataset contract

Each sample identifies source model/version, initialization UTC, forecast lead, valid end UTC, grid version, predictor schema and observation source/version. Predictor arrays use WE:SN order and labels use identical grid coordinates. Observation windows must have independently confirmed coverage before zero labels are accepted. SPC historical annual CSVs use fixed CST; do not apply this assumption to daily preliminary reports or NCEI local timestamps. Point reports are an initial approximation; tornado paths and unknown ratings require further handling. Hold out entire episodes and all overlapping verifying cycles. Never split individual grid cells randomly.

Source documentation: https://www.spc.noaa.gov/wcm/ ; https://www.ncei.noaa.gov/stormevents/
