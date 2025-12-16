#!/usr/bin/env python3
import argparse
import re
from pathlib import Path

ANSI_RE = re.compile(r"\x1B\[[0-9;]*m")

TIME_ANY_RE = re.compile(r"(Time elapsed:\s*)([0-9.]+)(\s*s)")

def strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s)

def normalize_timing(s: str) -> str:
    return TIME_ANY_RE.sub(r"\1<TIME>\3", s)

TEST_HEADER_LINES_PLAIN = ["test="]
BLOCK_END_LINE_PLAIN = "nondexStart=0"

UNIQUE_START_PLAIN = "[INFO] Results:"
UNIQUE_END_PLAIN = "[ERROR] Tests run:"


def is_test_header_start(lines, idx):
    if idx + len(TEST_HEADER_LINES_PLAIN) > len(lines):
        return False
    for offset, expected in enumerate(TEST_HEADER_LINES_PLAIN):
        if strip_ansi(lines[idx + offset]).rstrip("\n") != expected:
            return False
    return True


def block_has_error_tests_run(block_lines):
    for raw in block_lines:
        if strip_ansi(raw).strip().startswith(UNIQUE_END_PLAIN):
            return True
    return False


def extract_unique_region(block_lines):
    start_idx = None
    for i, raw in enumerate(block_lines):
        if strip_ansi(raw).strip() == UNIQUE_START_PLAIN:
            start_idx = i
            break
    if start_idx is None:
        return None

    end_idx = None
    for j in range(start_idx + 1, len(block_lines)):
        if strip_ansi(block_lines[j]).strip().startswith(UNIQUE_END_PLAIN):
            end_idx = j
            break
    if end_idx is None:
        return None

    sig_lines = []
    for l in block_lines[start_idx:end_idx]:
        no_ansi = strip_ansi(l).rstrip("\n")
        normalized = normalize_timing(no_ansi)
        sig_lines.append(normalized)
    return "\n".join(sig_lines)


def process_log(input_path: Path, output_path: Path):
    lines = input_path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)

    seen_signatures = set()
    output_blocks = []

    total_blocks = 0
    failing_blocks = 0

    i = 0
    n = len(lines)
    while i < n:
        if is_test_header_start(lines, i):
            total_blocks += 1
            block = []
            while i < n:
                line = lines[i]
                block.append(line)
                if strip_ansi(line).strip() == BLOCK_END_LINE_PLAIN:
                    i += 1
                    break
                i += 1

            if not block_has_error_tests_run(block):
                continue

            failing_blocks += 1

            sig = extract_unique_region(block)
            if sig is None:
                sig = "\n".join(
                    normalize_timing(strip_ansi(l).rstrip("\n")) for l in block
                )

            if sig not in seen_signatures:
                seen_signatures.add(sig)
                cleaned_block = "".join(strip_ansi(l) for l in block)
                output_blocks.append(cleaned_block)

        else:
            i += 1

    output_path.write_text("\n".join(output_blocks), encoding="utf-8")

    print(f"Total test-like blocks: {total_blocks}")
    print(f"Failing blocks: {failing_blocks}")
    print(f"Unique failing blocks written: {len(output_blocks)}")
    print(f"Wrote to {output_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input_log")
    parser.add_argument("output_log")
    args = parser.parse_args()
    process_log(Path(args.input_log), Path(args.output_log))


if __name__ == "__main__":
    main()
