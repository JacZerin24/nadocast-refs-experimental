# Expanded engineering pilot

Source: 50 successful forecast artifacts from Actions run 46430907961.
All labels are preliminary and not eligible for finalized verification.
The case-selection policy deliberately enriches severe cases, and the pilot is not a representative random sample of operational forecasts.

The exploratory holdout uses UTC valid-hour ends in [2026-08-25, 2026-09-01) and [2026-10-08, 2026-10-15), with 48-hour buffers excluded from training. These dates were chosen after reviewing report counts, to include several active cases; this is not a blind test or an objective storm-episode catalog. No hyperparameter optimization or calibration is performed. The schema is derived from training samples alone and missing holdout predictors are represented as NaN.

Five hazards are eligible for engineering training. Significant tornado is explicitly excluded because preliminary reports lack reliable EF ratings. All positive provisional grid cells and up to 2,000 randomly selected provisional negative cells per hazard per training hour are used. Held-out metrics use all provisional valid grid cells, and average precision is reported with prevalence. Both metrics are descriptive only and cannot establish operational skill; adjacent points and hours are correlated, reports are incomplete, and the cases were selected based on observations.

Model outputs are uncalibrated scores, not operational probabilities. The limited seasonal archive, finalized report availability, true episode separation, unbiased forecast sampling, probability calibration, and durable storage remain open requirements.
