#!/usr/bin/env python3
import csv
import os
import re
import time
from typing import List, Tuple, Optional
import requests

SEARCH_URL = "https://api.github.com/search/code"
QUERY = 'repo:apache/pulsar "import org.apache.pulsar.broker.auth.MockedPulsarServiceBaseTest;"'
PER_PAGE = 100
OUTPUT_CSV = "output.csv"


def github_headers():
    token = os.getenv("GITHUB_TOKEN")
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "pulsar-test-scraper"
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def ensure_csv_header(path: str):
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "is_test_class", "test_file", "package_path", "test_method", "outermost_folder", "file_url"
            ])


def append_row(row: list):
    with open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(row)


def extract_package_and_methods(source: str) -> Tuple[str, List[str]]:
    """Extracts the declared package and public void test methods."""
    package_path = ""
    package_match = re.search(r'^\s*package\s+([a-zA-Z0-9_.]+)\s*;', source, re.MULTILINE)
    if package_match:
        package_path = package_match.group(1)

    method_pattern = re.compile(r'public\s+void\s+([A-Za-z0-9_]+)\s*\(')
    test_methods = method_pattern.findall(source)
    return package_path, test_methods


def outermost_folder_from_path(path: str) -> str:
    parts = path.split("/")
    return parts[0] if parts else ""


def strip_java_extension(name: str) -> str:
    return name[:-5] if name.endswith(".java") else name


def is_test_class_name(name: str) -> bool:
    return name.endswith("Test") or name.endswith("test")


def download_file_from_contents_url(contents_url: str) -> Optional[str]:
    r = requests.get(contents_url, headers=github_headers())
    if r.status_code != 200:
        print(f"[WARN] Could not fetch contents JSON: {contents_url} ({r.status_code})")
        return None
    data = r.json()
    download_url = data.get("download_url")
    if not download_url:
        print(f"[WARN] No download_url in contents JSON for {contents_url}")
        return None
    r2 = requests.get(download_url, headers=github_headers())
    if r2.status_code != 200:
        print(f"[WARN] Could not download file: {download_url} ({r2.status_code})")
        return None
    return r2.text


def scrape():
    ensure_csv_header(OUTPUT_CSV)
    page = 1
    total_rows = 0

    while True:
        params = {"q": QUERY, "per_page": PER_PAGE, "page": page}
        print(f"[INFO] Querying page {page} …")
        resp = requests.get(SEARCH_URL, headers=github_headers(), params=params)
        if resp.status_code != 200:
            print(f"[ERROR] GitHub API returned {resp.status_code}: {resp.text}")
            break

        payload = resp.json()
        items = payload.get("items", [])
        if not items:
            print("[INFO] No more items. Done.")
            break

        for item in items:
            html_url = item.get("html_url")
            contents_api_url = item.get("url")
            path = item.get("path", "")
            filename = item.get("name", "")
            test_file = strip_java_extension(filename)
            is_test = is_test_class_name(test_file)

            print(f"[FILE] {html_url}")

            source = download_file_from_contents_url(contents_api_url)
            if source is None:
                continue

            package_path, test_methods = extract_package_and_methods(source)
            outermost_folder = outermost_folder_from_path(path)

            # if no methods found, still emit one row
            if not test_methods:
                append_row([is_test, test_file, package_path, "", outermost_folder, html_url])
                total_rows += 1
                print("  -> saved (no methods)")
            else:
                for method in test_methods:
                    append_row([is_test, test_file, package_path, method, outermost_folder, html_url])
                    total_rows += 1
                print(f"  -> saved {len(test_methods)} method rows")

            time.sleep(0.2)

        page += 1
        time.sleep(0.5)

    print(f"[INFO] Finished. Total rows written: {total_rows}")


if __name__ == "__main__":
    scrape()
