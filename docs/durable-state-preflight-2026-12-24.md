# Durable state preflight — 2026-12-24

## Disposition
The original December 20 and December 22 windows are closed. The December 20 skip is documented on main; no independently verified December 22 attempt evidence was found in this review. Treat December 22 as unassessed, not a zero listing. Do not recreate original state, backdate or substitute a window. The January–April reserve remains unchanged.

## Synthetic private repository experiment
A private GitHub branch, `research/durable-state-preflight-20261224`, was created from main commit `b8d2fd0c8d2a75396f7a0d6e26080a2f933fd3f2`. No NOAA REFS requests or forecast payloads were made. All fixture values are invented for storage testing, not observations.

- Created [claim.json](fixtures/durable-state-preflight-20261224/claim.json) with create-only Contents API in commit `2c4d5a98fe9939bc4ffc85786d55793a59e603ae`.
- A separate connector invocation recovered exact claim bytes (blob `92291899bb05abc1daabe68543edb8e7efd82da0`).
- A sequential duplicate create at the same path was rejected with HTTP 422, "sha wasn't supplied"; no overwrite was attempted.
- Created [snapshot.json](fixtures/durable-state-preflight-20261224/snapshot.json) in commit `89ba2964437eebdc4ce1834e65f7ed5a2b56bc85`.
- Separate read-back matched both expected UTF-8 byte strings exactly. Snapshot blob `5bbbd344da76e6e737b3d762fa1b9e39489b96c8`; expected SHA-256 of exact snapshot including trailing LF: `6932992fae257fb1a09faf08e3e5859b491c9b2e0d512d7d448f5c7c387b1abf`.

Offline digest check from a checkout: `python -c "from pathlib import Path; from hashlib import sha256; p=Path('docs/fixtures/durable-state-preflight-20261224/snapshot.json'); assert sha256(p.read_bytes()).hexdigest()=='6932992fae257fb1a09faf08e3e5859b491c9b2e0d512d7d448f5c7c387b1abf'"`.

The private Git repository is a plausible durable control-state backend, not yet a deployed collector or a storage destination for bulk data. This proves sequential create-only rejection and independent connector read-back; it does not establish simultaneous-writer exclusion, branch deletion protection, a real runner restart, network transport, or recovery after a crash mid-collection.

## Before a new live pilot
1. Implement a create-only remote claim backend in a dedicated private state namespace; prohibit overwrite/delete and force-push via permissions. Bind claim to protocol digest, source, day, lag and window. Require confirmed claim ownership before transport. Ambiguous create results, inaccessible state or consumed claims must fail closed.
2. Store snapshot and separately pinned digest; verify strict schema, bounds, page chain, scope and counts before any use. Incomplete/malformed evidence is quarantined, not interpreted as absence. Keep claims consumed after crashes; no automatic retry.
3. Exercise simultaneous writers, lost acknowledgments, process/workspace replacement, missing/altered snapshots, unauthorized edits, and late windows with a synthetic transport counter. Exactly one confirmed attempt may reach transport. Reproduce in an independent runner with no previous local files.
4. Only after review and successful preflight, register a fresh report-blind off-reserve date and fixed windows. Do not modify the old contract or reserve. Establish source version and retention evidence separately; metadata does not establish GRIB readability.
5. Use an approved durable private destination for forecast arrays and observation manifests with SHA-256 read-back, quotas and retention policy. Do not store bulk GRIB or arrays in Git history.

## Observation gate
Checked the public NCEI Storm Events CSV directory on December 24: the newest listed 2026 details release remains `StormEvents_details-ftp_v1.0_d2026_c20261119.csv.gz` (11,624,261 bytes). Source: https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/ . No new observation file downloaded. The pinned December 8 audit still limits supported overlap to August. A new release requires a versioned coverage audit before label eligibility, not automatic assignment of negatives. The existing representative plan and prospective reserve are frozen. No fitting, calibration, independent scoring, acquisition workflow or reserve outcome inspection was performed.

## Follow-up implementation — December 24 UTC

The snapshot digest above was independently recomputed using local SHA-256 and matched. Two competing connector submissions attempted create-only writes to the same separate [synthetic claim path](fixtures/durable-state-preflight-20261224/race-claim.json). A succeeded (commit `fd1f50e0ca728b2a47ec18ddb77480fc97f209e8`), B received 422; subsequent read-back identified A as the winner (blob `3555002f315a4096b547a511d1a0dff940590978`). This is one competing-request experiment; server-side overlap was not instrumented and branch protection has not been established.

The new [remote state boundary](../scripts/refs_remote_state.py) defines a create-only store contract, per-day/per-lag claim identity, no retry after ambiguous writes, verified read-back before collection, fixed UTC window geometry, monotonic request clocks, strict normalized-listing validation and claim/snapshot/manifest digest verification on replay. The independent manifest digest must be pinned by the caller; the prototype does not provide a live storage client or approved protocol selection. Its injected clock and collector are for testing and must not be exposed as live overrides. Incomplete results remain incomplete; no availability tallies are produced.

The initial ten [unit tests](../tests/test_refs_remote_state.py) ran through ordinary CI ([run 51537596368](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/51537596368), success, commit `e96070879167abd50428f6826f68a8fc1b13ead2`). Subsequent hardening records capture finish time, verifies scope and timestamp consistency on replay, detects midstream clock rollback, and adds two tests (commit `c39fabb52730b8ef74ce26c5e90891111f8305e8`; [CI run 51537750401](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/51537750401)). Check the latter before merge.

Next: deploy a narrowly scoped private create-only state client, prove permissions and restart recovery using synthetic transport, then separately register a new off-reserve pilot if gates pass. No new live window, forecast payload, schedule, reserve modification, label, or score is authorized by this draft. The NOAA public directory was rechecked and still lists November 19 as the newest 2026 details release.

## Private state client prototype
The new [GitHub state client](../scripts/refs_github_state.py) restricts the repository, branch namespace and record paths, sends create-only requests without an overwrite SHA, requires an explicit successful creation response, checks read-back path and byte length, disallows redirects and does not retry ambiguous requests. The [mock HTTP tests](../tests/test_refs_github_state.py) passed in [CI run 267](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/51540870456). No credentials were provisioned or used by this prototype. The timeout is a socket timeout, not a guaranteed end-to-end wall-clock deadline; cap the full runner deadline independently before deployment. The write credential itself is not path-scoped by GitHub Contents API; enforce and audit private state-branch protection and minimal token grants before enabling it. The 800 KB record limit is conservative; a snapshot above the cap must fail closed and never be interpreted as a complete inventory.
Remaining: independent real runner restart and synthetic remote read-back using approved minimal credentials, immutable digest pinning, protection policy audit, and fresh report-blind pilot registration. Do not reopen the old windows or enable the reserve. NOAA's public directory still lists the November 19 details release as newest for 2026 (checked December 24).
