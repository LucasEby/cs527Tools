#!/usr/bin/env python3
import csv
import argparse
from pathlib import Path


def make_ci_key(project_url: str, module_path: str, fqtn: str):
    """Case-insensitive sort key with consistent normalization."""
    return (
        (project_url or "").strip().casefold(),
        (module_path or "").strip().casefold(),
        (fqtn or "").strip().casefold(),
    )


def load_first_csv(path: Path):
    """Load the filtered NonDex CSV with optional headers."""
    rows = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            module = (row.get("Module Path") or "").strip()
            failure = (row.get("Fully-Qualified Test Name (packageName.ClassName.methodName)") or "").strip()
            rows.append((module, failure, row))
    return rows


def load_idoft_csv_raw(path: Path):
    """Load idoft CSV preserving raw lines."""
    raw_lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    parsed_rows = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            parsed_rows.append(row)
    header = raw_lines[0] if raw_lines else ""
    return header, raw_lines, parsed_rows


def build_existing_keyset(parsed_idoft_rows):
    """Return set of (module_path, fqtn) already in target CSV."""
    pairs = set()
    for row in parsed_idoft_rows:
        module_path = (row.get("Module Path") or "").strip()
        fqtn = (row.get("Fully-Qualified Test Name (packageName.ClassName.methodName)") or "").strip()
        pairs.add((module_path, fqtn))
    return pairs


def build_notes(nondex_seed: str, nondex_mode: str) -> str:
    """Build NonDex note string."""
    parts = []
    if nondex_seed:
        parts.append(f"-DnondexSeed={nondex_seed}")
    if nondex_mode:
        parts.append(f"-DnondexMode={nondex_mode}")
    return " ".join(parts)


def insert_entry_in_order(entries, new_entry):
    """Insert new_entry into entries while preserving relative order."""
    new_key = new_entry["key"]
    for i, entry in enumerate(entries):
        if new_key < entry["key"]:
            entries.insert(i, new_entry)
            return
    entries.append(new_entry)


def main():
    parser = argparse.ArgumentParser(description="Insert missing NonDex rows into Idoft CSV, preserving order.")
    parser.add_argument("first_csv", help="Filtered NonDex CSV")
    parser.add_argument("idoft_csv", help="Idoft CSV (will be updated in-place)")
    parser.add_argument("--project-url", default="https://github.com/apache/pulsar",
                        help="Project URL (default: https://github.com/apache/pulsar)")
    parser.add_argument("--sha-detected", required=True, help="SHA Detected value for missing entries")
    parser.add_argument("--category",
                        help="Category for new rows. If omitted, will use Category from first CSV or default to 'ID'.")
    parser.add_argument("--status",
                        help="Status for new rows. If omitted, uses Status from first CSV or defaults to 'Opened'.")
    parser.add_argument("--pr-link",
                        help="PR link for new rows. Required if status (after resolution) is 'Opened' and none is in CSV.")
    args = parser.parse_args()

    first_path = Path(args.first_csv)
    idoft_path = Path(args.idoft_csv)

    first_rows = load_first_csv(first_path)
    header_line, raw_lines, parsed_idoft_rows = load_idoft_csv_raw(idoft_path)

    entries = []
    for idx, parsed_row in enumerate(parsed_idoft_rows):
        line = raw_lines[idx + 1]
        proj = (parsed_row.get("Project URL") or "").strip()
        mod = (parsed_row.get("Module Path") or "").strip()
        fqtn = (parsed_row.get("Fully-Qualified Test Name (packageName.ClassName.methodName)") or "").strip()
        entries.append({"type": "raw", "key": make_ci_key(proj, mod, fqtn), "line": line})

    existing_pairs = build_existing_keyset(parsed_idoft_rows)
    new_count = 0

    for module, failure_line, raw_row in first_rows:
        pair_key = (module, failure_line)
        if pair_key in existing_pairs:
            continue

        nondex_mode = (raw_row.get("nondexMode") or "").strip()
        nondex_seed = (raw_row.get("nondexSeed") or "").strip()
        notes = build_notes(nondex_seed, nondex_mode)

        if args.category:
            category_val = args.category
        else:
            category_val = (raw_row.get("Category") or "").strip() or "ID"

        row_status = (raw_row.get("Status") or "").strip()
        if row_status:
            status_val = row_status
        elif args.status:
            status_val = args.status
        else:
            status_val = "Opened"

        pr_link_csv = (raw_row.get("PR Link") or "").strip()
        pr_link_val = args.pr_link or pr_link_csv

        if status_val.strip().casefold() == "opened" and not pr_link_val:
            raise ValueError(
                f"Missing PR Link for row: {failure_line} (Module: {module}). "
                f"Provide --pr-link or include 'PR Link' in the first CSV."
            )

        new_values = [
            args.project_url,
            args.sha_detected,
            module,
            failure_line,
            category_val,
            status_val,
            pr_link_val,
            notes,
        ]
        new_line = ",".join(new_values) + "\n"

        new_entry = {
            "type": "new",
            "key": make_ci_key(args.project_url, module, failure_line),
            "line": new_line,
        }
        insert_entry_in_order(entries, new_entry)
        existing_pairs.add(pair_key)
        new_count += 1

    with idoft_path.open("w", encoding="utf-8", newline="") as f:
        f.write(header_line)
        for entry in entries:
            f.write(entry["line"])

    print(f"Inserted {new_count} new rows into {idoft_path}")


if __name__ == "__main__":
    main()
