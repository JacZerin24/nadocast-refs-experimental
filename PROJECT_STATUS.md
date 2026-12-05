# Project status · 2026-12-05 UTC

The audited checkout and remote main both resolved to `5667ccb6a8047746f5723c94e0eb6bd4e4d7e153`. REFS data processing, exploratory LightGBM training, frozen-model inference and private map diagnostics have run. Finalized labels, adequate independent calibration episodes, a blind verification set and durable restoration of the research archive remain open. See [scientific findings](SCIENTIFIC_VALIDATION.md) and [development priorities](ROADMAP.md).

## Artifact inventory

Counts refer to live artifacts in the December 5 inventory. Times are the first expiration within each run in UTC. The links open the source runs in this private repository.

| Source run | Live | First expiry UTC | Contents and retrieval identifiers |
|---|---:|---|---|
| [Original enriched pilot](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/46430907961) | — | Dec 7 13:46 | All 50 enriched inputs were recopied in the lead-gap run below. Their original ZIP bytes have not been compared. |
| [Expanded training](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47001933943) | 1 | Dec 10 00:19:01 | expanded-engineering-results 15670576316 |
| [Engineering maps](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47002273942) | 1 | Dec 10 00:19:28 | engineering-score-maps 15670701277 |
| [Representative pilot](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47023740264) | 28 | Dec 17 03:02:37 | representative-sampling-plan 15680247125 and first 27 samples |
| [Representative batch 2](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47188401507) | 29 | Dec 17 19:49:55 | Next 27 samples, first-representative-audit 15767195765, combined-representative-audit 15769147652 |
| [Lead gap](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47389396632) | 14 | Jan 3 17:39:58 | preserved-enriched-50 15867224918, lead-gap-plan 15868263631, gap-expanded-engineering-models 15871531712 and gap sample artifacts |
| [Frozen inference](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47467580203) | 3 | Jan 4 02:31:47 | F06 15909698227, F18 15909329726, F30 15911040599 |
| [Upstream ablation](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47474312002) | 3 | Jan 4 03:39:56 | Fold 0 15913555229, fold 1 15913009108, fold 2 15913620314 |
| [Matched benchmark](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47476913126) | 1 | Jan 4 04:08:08 | matched-native-benchmark 15914650591 |

December dates are in 2026 and January dates in 2027. The existing lead-gap preservation job downloads and repacks only the enriched inputs for 30 days and its workflow also starts sampling and training. Neither it nor the expanded-map workflow archives the original two output ZIPs durably.

## Immediate action

Before Dec 9 at 6:19 p.m. CST, retrieve the exact training and map ZIPs with `python scripts/preserve_early_outputs.py /path/to/approved/archive`. The [pinned inventory](config/early-output-archives.json) contains GitHub-reported SHA-256 digests, sizes, artifact IDs, run IDs and producer commits. The command requires an authenticated GitHub CLI with Actions read access and access to the signed artifact download host. It verifies existing copies on rerun. Local workspace and Actions retention alone do not establish durability. Record the destination and independent read-back verification once completed. Next preserve the representative plan, both batches and their audits before December 17.

Cloud retrieval of the training ZIP failed on December 5 and left the destination empty. The benchmark ZIP redirect returned HTTP 403, and the run-log download host was also inaccessible. Both early artifact records were accessible through the GitHub API. The CLI passed a two-archive fixture test for retrieval, offline read-back, idempotent reruns and rejection of a same-size corrupted copy. Exact early-output bytes and durable storage are still outstanding.
