# Label design (provisional)

Six hazards: tornado, EF2+ tornado, hail >=1 and >=2 inches, wind >=50 and >=65 knots. Hourly interval [valid_end - 1h, valid_end), radius 25 statute miles, great-circle distance. Input must be quality-controlled UTC point reports. Tornado paths, unknown magnitudes, estimated vs measured winds, duplicates, reporting biases, missing observation periods and report revisions require explicit upstream treatment. A zero label is no qualifying report, not proof of no severe weather. Do not train on unverified coverage. Use event-blocked splits, grouping all cycles verifying on the same episode.

## Observation availability and coverage

The [v1 dry run](observation-eligibility-2026-12-12.json) uses the exact November 19 NCEI details snapshot and the frozen sampling plan. The conservative UTC audit window is `[2026-08-13 00:00, 2026-09-01 00:00)`. Every constituent hour of an hourly or multi-hour target must fit; a target ending at the exclusive upper bound is inside because its final instant is excluded. This is a deliberate audit window, not a statewide release guarantee or a claim that all earlier/later dates lack data. Do not extend it using August local reports that spill into September UTC.

Treat the following as separate gates:

1. **Temporal eligibility:** every required hour falls inside the scope supported by a pinned observation revision. Otherwise the target is unassessed.
2. **Coverage:** require evidence for the required space/time footprint and hazard. Neither a report elsewhere in a state nor the absence of rows certifies coverage. Keep missing or unverified cells masked. If support differs by geography or hazard, do not transfer eligibility between them.
3. **Label qualification:** only after coverage is established, use the correct time/footprint and intensity rules. An unresolved rating or magnitude is not evidence for a below-threshold observation. Separate preliminary reports from authorized finalized-label evaluation.
4. **Partition eligibility:** apply the structural split/quarantine overlay independently. An eligible observation window is not an independent holdout.

Reproduce the temporal audit with `python scripts/audit_observation_eligibility.py path/to/pinned-details.csv.gz path/to/representative-sampling-plan.zip`. It does not produce a coverage mask, labels, score, or independent support estimate.

The [report-state inventory](report-evidence-2026-12-12.json) counts candidate source rows, separating qualifying, below-threshold and unknown magnitudes or ratings. It keeps measured and estimated gust types separate in the row provenance. Its geography is the reported state, not a forecast footprint. All spatial/hazard coverage remains unassessed, including where rows are present and where none appear.
