# Ballista Int64 HLL benchmark evidence

This attachment contains the final candidate patch, the benchmark instrumentation applied to both binaries, input generation and comparison scripts, and measured samples. It supports the Ballista-side optimization related to DataSketches Rust #391. Both hash steps are retained.

## Scope and observed results

The reference machine was an Apple M2 Max with 64 GB RAM, macOS 15.6.1 arm64, Rust 1.95.0, and protoc 31.1. Both writer binaries used Cargo's `release-nonlto` profile. The measured workload is one local sort-shuffle write from Parquet through completion. It includes input and execution preparation.

| Input | HLL-on baseline median | HLL-on candidate median | Median paired time reduction |
| --- | ---: | ---: | ---: |
| 1,000,000 distinct keys | 56.854 ms | 56.182 ms | 1.25% |
| 80,000 distinct keys | 43.819 ms | 42.983 ms | 2.24% |

Each input has 1,000,000 rows. Each comparison has four warm-up rounds and 32 measured rounds, with all four baseline/candidate and HLL-on/off combinations in every round. The order rotates on a four-round schedule. Each run checks the process exit status and exactly 1,000,000 output rows.

These results characterize these inputs and this machine. They do not establish the improvement for a full distributed SQL query or other platforms. The round-wise bootstrap intervals printed by the comparison script describe the 32 measured rounds for each input. They do not include correlation between rounds or variation between machines and independent run sessions. Subtracting the HLL-off difference is a control comparison, not a direct measurement of HLL CPU time.

Each Parquet input is about 10 MB and was repeatedly read without clearing the OS file cache. No spill was observed. Other input sizes, task concurrency and platforms have not been measured.

## Contents

- `patches/ballista-hll-int64.patch`: the two-file candidate, including its tests.
- `patches/shuffle-benchmark-instrumentation.patch`: return stream errors and print elapsed seconds to six decimal places. Both binaries receive this patch.
- `scripts/prepare-inputs.py`: generate and validate the Parquet files using DuckDB.
- `scripts/compare-shuffle.py`: run the four-arm comparison and save samples and per-run logs.
- `scripts/hll-391-probe.rs`: exploratory in-memory comparison of five hashing loops.
- `samples/writer-unique-final.csv` and `samples/writer-repeated-final.csv`: final writer samples, including warm-up observations.
- `samples/writer-unique-initial.csv` and `samples/writer-repeated-initial.csv`: earlier exploratory candidate samples, provided for auditing the earlier figures. The included candidate patch reproduces the final version.
- `samples/hll-probe-idle.csv`: exploratory loop measurements. This probe does not call the complete production wrapper or its `LazyLock` gate.
- `logs/writer-unique-final.log` and `logs/writer-repeated-final.log`: comparison output, including each run's time and output-row count.
- `logs/writer-unique-initial.log` and `logs/writer-repeated-initial.log`: earlier comparison output.
- `build-record.md`: the saved build settings and binary checksums, assembled after the measurements.
- `sha256sums.txt`: checksums for the attachment's files.

The original per-run stdout logs remain in the local experiment directory. The comparison scripts regenerate them on rerun.

## Generate the input

Use Python 3.11 or newer and DuckDB 1.5.0. Run from this attachment's root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install duckdb==1.5.0
.venv/bin/python scripts/prepare-inputs.py data
```

The generator uses one DuckDB thread, two Int64 columns, deterministic row order and Snappy compression. Column 0 is the partition key; column 1 is a payload.

| File | Rows | Distinct keys | Reference SHA-256 |
| --- | ---: | ---: | --- |
| `unique.parquet` | 1,000,000 | 1,000,000 | `d20939479f7ba48f534320615be2a390254b3eb50d300d8e7c9f02115b33edd5` |
| `repeated.parquet` | 1,000,000 | 80,000 | `00c9c323fdcc40b8b8619878e196f07219f28bbdc3bd17eabd32fff6aeeb029a` |

## Build both versions

Use a fresh clone for this procedure. It applies patches to the clone and leaves it at the candidate revision. The baseline is `a67ca065642fee85207377463b3f20e4d9f1a090`. Install Rust 1.95.0 and ensure protoc is on `PATH` before building.

```bash
git clone https://github.com/apache/datafusion-ballista.git repo
mkdir -p bin
cd repo
git switch --detach a67ca065642fee85207377463b3f20e4d9f1a090
git apply ../patches/shuffle-benchmark-instrumentation.patch
cargo +1.95.0 build --locked --profile release-nonlto \
  -p ballista-benchmarks --bin shuffle_bench
cp target/release-nonlto/shuffle_bench ../bin/shuffle-baseline

git apply ../patches/ballista-hll-int64.patch
cargo +1.95.0 build --locked --profile release-nonlto \
  -p ballista-benchmarks --bin shuffle_bench
cp target/release-nonlto/shuffle_bench ../bin/shuffle-candidate
cd ..
```

These copy commands assume `CARGO_TARGET_DIR` is unset. If a custom target directory is configured, use the binary paths from Cargo's build output. Network access is needed for the initial clone and dependency download.

## Run the comparisons

Wait for builds and other CPU or storage-intensive work to finish. Run from the attachment's root. Each output directory must be new. The benchmark removes its own shuffle output; the script gives each run a temporary directory.

```bash
for input in unique repeated; do
  .venv/bin/python scripts/compare-shuffle.py \
    bin/shuffle-baseline bin/shuffle-candidate "data/$input.parquet" \
    "rerun-$input" --rounds 32 --warmup-rounds 4
done
```

The script sets 200 output partitions, an 8,192-row batch size, one task and HLL precision 12. It parses the wall-clock `write:` line, not the inner `write_time` metric. The latter does not include the upstream HLL updates.

For each input, exclude `warmup=True` rows when recomputing statistics. Join the four arms by `round`, then calculate:

```text
paired HLL-on reduction = 100 * (baseline_on - candidate_on) / baseline_on
adjusted savings = (baseline_on - candidate_on) - (baseline_off - candidate_off)
```

The summary reports medians of those per-round quantities. They are different statistics from differences or ratios of the four arm medians. The bootstrap uses 10,000 resamples of rounds and seed 391.

## Correctness checks

The recorded candidate passed all 591 `ballista-core` library tests. Three targeted byte comparisons passed under each collision feature entry point. The full repository lint script also completed. To rerun:

```bash
cd repo
cargo +1.95.0 test --locked --profile release-nonlto -p ballista-core --lib
cargo +1.95.0 test --locked --profile release-nonlto -p ballista-core \
  --features datafusion/force_hash_collisions --lib public_update
cargo +1.95.0 test --locked --profile release-nonlto -p ballista-core \
  --features force_hash_collisions --lib public_update
RUSTUP_TOOLCHAIN=1.95.0 bash dev/rust_lint.sh
```

The full test suite needs local loopback listeners. The lint script also requires the tools described in the repository's contributor guide.

## Exploratory microbenchmark

The in-memory probe compares loops directly over fixed batches. Its approximately 20–21% time reduction for the 16-value loop informed candidate selection. The writer benchmark measures the implemented production path.

To rerun the probe in the temporary clone:

```bash
mkdir -p repo/ballista/core/examples
cp scripts/hll-391-probe.rs repo/ballista/core/examples/hll_391_probe.rs
cd repo
cargo +1.95.0 run --locked --profile release-nonlto \
  -p ballista-core --example hll_391_probe
```

The probe is experimental scaffolding and is not part of the candidate patch.
