#!/usr/bin/env python3
"""Extract associated papers from a GitHub repository.

Usage:
    python3 extract_github_papers.py https://github.com/google-research/bert
    python3 extract_github_papers.py google-research/bert

Searches README.md, CITATION.bib/cff, and description for arXiv IDs, DOIs, and paper references.
Output: JSON with extracted paper identifiers and metadata.

Uses GitHub REST API + raw.githubusercontent.com directly (no third-party dependency).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
import urllib.error


def parse_repo(input_str: str) -> str:
    """Extract owner/repo from various GitHub URL formats."""
    input_str = input_str.strip().rstrip("/")
    match = re.match(r"https?://github\.com/([^/]+/[^/]+?)(?:/.*)?$", input_str)
    if match:
        return match.group(1)
    if re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", input_str):
        return input_str
    print(f"Error: cannot parse repo from '{input_str}'", file=sys.stderr)
    sys.exit(1)


def _http_get(url: str, accept: str = "application/json") -> str | None:
    """Simple HTTP GET, returns body as string or None on 404."""
    req = urllib.request.Request(url, headers={"User-Agent": "paper-reader-skill/1.0", "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code in (404, 403):
            return None
        raise


def _fetch_raw(repo: str, path: str) -> str | None:
    """Fetch a raw file from GitHub (no API quota cost)."""
    return _http_get(f"https://raw.githubusercontent.com/{repo}/HEAD/{path}")


def extract_arxiv_ids(text: str) -> list[str]:
    patterns = [
        r"arxiv\.org/abs/(\d{4}\.\d{4,5}(?:v\d+)?)",
        r"arxiv\.org/pdf/(\d{4}\.\d{4,5}(?:v\d+)?)",
        r"arXiv[:\s]+(\d{4}\.\d{4,5}(?:v\d+)?)",
        r"\[(\d{4}\.\d{4,5}(?:v\d+)?)\]",
        r"arxiv\.org/abs/([a-z-]+/\d{7}(?:v\d+)?)",
    ]
    ids, seen = [], set()
    for pattern in patterns:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            aid = m.group(1)
            base = re.sub(r"v\d+$", "", aid)
            if base not in seen:
                seen.add(base)
                ids.append(aid)
    return ids


def extract_dois(text: str) -> list[str]:
    dois, seen = [], set()
    for m in re.finditer(r"(?:doi\.org/|DOI[:\s]+)(10\.\d{4,}/[^\s,;\"'>\]]+)", text, re.IGNORECASE):
        doi = m.group(1).rstrip(".")
        if doi not in seen:
            seen.add(doi)
            dois.append(doi)
    return dois


def extract_paper_titles_from_cite(text: str) -> list[str]:
    titles = []
    for m in re.finditer(r"title\s*=\s*[{\"](.+?)[}\"]", text, re.IGNORECASE):
        t = m.group(1).strip().strip("{}")
        if len(t) > 10:
            titles.append(t)
    for m in re.finditer(r"^title:\s*['\"]?(.+?)['\"]?\s*$", text, re.MULTILINE):
        t = m.group(1).strip()
        if len(t) > 10:
            titles.append(t)
    return titles


def extract_papers(repo_input: str) -> dict:
    repo = parse_repo(repo_input)
    result = {
        "repo": repo,
        "repo_url": f"https://github.com/{repo}",
        "arxiv_ids": [],
        "dois": [],
        "paper_titles": [],
        "description": "",
    }

    # 1. Repo metadata (single API call)
    meta_raw = _http_get(f"https://api.github.com/repos/{repo}", "application/vnd.github.v3+json")
    if meta_raw is None:
        result["error"] = f"Repository not found: {repo}"
        return result
    meta = json.loads(meta_raw)
    result["description"] = meta.get("description", "") or ""
    result["stars"] = meta.get("stargazers_count", 0)
    result["language"] = meta.get("language", "")
    result["topics"] = meta.get("topics", [])

    all_text = result["description"] + "\n"

    # 2. README (raw.githubusercontent.com — no API quota)
    for readme in ["README.md", "readme.md", "README.rst"]:
        content = _fetch_raw(repo, readme)
        if content:
            all_text += content + "\n"
            break

    # 3. Citation files
    for cite_file in ["CITATION.bib", "CITATION.cff", "citation.bib", "CITATIONS.bib"]:
        content = _fetch_raw(repo, cite_file)
        if content:
            all_text += content + "\n"
            result["paper_titles"].extend(extract_paper_titles_from_cite(content))

    # 4. Extra locations
    for extra in ["paper/paper.bib", "docs/paper.bib"]:
        content = _fetch_raw(repo, extra)
        if content:
            all_text += content + "\n"
            result["paper_titles"].extend(extract_paper_titles_from_cite(content))

    # 5. Extract identifiers
    result["arxiv_ids"] = extract_arxiv_ids(all_text)
    result["dois"] = extract_dois(all_text)

    # Deduplicate titles
    seen = set()
    result["paper_titles"] = [t for t in result["paper_titles"]
                              if t.lower() not in seen and not seen.add(t.lower())]

    result["total_papers_found"] = len(result["arxiv_ids"]) + len(result["dois"]) + len(result["paper_titles"])
    return result


def main():
    parser = argparse.ArgumentParser(description="Extract paper references from a GitHub repository")
    parser.add_argument("repo", help="GitHub repo URL or owner/repo (e.g., google-research/bert)")
    args = parser.parse_args()

    try:
        result = extract_papers(args.repo)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
