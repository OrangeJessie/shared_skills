#!/usr/bin/env python3
"""Download a paper PDF from arXiv.

Usage:
    python fetch_paper_pdf.py 1706.03762
    python fetch_paper_pdf.py https://arxiv.org/abs/1706.03762

Output: Prints the path to the downloaded PDF file.

Requires: pip install arxiv
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile

import arxiv


def extract_arxiv_id(input_str: str) -> str:
    """Extract arXiv ID from various input formats."""
    input_str = input_str.strip()

    # Direct arXiv ID
    if re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", input_str):
        return input_str

    # URL formats
    for pattern in [
        r"arxiv\.org/(?:abs|pdf|e-print)/(\d{4}\.\d{4,5}(?:v\d+)?)",
        r"arxiv\.org/(?:abs|pdf)/([a-z-]+/\d{7}(?:v\d+)?)",
    ]:
        match = re.search(pattern, input_str)
        if match:
            return match.group(1)

    # Old-style IDs
    if re.match(r"^[a-z-]+/\d{7}(v\d+)?$", input_str):
        return input_str

    return input_str


def download_pdf(arxiv_id_or_url: str, output_dir: str | None = None) -> str:
    """Download PDF using the arxiv library and return the file path."""
    aid = extract_arxiv_id(arxiv_id_or_url)

    if output_dir is None:
        output_dir = os.path.join(tempfile.gettempdir(), "paper-reader")
    os.makedirs(output_dir, exist_ok=True)

    safe_id = aid.replace("/", "_")
    output_path = os.path.join(output_dir, f"{safe_id}.pdf")

    # Skip if already downloaded
    if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
        print(f"Already downloaded: {output_path}", file=sys.stderr)
        print(output_path)
        return output_path

    # Use arxiv library to fetch and download
    client = arxiv.Client()
    search = arxiv.Search(id_list=[aid])
    results = list(client.results(search))

    if not results:
        print(f"Error: paper not found: {aid}", file=sys.stderr)
        sys.exit(1)

    paper = results[0]
    print(f"Downloading: {paper.title}", file=sys.stderr)

    # arxiv library downloads to dirpath with a generated filename; we rename after
    downloaded = paper.download_pdf(dirpath=output_dir, filename=f"{safe_id}.pdf")
    print(f"Downloaded to {downloaded}", file=sys.stderr)
    print(downloaded)
    return str(downloaded)


def main():
    parser = argparse.ArgumentParser(description="Download a paper PDF from arXiv")
    parser.add_argument("input", help="arXiv ID (e.g., 1706.03762) or arXiv URL")
    parser.add_argument("--output-dir", "-o", help="Output directory (default: system temp dir)")

    args = parser.parse_args()

    try:
        download_pdf(args.input, args.output_dir)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
