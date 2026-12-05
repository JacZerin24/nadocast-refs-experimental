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

## Preservation status and next action

The two exact early output ZIPs were copied to owner-private saved files on December 5, 2026. Both passed ZIP integrity checks and matched GitHub's sizes and SHA-256 digests. Both saved copies were downloaded independently and compared byte for byte. The GitHub originals still expire December 10 UTC; this verified copy is separate from Actions retention. No permanent storage destination for the consolidated project archive has been established.

The [pinned inventory](config/early-output-archives.json) records the two archives' digests, sizes, IDs, source runs and commits. The retrieval command, `python scripts/preserve_early_outputs.py /path/to/approved/archive`, is available for another authorized copy or offline verification. Codex Cloud could read metadata but could not download the signed archives; the GitHub connector supplied the verified bytes.

**Representative archive, first half restored on December 5 UTC.** The first 27 representative sample ZIPs, fixed sampling plan, and both audits were saved in the owner's private storage. All 30 original GitHub ZIPs and the embedded provenance manifest were checked after an independent read-back. Bundle: `nadocast-refs-representative-batch1-47023740264.zip`, 256,537,920 bytes, SHA-256 `ecf0aa9268db8dbd79391d1aa6254df6695f3503f5e9d710107067668d69a032`.

**Next: preserve the remaining 27 representative sample ZIPs from run 47188401507 before December 17 at 19:49 UTC**, then safeguard essential January artifacts. Then audit historical paired-file coverage and count independent storm episodes using pinned observation data before calibration or verification.
