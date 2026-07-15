#!/usr/bin/env bash

set -euo pipefail

# مسیر پوشه‌ای که فایل run.sh داخل آن قرار دارد
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INPUT_DIR="${SCRIPT_DIR}/test-cases-q4"
OUTPUT_DIR="${SCRIPT_DIR}/offline_submission"
OPTIMIZER="${SCRIPT_DIR}/optimizer.py"

# تعداد تست‌ها
FIRST_TEST=1
LAST_TEST=50

mkdir -p "$OUTPUT_DIR"

if [[ ! -f "$OPTIMIZER" ]]; then
    echo "Error: optimizer file not found:" >&2
    echo "  $OPTIMIZER" >&2
    exit 1
fi

if [[ ! -d "$INPUT_DIR" ]]; then
    echo "Error: input directory not found:" >&2
    echo "  $INPUT_DIR" >&2
    exit 1
fi

# استفاده از Python برای زمان‌گیری، تا روی Linux و macOS قابل اجرا باشد.
now_ns() {
    python3 -c 'import time; print(time.perf_counter_ns())'
}

format_elapsed() {
    local elapsed_ms="$1"

    printf '%d.%03d' \
        "$((elapsed_ms / 1000))" \
        "$((elapsed_ms % 1000))"
}

successful_count=0
failed_count=0
missing_count=0

total_start_ns="$(now_ns)"

for ((i = FIRST_TEST; i <= LAST_TEST; i++)); do
    input_file="${INPUT_DIR}/input${i}.aag"
    output_file="${OUTPUT_DIR}/output${i}.txt"
    error_file="${OUTPUT_DIR}/error${i}.log"

    if [[ ! -f "$input_file" ]]; then
        echo "Missing input file: $input_file" >&2
        ((missing_count += 1))
        continue
    fi

    echo "Optimizing input${i}.txt..."

    start_ns="$(now_ns)"

    if python3 "$OPTIMIZER" \
        < "$input_file" \
        > "$output_file" \
        2> "$error_file"
    then
        end_ns="$(now_ns)"
        elapsed_ms=$(((end_ns - start_ns) / 1000000))

        # در صورت نبود خطا، فایل گزارش خطا حذف می‌شود.
        if [[ ! -s "$error_file" ]]; then
            rm -f "$error_file"
        fi

        printf 'input%d.txt finished in %s seconds -> %s\n' \
            "$i" \
            "$(format_elapsed "$elapsed_ms")" \
            "$output_file"

        ((successful_count += 1))
    else
        end_ns="$(now_ns)"
        elapsed_ms=$(((end_ns - start_ns) / 1000000))

        rm -f "$output_file"

        printf 'input%d.txt failed after %s seconds. Error log: %s\n' \
            "$i" \
            "$(format_elapsed "$elapsed_ms")" \
            "$error_file" >&2

        ((failed_count += 1))
    fi
done

total_end_ns="$(now_ns)"
total_elapsed_ms=$(((total_end_ns - total_start_ns) / 1000000))

echo
echo "========================================"
printf 'Finished in %s seconds.\n' \
    "$(format_elapsed "$total_elapsed_ms")"
printf 'Successful: %d\n' "$successful_count"
printf 'Failed:     %d\n' "$failed_count"
printf 'Missing:    %d\n' "$missing_count"
echo "Output directory: $OUTPUT_DIR"
echo "========================================"

if ((failed_count > 0)); then
    exit 1
fi