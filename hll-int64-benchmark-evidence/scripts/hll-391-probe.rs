use std::hint::black_box;
use std::time::Instant;

use datafusion::arrow::array::{Array, Int64Array};
use datafusion::common::hash_utils::{HLL_RANDOM_STATE, HashValue, create_hashes};
use datasketches::hll::{HllSketch, HllType};

const ROWS: usize = 1_000_000;
const BATCH_SIZE: usize = 8192;
const WARMUP_ROUNDS: usize = 5;
const MEASURED_ROUNDS: usize = 20;

type Update = fn(&mut HllSketch, &Int64Array, &mut Vec<u64>);

fn update_from_hashes(sketch: &mut HllSketch, array: &Int64Array, hashes: &mut [u64]) {
    create_hashes([array as &dyn Array], &HLL_RANDOM_STATE, hashes).unwrap();
    hashes.iter().for_each(|&hash| sketch.update(hash));
}

fn baseline(sketch: &mut HllSketch, array: &Int64Array, hashes: &mut Vec<u64>) {
    hashes.clear();
    hashes.resize(array.len(), 0);
    update_from_hashes(sketch, array, hashes);
}

fn scalar(sketch: &mut HllSketch, array: &Int64Array, _: &mut Vec<u64>) {
    for value in array.values() {
        sketch.update(value.hash_one(&HLL_RANDOM_STATE));
    }
}

fn fused_lanes(sketch: &mut HllSketch, array: &Int64Array, _: &mut Vec<u64>) {
    let (chunks, tail) = array.values().as_chunks::<16>();
    for chunk in chunks {
        let hashes = chunk.map(|value| value.hash_one(&HLL_RANDOM_STATE));
        hashes.into_iter().for_each(|hash| sketch.update(hash));
    }
    for value in tail {
        sketch.update(value.hash_one(&HLL_RANDOM_STATE));
    }
}

fn bounded(sketch: &mut HllSketch, array: &Int64Array, _: &mut Vec<u64>) {
    let mut hashes = [0; 512];
    for offset in (0..array.len()).step_by(hashes.len()) {
        let length = hashes.len().min(array.len() - offset);
        let chunk = array.slice(offset, length);
        update_from_hashes(sketch, &chunk, &mut hashes[..length]);
    }
}

fn retain_buffer(sketch: &mut HllSketch, array: &Int64Array, hashes: &mut Vec<u64>) {
    hashes.resize(array.len(), 0);
    update_from_hashes(sketch, array, hashes);
}

fn measure(
    update: Update,
    batches: &[Int64Array],
    hashes: &mut Vec<u64>,
) -> (f64, Vec<u8>) {
    let mut sketch = HllSketch::new(12, HllType::Hll8).unwrap();
    let start = Instant::now();
    for array in batches {
        update(&mut sketch, black_box(array), black_box(hashes));
    }
    let ns_per_row = start.elapsed().as_secs_f64() * 1e9 / ROWS as f64;
    (ns_per_row, black_box(sketch.serialize()))
}

fn main() {
    let variants: [(&str, Update); 5] = [
        ("baseline", baseline),
        ("scalar", scalar),
        ("fused_lanes", fused_lanes),
        ("bounded", bounded),
        ("retain_buffer", retain_buffer),
    ];
    println!("workload,round,warmup,variant,ns_per_row");
    for (workload, distinct) in [("unique", ROWS), ("repeated", 80_000)] {
        let values: Vec<_> = (0..ROWS)
            .map(|row| ((row % distinct) as i64 * 104729 + 17041) % 2_147_483_647)
            .collect();
        let batches: Vec<_> = values
            .chunks(BATCH_SIZE)
            .map(|chunk| Int64Array::from(chunk.to_vec()))
            .collect();
        let mut hashes = vec![0; BATCH_SIZE];
        let (_, expected) = measure(baseline, &batches, &mut hashes);
        for round in 0..(WARMUP_ROUNDS + MEASURED_ROUNDS) {
            for step in 0..variants.len() {
                let (variant, update) = variants[(round + step) % variants.len()];
                let (ns_per_row, bytes) = measure(update, &batches, &mut hashes);
                assert_eq!(bytes, expected, "{workload}: {variant}");
                println!(
                    "{workload},{round},{},{variant},{ns_per_row:.4}",
                    round < WARMUP_ROUNDS
                );
            }
        }
    }
}
