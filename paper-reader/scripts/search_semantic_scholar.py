#!/usr/bin/env python3
"""Search Semantic Scholar for paper metadata and citations.

Usage:
    python3 search_semantic_scholar.py "attention is all you need"
    python3 search_semantic_scholar.py --paper-id "arXiv:1706.03762"
    python3 search_semantic_scholar.py --citations --references "transformer"

Output: JSON with paper metadata including citation counts, TLDR, venue, etc.

Note: No API key needed for basic usage (rate limit: 100 requests per 5 minutes).
Uses Semantic Scholar API directly via urllib (no third-party dependency).
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
import urllib.parse
import urllib.error


S2_API_BASE = "https://api.semanticscholar.org/graph/v1"
DEFAULT_FIELDS = "paperId,title,authors,year,venue,citationCount,influentialCitationCount,tldr,abstract,externalIds,url,referenceCount,fieldsOfStudy,publicationDate"


def _api_get(url: str) -> dict | list | None:
    """Make a Semantic Scholar API request."""
    req = urllib.request.Request(url, headers={"User-Agent": "paper-reader-skill/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {"error": "Rate limited. Semantic Scholar allows 100 requests per 5 minutes. Please wait and retry."}
        if e.code == 404:
            return {"error": f"Not found (HTTP 404)"}
        raise


def _format_paper(paper: dict) -> dict:
    """Format a single paper's data."""
    authors = [a.get("name", "") for a in paper.get("authors", [])]
    tldr = paper.get("tldr")
    tldr_text = tldr.get("text", "") if isinstance(tldr, dict) else ""
    return {
        "paperId": paper.get("paperId"),
        "title": paper.get("title"),
        "authors": authors,
        "year": paper.get("year"),
        "venue": paper.get("venue"),
        "citationCount": paper.get("citationCount"),
        "influentialCitationCount": paper.get("influentialCitationCount"),
        "referenceCount": paper.get("referenceCount"),
        "tldr": tldr_text,
        "abstract": paper.get("abstract"),
        "externalIds": paper.get("externalIds"),
        "url": paper.get("url"),
        "fieldsOfStudy": paper.get("fieldsOfStudy"),
        "publicationDate": paper.get("publicationDate"),
    }


def search_papers(query: str, limit: int = 5) -> list:
    params = urllib.parse.urlencode({"query": query, "limit": limit, "fields": DEFAULT_FIELDS})
    data = _api_get(f"{S2_API_BASE}/paper/search?{params}")
    if isinstance(data, dict) and "error" in data:
        return data
    return [_format_paper(p) for p in data.get("data", [])]


def get_paper_by_id(paper_id: str) -> dict:
    encoded_id = urllib.parse.quote(paper_id, safe=":")
    data = _api_get(f"{S2_API_BASE}/paper/{encoded_id}?fields={DEFAULT_FIELDS}")
    if isinstance(data, dict) and "error" in data:
        return data
    return _format_paper(data)


def get_citations(paper_id: str, limit: int = 10) -> list:
    encoded_id = urllib.parse.quote(paper_id, safe=":")
    data = _api_get(f"{S2_API_BASE}/paper/{encoded_id}/citations?fields=title,authors,year,venue,citationCount&limit={limit}")
    if isinstance(data, dict) and "error" in data:
        return data
    return [{"title": c["citingPaper"].get("title"), "authors": [a.get("name","") for a in c["citingPaper"].get("authors",[])],
             "year": c["citingPaper"].get("year"), "venue": c["citingPaper"].get("venue"),
             "citationCount": c["citingPaper"].get("citationCount")}
            for c in data.get("data", []) if c.get("citingPaper", {}).get("title")]


def get_references(paper_id: str, limit: int = 10) -> list:
    encoded_id = urllib.parse.quote(paper_id, safe=":")
    data = _api_get(f"{S2_API_BASE}/paper/{encoded_id}/references?fields=title,authors,year,venue,citationCount&limit={limit}")
    if isinstance(data, dict) and "error" in data:
        return data
    return [{"title": r["citedPaper"].get("title"), "authors": [a.get("name","") for a in r["citedPaper"].get("authors",[])],
             "year": r["citedPaper"].get("year"), "venue": r["citedPaper"].get("venue"),
             "citationCount": r["citedPaper"].get("citationCount")}
            for r in data.get("data", []) if r.get("citedPaper", {}).get("title")]


def main():
    parser = argparse.ArgumentParser(description="Search Semantic Scholar for paper metadata")
    parser.add_argument("query", nargs="?", default="", help="Search query or paper title")
    parser.add_argument("--paper-id", "-p", help="Direct paper ID lookup (arXiv:ID, DOI:..., or S2 ID)")
    parser.add_argument("--citations", action="store_true", help="Also fetch citing papers")
    parser.add_argument("--references", action="store_true", help="Also fetch referenced papers")
    parser.add_argument("--limit", "-n", type=int, default=5, help="Max results (default: 5)")

    args = parser.parse_args()

    try:
        result = {}
        if args.paper_id:
            result["paper"] = get_paper_by_id(args.paper_id)
            paper_id = args.paper_id
        else:
            papers = search_papers(args.query, limit=args.limit)
            result["papers"] = papers
            paper_id = papers[0]["paperId"] if isinstance(papers, list) and papers and papers[0].get("paperId") else None

        if args.citations and paper_id:
            result["citations"] = get_citations(paper_id, limit=args.limit)
        if args.references and paper_id:
            result["references"] = get_references(paper_id, limit=args.limit)

        print(json.dumps(result, indent=2, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
