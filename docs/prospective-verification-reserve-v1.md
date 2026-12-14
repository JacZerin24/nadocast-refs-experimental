# Prospective REFS verification reserve · v1

Freeze these calendar windows before their first forecast, independently of severe reports, model outputs and object-store completeness. This registers a **reserve**, not a released verification dataset or a claim of independence. The earlier August–November 2026 sample and any data assessed in that development are permanently exploratory.

| Purpose | UTC start (inclusive) | UTC stop (exclusive) |
|---|---|---|
| Support calibration if observation gates pass | 2027-01-04 00:00 | 2027-02-22 00:00 |
| Embargo, not used | 2027-02-22 00:00 | 2027-03-01 00:00 |
| Reserve for blind verification | 2027-03-01 00:00 | 2027-05-01 00:00 |

The two windows serve different seasons. Any calibration transfer to spring is an empirical question; do not tune a seasonal correction on this reserve. This is not a full annual or climatologically representative frame.

## Nominal pairs and coverage

Enumerate CONUS mean/probability pairs at 00/06/12/18 UTC and F01–F36, with each initialization and valid end inside the same window and UTC hourly target `[valid_end - 1h, valid_end)`. Keep the F01–12, F13–24 and F25–36 bins. A planned case ID is initialization and integer lead within the declared REFS configuration. Do not select cases using observations, model maps, radar, known outbreaks or actual file availability. The [machine-readable registration](prospective-verification-reserve-v1.json) fixes nominal dates and axes only; there is no authorized acquisition or inference job in this change.

First tally listed, missing, listing-error, unreadable and schema/version mismatch statuses against the nominal frame. Version changes establish separate strata or cause a stop; never pool unsupported configurations. Keep failed/unsupported cases in the availability denominator; do not replace missing cases with convenient dates. If a full verification run is infeasible, commit a deterministic probability sampling protocol with explicit inclusion probabilities, episode-level sampling units and budget **before** viewing outcome information for this reserve. Do not substitute the earlier conditional-on-listed sampling algorithm without declaring the changed estimand.

## Unsealing and stop rules

- Preserve valid-hour/episode independence: carry all leads sharing a target hour into the same partition. Retain the fixed calendar assignments and apply the existing procedure to quarantine any shared or ambiguous dependence groups across windows, including multi-hour targets. The seven-day calendar gap is not proof of independence.
- Do not open reports linked to the blind window for project development or inspect score maps, benchmark comparisons or skill summaries before locking the models, features, calibration procedure and coefficients, reference guidance, code, label definitions, episode rules and evaluation plan. Exposure to outcomes during work or development must be logged and handled by quarantining affected blocks, not by silently calling them blind.
- Lock numeric independent-positive-episode support criteria and uncertainty/scoring rules per hazard before unsealing. Record observed support and suppress underpowered comparisons. Distribution or availability checks before unsealing are limited to forecast and observation metadata, not observation strengths, dates of positive events, or verification metrics.
- Do not score until pinned observational releases cover the target times and there is credible spatial/hazard coverage, correct intensity and time/geometry semantics, and sufficient distinct episodes. Missing coverage or unclear intensity remains unknown. The KMSY archive is a diagnostic only, not ground truth for grid cells. If criteria fail, report that the evaluation cannot run; register a future replacement separately before seeing its outcomes.

Next: design a low-storage, report-blind listing/availability manifest and decide resource feasibility per lead bin; no large retrieval, model fit, or score run is required at registration.
