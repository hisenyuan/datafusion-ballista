# Revised Int64 HLL evidence for Ballista PR #2980

This directory publishes the evidence for the review revision of
`apache/datafusion-ballista#2980`. The previous candidate's evidence remains
unchanged in `hll-int64-benchmark-evidence`.

## Source identity

- Baseline B: `a67ca065642fee85207377463b3f20e4d9f1a090`.
- Original submitted candidate O: `aeb0bd33269427c702ea9bfcc47b45943a1721a0`.
- Revised candidate N: `f406ded56d9f418d92948de499e0ff179cf12246`.
- Complete B-to-N patch SHA-256:
  `266d0bd8ffd20c11df917096ff8afad54976adb74f909ea4defbf8b582e31a92`.

The archive was frozen before N was committed. Its references to an
"uncommitted candidate" and to work not yet published describe that earlier
capture state. The committed source produces exactly the same complete patch:

```bash
git diff --binary a67ca065642fee85207377463b3f20e4d9f1a090 f406ded56d9f418d92948de499e0ff179cf12246 | shasum -a 256
```

The archive is unchanged from the reviewed local evidence. `publication.json`
maps its recorded source identity to the published revision.

## Download and verify

Download [the complete ZIP](ballista-2980-revision-evidence.zip), then run:

```bash
shasum -a 256 ballista-2980-revision-evidence.zip
unzip ballista-2980-revision-evidence.zip -d ballista-2980-revision-evidence
cd ballista-2980-revision-evidence
shasum -a 256 -c sha256sums.txt
```

Expected ZIP SHA-256:
`1951ea838567a7339db779ad3c53f8af234ec56a473a5cb6131932550be16e36`.
The archive contains 2,105 files and is 1,604,751 bytes.

Start with the extracted `readme.md` for reproduction commands, source and
binary identities, and measurement limits. The archive also contains
validation logs, the full production patch, benchmark instrumentation,
input-generation and comparison scripts, raw writer/API observations,
independent review notes, and a per-file checksum manifest.

The original `verify-evidence.py` checks the pre-commit experimental workspace
layout, including retained binaries and inputs that are not distributed in
the archive. It is not a standalone archive verifier; use the manifest above
to verify downloaded contents and the extracted README to rebuild and rerun.

## Results and limits

The revised source passed all 593 core library tests, six targeted default
tests, three tests under each collision feature, four scheduler merge tests,
and the full repository lint script.

| One-million-row input | Baseline HLL-on median | Revised HLL-on median | Median paired reduction |
| --- | ---: | ---: | ---: |
| 1,000,000 distinct keys | 54.8655 ms | 54.0395 ms | 1.51% |
| 80,000 distinct keys | 41.7110 ms | 40.8070 ms | 2.67% |

All 288 writer invocations returned one million rows. The separate public
update probe contains 880 observations, distinguishing first and steady calls.
These are local measurements on one Apple M2 Max, not distributed SQL
speedups. The archive records fallback-path variation, initialization cost,
standalone-probe compilation differences, and the limitations of the sampled
confidence intervals.
