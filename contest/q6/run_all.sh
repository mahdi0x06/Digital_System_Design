#!/usr/bin/env bash

set -euo pipefail

# رفتن به پوشه‌ای که همین فایل اسکریپت داخل آن قرار دارد
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INPUT_DIR="./test-cases-q6"
OUTPUT_DIR="./offline_submission"
OPTIMIZER="./optimizer.py"

FIRST_TEST=1
LAST_TEST=50

mkdir -p "$OUTPUT_DIR"

if [[ ! -f "$OPTIMIZER" ]]; then
    echo "Error: optimizer file not found: $OPTIMIZER" >&2
    exit 1
fi

if [[ ! -d "$INPUT_DIR" ]]; then
    echo "Error: input directory not found: $INPUT_DIR" >&2
    exit 1
fi

# استفاده از Python برای زمان‌گیری، چون date +%s%N روی بعضی نسخه‌های macOS
# به‌درستی پشتیبانی نمی‌شود.
get_time_ns() {
    python3 -c 'import time; print(time.perf_counter_ns())'
}

total_start_ns="$(get_time_ns)"

processed_count=0
failed_count=0
missing_count=0

for i in $(seq "$FIRST_TEST" "$LAST_TEST"); do
    input_file="${INPUT_DIR}/input${i}.txt"
    output_file="${OUTPUT_DIR}/output${i}.txt"
    error_file="${OUTPUT_DIR}/error${i}.log"

    if [[ ! -f "$input_file" ]]; then
        echo "Missing input file: $input_file" >&2
        missing_count=$((missing_count + 1))
        continue
    fi

    echo "Routing input${i}.txt..."

    start_ns="$(get_time_ns)"

    if python3 "$OPTIMIZER" < "$input_file" > "$output_file" 2> "$error_file"; then
        end_ns="$(get_time_ns)"
        elapsed_ms=$(((end_ns - start_ns) / 1000000))

        printf 'input%d.txt finished in %d.%03d seconds -> %s\n' \
            "$i" \
            "$((elapsed_ms / 1000))" \
            "$((elapsed_ms % 1000))" \
            "$output_file"

        # اگر خطایی ثبت نشده، فایل log خالی حذف می‌شود.
        if [[ ! -s "$error_file" ]]; then
            rm -f "$error_file"
        fi

        processed_count=$((processed_count + 1))
    else
        end_ns="$(get_time_ns)"
        elapsed_ms=$(((end_ns - start_ns) / 1000000))

        printf 'input%d.txt failed after %d.%03d seconds. See: %s\n' \
            "$i" \
            "$((elapsed_ms / 1000))" \
            "$((elapsed_ms % 1000))" \
            "$error_file" >&2

        # خروجی ناقص یا نامعتبر حذف می‌شود.
        rm -f "$output_file"
        failed_count=$((failed_count + 1))
    fi
done

total_end_ns="$(get_time_ns)"
total_elapsed_ms=$(((total_end_ns - total_start_ns) / 1000000))

echo
printf 'Finished in %d.%03d seconds.\n' \
    "$((total_elapsed_ms / 1000))" \
    "$((total_elapsed_ms % 1000))"

printf 'Successful: %d | Failed: %d | Missing: %d\n' \
    "$processed_count" "$failed_count" "$missing_count"

if ((failed_count > 0)); then
    exit 1
fi