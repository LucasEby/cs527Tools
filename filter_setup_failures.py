#!/usr/bin/env python3
import csv
from pathlib import Path
import argparse

def extract_class_name(failure_line: str) -> str:
    """Return the part of Fully-Qualified Test Name (packageName.ClassName.methodName) before the '#' symbol."""
    return failure_line.rsplit(".", 1)[0] if "." in failure_line else failure_line

def main():
    parser = argparse.ArgumentParser(description="Filter out setup-related and duplicate NonDex failures.")
    parser.add_argument("input_csv", help="Path to the original nondex_failures.csv")
    parser.add_argument(
        "-o", "--output_csv",
        default="nondex_failures_filtered.csv",
        help="Path to save the filtered CSV (default: nondex_failures_filtered.csv)"
    )
    args = parser.parse_args()

    input_path = Path(args.input_csv)
    output_path = Path(args.output_csv)

    with input_path.open("r", encoding="utf-8", newline="") as infile:
        reader = list(csv.DictReader(infile))
        if not reader:
            print("Input CSV is empty, nothing to process.")
            return

        setup_failures = set()
        for row in reader:
            failure_line = row.get("Fully-Qualified Test Name (packageName.ClassName.methodName)", "").strip()
            if failure_line.endswith(".setup"):
                module = row.get("Module Path", "").strip()
                class_name = extract_class_name(failure_line)
                setup_failures.add((module, class_name))

        print(f"Identified {len(setup_failures)} setup failure classes to remove.")

        seen = set()
        filtered_rows = []
        for row in reader:
            module = row.get("Module Path", "").strip()
            failure_line = row.get("Fully-Qualified Test Name (packageName.ClassName.methodName)", "").strip()
            class_name = extract_class_name(failure_line)

            if (module, class_name) in setup_failures:
                continue

            key = (module, failure_line)
            if key in seen:
                continue
            seen.add(key)

            filtered_rows.append(row)

    with output_path.open("w", encoding="utf-8", newline="") as outfile:
        writer = csv.DictWriter(outfile, fieldnames=reader[0].keys())
        writer.writeheader()
        writer.writerows(filtered_rows)

    removed = len(reader) - len(filtered_rows)
    print(f"Removed {removed} rows (setup failures + duplicates). Wrote {len(filtered_rows)} rows to {output_path}")

if __name__ == "__main__":
    main()
