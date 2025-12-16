#!/usr/bin/env python3
import os
import csv
import argparse
from pathlib import Path

def clean_failure_line(line: str) -> str:
    """
    Clean a NonDex failure line by:
      - Skipping lines that don't contain 'org' (filter out noise).
      - Removing everything from the first '[' OR first space onward,
        including that character itself.
    """
    line = line.strip()
    if "org" not in line:
        return ""

    # Find the earliest unwanted character: '[' or space
    cut_points = [i for i in (line.find('['), line.find(' ')) if i != -1]
    if cut_points:
        cut_index = min(cut_points)
        line = line[:cut_index].rstrip()

    line = line.replace('#', '.')

    return line


def find_nondex_failures(repo_root: Path):
    """
    Yield tuples of:
        (module_name, failures_file_path, lines_from_failures,
         nondexFilter, nondexMode, nondexSeed)
    for every .../Module Path/.nondex/randomName/failures found under repo_root.
    """
    repo_root = repo_root.resolve()

    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirpath = Path(dirpath)
        if dirpath.name == ".nondex":
            try:
                module_path = dirpath.relative_to(repo_root).parent
            except ValueError:
                # .nondex is not actually under repo_root
                continue

            for random_dir in dirpath.iterdir():
                if not random_dir.is_dir():
                    continue

                failures_file = random_dir / "failures"
                config_file = random_dir / "config"

                # defaults if config is missing or field not present
                nondex_filter = None
                nondex_mode = None
                nondex_seed = None

                if config_file.is_file():
                    with config_file.open("r", encoding="utf-8", errors="replace") as cf:
                        for line in cf:
                            line = line.strip()
                            if line.startswith("nondexFilter=") and nondex_filter is None:
                                nondex_filter = line.split("=", 1)[1]
                            elif line.startswith("nondexMode=") and nondex_mode is None:
                                nondex_mode = line.split("=", 1)[1]
                            elif line.startswith("nondexSeed=") and nondex_seed is None:
                                nondex_seed = line.split("=", 1)[1]

                            # once we have all three, no need to keep reading
                            if (
                                nondex_filter is not None
                                and nondex_mode is not None
                                and nondex_seed is not None
                            ):
                                break

                if failures_file.is_file():
                    with failures_file.open("r", encoding="utf-8", errors="replace") as f:
                        lines = [line.rstrip("\n") for line in f]

                    # Yield the nondexFilter, nondexMode, and nondexSeed additionally here:
                    yield (
                        str(module_path),
                        str(failures_file),
                        lines,
                        nondex_filter,
                        nondex_mode,
                        nondex_seed,
                    )

def main():
    parser = argparse.ArgumentParser(description="Collect all NonDex failures into a CSV.")
    parser.add_argument("repo", help="Path to the repo root (e.g. ~/pulsar)")
    parser.add_argument(
        "-o", "--output",
        default="nondex_failures.csv",
        help="Output CSV file (default: nondex_failures.csv)"
    )
    args = parser.parse_args()

    repo_root = Path(os.path.expanduser(args.repo))

    rows = []
    for (
        module_name,
        failures_path,
        lines,
        nondex_filter,
        nondex_mode,
        nondex_seed,
    ) in find_nondex_failures(repo_root):
        for line in lines:
            cleaned = clean_failure_line(line)
            if not cleaned:
                continue
            rows.append({
                "Module Path": module_name,
                "Fully-Qualified Test Name (packageName.ClassName.methodName)": cleaned,
                "failuresFile": failures_path,
                "nondexFilter": nondex_filter,
                "nondexMode": nondex_mode,
                "nondexSeed": nondex_seed,
            })

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as csvfile:
        fieldnames = [
            "Module Path",
            "Fully-Qualified Test Name (packageName.ClassName.methodName)",
            "failuresFile",
            "nondexFilter",
            "nondexMode",
            "nondexSeed",
        ]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {out_path}")

if __name__ == "__main__":
    main()