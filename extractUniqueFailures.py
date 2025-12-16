#!/usr/bin/env python3
import argparse
import re
from pathlib import Path

ANSI_RE = re.compile(r"\x1B\[[0-9;]*m")

def strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s)

TEST_HEADER_LINES_PLAIN = ["test="]
BLOCK_END_LINE_PLAIN = "nondexStart=0"

UNIQUE_START_PLAIN = "[INFO] Results:"
UNIQUE_END_PLAIN = "[ERROR] Tests run:"
ignores = [
    "Servlet",
    "org.apache.pulsar.broker.loadbalance.extensions.scheduler.TransferShedderTest",
    "org.apache.pulsar.client.impl.schema.SchemaInfoTest#testSchemaInfoToString",
    "org.apache.pulsar.docs.tools.CmdGenerateDocsTest#testGenerateDocs",
]


def is_test_header_start(lines, idx):
    if idx + len(TEST_HEADER_LINES_PLAIN) > len(lines):
        return False
    for offset, expected in enumerate(TEST_HEADER_LINES_PLAIN):
        line_plain = strip_ansi(lines[idx + offset]).rstrip("\n")
        if line_plain != expected:
            return False
    return True


def block_has_error_tests_run(block_lines):
    for raw in block_lines:
        if strip_ansi(raw).strip().startswith(UNIQUE_END_PLAIN):
            return True
    return False


def block_has_servlet(block_lines):
    """Ignore blocks that mention Servlet anywhere (case-insensitive)."""
    for raw in block_lines:
        for ignore_this in ignores:
            if ignore_this.lower() in strip_ansi(raw).lower():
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

    plain_lines = [strip_ansi(l).rstrip("\n") for l in block_lines[start_idx:end_idx]]
    return "\n".join(plain_lines)


def process_folder(input_folder: Path, output_path: Path):
    seen_signatures = set()
    output_blocks = []

    total_blocks = 0
    failing_blocks = 0
    skipped_servlet = 0

    for log_path in sorted(input_folder.glob("*.log")):
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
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

                if block_has_servlet(block):
                    skipped_servlet += 1
                    continue

                if not block_has_error_tests_run(block):
                    continue

                failing_blocks += 1

                sig = extract_unique_region(block)
                if sig is None:
                    sig = "".join(strip_ansi(l) for l in block)

                if sig not in seen_signatures:
                    seen_signatures.add(sig)
                    output_blocks.append("".join(block))

            else:
                i += 1

    output_path.write_text("\n".join(output_blocks), encoding="utf-8")

    print(f"Scanned folder: {input_folder}")
    print(f"Total test-like blocks: {total_blocks}")
    print(f"Failing blocks (non-Servlet): {failing_blocks}")
    print(f"Skipped blocks containing 'Servlet': {skipped_servlet}")
    print(f"Unique failing blocks written: {len(output_blocks)}")
    print(f"Wrote to {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Deduplicate NonDex failing tests across all .log files in a folder, ignoring Servlet-related blocks."
    )
    parser.add_argument("input_folder", help="Folder containing .log files (non-recursive)")
    parser.add_argument("output_log", help="Path to write deduplicated summary")
    args = parser.parse_args()

    process_folder(Path(args.input_folder), Path(args.output_log))


if __name__ == "__main__":
    main()
