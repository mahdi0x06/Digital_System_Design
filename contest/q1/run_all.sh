#!/usr/bin/env bash

set -euo pipefail

INPUT_DIR="./test_cases_q1"
OUTPUT_DIR="./offline_submission/"
OPTIMIZER="optimizer6.py"

mkdir -p "$OUTPUT_DIR"

total_start_ns=$(date +%s%N)

for i in $(seq 1 50); do
    input_file="${INPUT_DIR}/test_${i}.aag"
    output_file="${OUTPUT_DIR}/output_${i}.aag"

    if [[ ! -f "$input_file" ]]; then
        echo "Missing input file: $input_file" >&2
        continue
    fi

    echo "Optimizing test_${i}.aag..."
    start_ns=$(date +%s%N)
    python3 "$OPTIMIZER" "$input_file" "$output_file"
    end_ns=$(date +%s%N)
    elapsed_ms=$(((end_ns - start_ns) / 1000000))
    printf 'test_%d.aag finished in %d.%03d seconds\n' "$i" "$((elapsed_ms / 1000))" "$((elapsed_ms % 1000))"
done

total_end_ns=$(date +%s%N)
total_elapsed_ms=$(((total_end_ns - total_start_ns) / 1000000))
printf 'Finished processing test_1 through test_50 in %d.%03d seconds.\n' "$((total_elapsed_ms / 1000))" "$((total_elapsed_ms % 1000))"
