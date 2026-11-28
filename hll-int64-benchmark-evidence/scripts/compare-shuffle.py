import argparse
import csv
import random
import re
import statistics
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


parser = argparse.ArgumentParser()
parser.add_argument("baseline", type=Path)
parser.add_argument("candidate", type=Path)
parser.add_argument("parquet", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--rows", type=int, default=1_000_000)
parser.add_argument("--rounds", type=int, default=20)
parser.add_argument("--warmup-rounds", type=int, default=3)
parser.add_argument("--partitions", type=int, default=200)
parser.add_argument("--memory-limit", type=int)
args = parser.parse_args()

args.output.mkdir(parents=True, exist_ok=False)
arms = [
    ("baseline", args.baseline.resolve(), True),
    ("candidate", args.candidate.resolve(), True),
    ("baseline", args.baseline.resolve(), False),
    ("candidate", args.candidate.resolve(), False),
]
samples = {index: [] for index in range(len(arms))}
order = ((0, 1, 2, 3), (1, 0, 3, 2), (2, 3, 0, 1), (3, 2, 1, 0))

with (args.output / "samples.csv").open("w", newline="") as records:
    writer = csv.writer(records)
    writer.writerow(["round", "warmup", "variant", "hll_enabled", "seconds", "output_rows"])
    for round_index in range(args.rounds + args.warmup_rounds):
        warmup = round_index < args.warmup_rounds
        for index in order[round_index % len(order)]:
            variant, binary, enabled = arms[index]
            stem = f"{round_index:03d}-{variant}-hll-{str(enabled).lower()}"
            with TemporaryDirectory(dir=args.output) as job_dir:
                command = [
                    str(binary),
                    "--input", str(args.parquet.resolve()),
                    "--hash-columns", "0",
                    "--partitions", str(args.partitions),
                    "--batch-size", "8192",
                    "--vcores", "1",
                    "--warmup", "0",
                    "--iterations", "1",
                    "--distinct-count-precision", "12",
                    "--collect-distinct-counts", str(enabled).lower(),
                    "--output-dir", str(Path(job_dir) / "shuffle"),
                ]
                if args.memory_limit is not None:
                    command.extend(["--memory-limit", str(args.memory_limit)])
                result = subprocess.run(
                    command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
                )
            (args.output / f"{stem}.log").write_text(result.stdout)
            result.check_returncode()
            seconds = re.search(r"\bwrite: ([0-9.]+)s", result.stdout)
            rows = re.search(r"(?m)^\s*output_rows: (\d+)\s*$", result.stdout)
            if seconds is None or rows is None or int(rows[1]) != args.rows:
                raise RuntimeError(f"{stem}: missing elapsed time or wrong number of output rows")
            elapsed = float(seconds[1])
            writer.writerow([round_index, warmup, variant, enabled, elapsed, rows[1]])
            records.flush()
            print(f"{stem}: {elapsed:.6f}s, {rows[1]} rows", flush=True)
            if not warmup:
                samples[index].append(elapsed)

for index, (variant, _, enabled) in enumerate(arms):
    values = samples[index]
    median = statistics.median(values)
    mad = statistics.median(abs(value - median) for value in values)
    print(
        f"{variant} HLL={enabled}: median={median:.6f}s "
        f"MAD={mad:.6f}s min={min(values):.6f}s max={max(values):.6f}s"
    )
for offset, enabled in ((0, True), (2, False)):
    paired = [
        100.0 * (baseline - candidate) / baseline
        for baseline, candidate in zip(samples[offset], samples[offset + 1], strict=True)
    ]
    print(f"HLL={enabled}: median paired speedup={statistics.median(paired):.2f}%")

adjusted_ms = [
    1000.0 * ((baseline_on - candidate_on) - (baseline_off - candidate_off))
    for baseline_on, candidate_on, baseline_off, candidate_off in zip(
        *samples.values(), strict=True
    )
]
randomizer = random.Random(391)
bootstrap = sorted(
    statistics.median(randomizer.choices(adjusted_ms, k=len(adjusted_ms)))
    for _ in range(10_000)
)
print(
    f"HLL-adjusted savings: median={statistics.median(adjusted_ms):.3f} ms "
    f"bootstrap 95% interval [{bootstrap[250]:.3f}, {bootstrap[9749]:.3f}] ms"
)
