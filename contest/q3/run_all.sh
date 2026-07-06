#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INPUT_DIR="./test_cases_q3"
OUTPUT_DIR="./offline_submission_3/"
OPTIMIZER="./optimizer.py"

mkdir -p "$OUTPUT_DIR"

total_start_ns=$(date +%s%N)

for i in $(seq 1 50); do
    input_file="${INPUT_DIR}/input${i}.txt"
    output_file="${OUTPUT_DIR}/output${i}.txt"

    if [[ ! -f "$input_file" ]]; then
        echo "Missing input file: $input_file" >&2
        continue
    fi

    echo "Optimizing input${i}.txt..."
    start_ns=$(date +%s%N)
    python3 "$OPTIMIZER" < "$input_file" > "$output_file"
    end_ns=$(date +%s%N)

    elapsed_ms=$(((end_ns - start_ns) / 1000000))
    printf 'input%d.txt finished in %d.%03d seconds -> %s\n' \
        "$i" "$((elapsed_ms / 1000))" "$((elapsed_ms % 1000))" "$output_file"
done

total_end_ns=$(date +%s%N)
total_elapsed_ms=$(((total_end_ns - total_start_ns) / 1000000))
printf 'Finished processing input1.txt through input50.txt in %d.%03d seconds.\n' \
    "$((total_elapsed_ms / 1000))" "$((total_elapsed_ms % 1000))"
