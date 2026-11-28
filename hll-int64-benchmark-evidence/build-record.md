# Saved build record

This record was assembled from the retained local files and build logs after the experiments. Binary checksums were not recorded with each individual sample. This record identifies the binaries retained for this experiment; it does not retrospectively add per-sample provenance.

| Item | Value |
| --- | --- |
| Ballista base | `a67ca065642fee85207377463b3f20e4d9f1a090` |
| Cargo profile | `release-nonlto` |
| Command | `cargo build --locked --offline --profile release-nonlto -p ballista-benchmarks --bin shuffle_bench` |
| Benchmark features | Default features, including `mimalloc` |
| Platform | Apple M2 Max, 64 GB, macOS 15.6.1 arm64 |
| Rust | 1.95.0 |
| protoc | 31.1 |
| DataFusion | 56.0.0 |
| DataSketches | 0.6.0 |

Both builds used the same instrumentation patch. The final candidate additionally used the included HLL patch. No Cargo dependency or profile change was part of the candidate.

| Retained artifact | SHA-256 |
| --- | --- |
| `Cargo.lock` | `85e80bf3475d27fca34b5ca4e7e082995e709fe5b9fb875b87756fef65e99843` |
| Instrumentation patch | `d8518396bc178caa34d903175a7f2ed938006de45817147d9e91dcab5d265483` |
| Final candidate patch | `67f8f31109552551869e9bf2cc02a7807593fba7c7cebd5cdfa04307d8fe9330` |
| Baseline executable | `7beea4f1911b35cccb6316693d8263897cb4b67b1cb6947c2c366d8c39865ecb` |
| Final candidate executable | `2e0d68cb4941ef47dfe92e3ec7f4df51c4e5a39befcbb04822625b3c91ff5b39` |

Executables and toolchains are not included in this attachment. The README gives build commands using the pinned base and supplied patches.

The original local build logs are `baseline-offline.log`, `candidate-release-build.log` and `candidate-final-release-build.log`. Final validation logs are `candidate-final-core-tests.log`, `dependency-collisions-tests.log`, `forwarded-collisions-tests.log` and `candidate-final-rust-lint-host.log`.

Each measured writer invocation checked successful completion and the reported output-row count. It did not assert a nonempty sketch or log a fast-path hit. Those properties were verified through source tracing and separate correctness tests.
