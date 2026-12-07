# Project status · 2026-12-07 UTC

The initial project audit used commit `5667ccb6a8047746f5723c94e0eb6bd4e4d7e153`. REFS data processing, exploratory LightGBM training, frozen-model inference and private map diagnostics have run. Finalized labels, adequate independent calibration episodes, a blind verification set and durable restoration of the research archive remain open. See [scientific findings](SCIENTIFIC_VALIDATION.md) and [development priorities](ROADMAP.md).

## Artifact inventory

Counts refer to live artifacts in the December 5 inventory. Times are the first expiration within each run in UTC. The links open the source runs in this private repository.

| Source run | Live | First expiry UTC | Contents and retrieval identifiers |
|---|---:|---|---|
| [Original enriched pilot](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/46430907961) | 50 | Dec 7 13:46:07 | All 50 originals were available for payload comparison on December 6. Their scientific contents were independently restored from the archived repack described below. |
| [Expanded training](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47001933943) | 1 | Dec 10 00:19:01 | expanded-engineering-results 15670576316 |
| [Engineering maps](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47002273942) | 1 | Dec 10 00:19:28 | engineering-score-maps 15670701277 |
| [Representative pilot](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47023740264) | 28 | Dec 17 03:02:37 | representative-sampling-plan 15680247125 and first 27 samples |
| [Representative batch 2](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47188401507) | 29 | Dec 17 19:49:55 | Next 27 samples, first-representative-audit 15767195765, combined-representative-audit 15769147652 |
| [Lead gap](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47389396632) | 14 | Jan 3 17:39:58 | preserved-enriched-50 15867224918, lead-gap-plan 15868263631, gap-expanded-engineering-models 15871531712 and gap sample artifacts |
| [Frozen inference](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47467580203) | 3 | Jan 4 02:31:47 | F06 15909698227, F18 15909329726, F30 15911040599 |
| [Upstream ablation](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47474312002) | 3 | Jan 4 03:39:56 | Fold 0 15913555229, fold 1 15913009108, fold 2 15913620314 |
| [Matched benchmark](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47476913126) | 1 | Jan 4 04:08:08 | matched-native-benchmark 15914650591 |

December dates are in 2026 and January dates in 2027. The existing lead-gap preservation job downloads and repacks only the enriched inputs for 30 days and its workflow also starts sampling and training. Neither it nor the expanded-map workflow archives the original two output ZIPs durably.

## Preservation status and next action

The two exact early output ZIPs were copied to owner-private saved files on December 5, 2026. Both passed ZIP integrity checks and matched GitHub's sizes and SHA-256 digests. Both saved copies were downloaded independently and compared byte for byte. The GitHub originals still expire December 10 UTC; this verified copy is separate from Actions retention. No permanent storage destination for the consolidated project archive has been established.

The [pinned inventory](config/early-output-archives.json) records the two archives' digests, sizes, IDs, source runs and commits. The retrieval command, `python scripts/preserve_early_outputs.py /path/to/approved/archive`, is available for another authorized copy or offline verification. Codex Cloud could read metadata but could not download the signed archives; the GitHub connector supplied the verified bytes.

**Representative archive, first half restored on December 5 UTC.** The first 27 representative sample ZIPs, fixed sampling plan, and both audits were saved in the owner's private storage. All 30 original GitHub ZIPs and the embedded provenance manifest were checked after an independent read-back. Bundle: `nadocast-refs-representative-batch1-47023740264.zip`, 256,537,920 bytes, SHA-256 `ecf0aa9268db8dbd79391d1aa6254df6695f3503f5e9d710107067668d69a032`.

**Representative archive, second half restored on December 6 UTC.** All 27 remaining sample ZIPs from run 47188401507 were saved in the owner's private storage. An independent read-back matched the outer ZIP byte for byte and each original member against GitHub's SHA-256. Bundle: `nadocast-refs-representative-batch2-47188401507.zip`, 252,401,835 bytes, SHA-256 `b62ca0ade1f6d09391a7a7900d5a848c363d6c51596f5d17db5ccbe89b774c38`. Together, the two independently restored bundles cover 54 samples, the fixed sampling plan, and both audits. Each manifest records the original IDs, digests, sizes, run, commit and expiry.

**Enriched pilot archive restored on December 6 UTC.** The owner's private file `nadocast-refs-preserved-enriched-50-47389396632.zip` (491,477,256 bytes, SHA-256 `6e1533422ce943360bf2c20dea36766c400787c9324b90fa3ad667392f3a868d`) is byte-identical to the [Actions repack](https://github.com/JacZerin24/nadocast-refs-experimental/actions/runs/47389396632/artifacts/15867224918). Verified original ZIP sizes and GitHub digests for cases expanded-0 through expanded-49, then independently restored the repack and matched all 100 uncompressed payloads (50 training NPZ files and 50 observation manifests) by size and SHA-256. The repack is not a collection of the original ZIP containers. The private companion `nadocast-refs-enriched-pilot-verification.json` records original artifact IDs, source revisions, expirations and per-file hashes (SHA-256 `bcb656beef77ac1512752bc214196a8aa02bb362f697757d645a6b43ad05ca8a`). This verifies recovery, not the scientific validity of the pilot labels or scores.

**January evidence archive restored on December 7 UTC.** The private file `nadocast-refs-january-evidence.zip` (8,580,376 bytes, SHA-256 `d3f786fdd9d05bc3b2bd931263c67ff296ef45f0ee1350e81e6da97cf3b6aa92`) contains nine original ZIPs: the 20-model frozen bundle, lead-gap plan, three ablation reports, matched native benchmark, and three inference packs. All nine SHA-256 digests matched GitHub after independent read-back. The inference manifests all reference the saved model manifest and target December 3 at 18 UTC (F06, F18 and F30). The recovered benchmark JSON confirms that the baseline lost to the best tested native proxy in the middle development fold for hail, significant hail and wind, with average precision differences of −0.017418, −0.001077 and −0.013747. This confirms archived metrics, not recomputed scores or independent skill.

**Next: preserve the 11 lead-gap sample ZIPs from run 47389396632**, then audit paired-file coverage and independent storm episodes.
