#!/usr/bin/env python3
"""Search arXiv for academic papers.

Usage:
    python search_arxiv.py "query string"
    python search_arxiv.py --category cs.CL --date-from 2024-01-01 --date-to 2024-12-31 "query"
    python search_arxiv.py --max-results 20 "attention mechanism"
    python search_arxiv.py 1706.03762        # lookup by arXiv ID

Output: JSON array of paper metadata.

Requires: pip install arxiv
"""

from __future__ import annotations

import argparse
import json
import re
import sys

import arxiv


SORT_MAP = {
    "relevance": arxiv.SortCriterion.Relevance,
    "lastUpdatedDate": arxiv.SortCriterion.LastUpdatedDate,
    "submittedDate": arxiv.SortCriterion.SubmittedDate,
}


def _paper_to_dict(paper: arxiv.Result) -> dict:
    return {
        "arxiv_id": paper.get_short_id(),
        "title": paper.title,
        "authors": [a.name for a in paper.authors],
        "abstract": paper.summary,
        "published": paper.published.isoformat() if paper.published else "",
        "updated": paper.updated.isoformat() if paper.updated else "",
        "pdf_url": paper.pdf_url or "",
        "categories": paper.categories,
        "comment": paper.comment or "",
        "journal_ref": paper.journal_ref or "",
        "doi": paper.doi or "",
        "primary_category": paper.primary_category,
    }


def search_by_id(arxiv_id: str) -> list[dict]:
    """Lookup a single paper by arXiv ID."""
    client = arxiv.Client()
    search = arxiv.Search(id_list=[arxiv_id])
    return [_paper_to_dict(r) for r in client.results(search)]


def search_by_query(
    query: str,
    category: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    max_results: int = 10,
    sort_by: str = "relevance",
) -> list[dict]:
    """Search arXiv by query string with optional filters."""
    parts = []

    # Build query
    if any(query.startswith(p) for p in ["ti:", "au:", "abs:", "cat:", "all:"]):
        parts.append(query)
    else:
        parts.append(f'all:"{query}"')

    if category:
        parts.append(f"cat:{category}")

    if date_from or date_to:
        d_from = date_from.replace("-", "") + "0000" if date_from else "000001010000"
        d_to = date_to.replace("-", "") + "2359" if date_to else "999912312359"
        parts.append(f"submittedDate:[{d_from} TO {d_to}]")

    full_query = " AND ".join(parts)
    criterion = SORT_MAP.get(sort_by, arxiv.SortCriterion.Relevance)

    client = arxiv.Client()
    search = arxiv.Search(
        query=full_query,
        max_results=max_results,
        sort_by=criterion,
        sort_order=arxiv.SortOrder.Descending,
    )
    return [_paper_to_dict(r) for r in client.results(search)]


def main():
    parser = argparse.ArgumentParser(description="Search arXiv for academic papers")
    parser.add_argument("query", help="Search query (title, keywords, or arXiv ID)")
    parser.add_argument("--category", "-c", help="arXiv category (e.g., cs.CL, cs.CV, cs.LG)")
    parser.add_argument("--date-from", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--date-to", help="End date (YYYY-MM-DD)")
    parser.add_argument("--max-results", "-n", type=int, default=10, help="Max results (default: 10)")
    parser.add_argument("--sort-by", "-s", default="relevance",
                        choices=["relevance", "lastUpdatedDate", "submittedDate"],
                        help="Sort order (default: relevance)")

    args = parser.parse_args()

    try:
        # If input looks like an arXiv ID, do ID lookup
        if re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", args.query):
            papers = search_by_id(args.query)
        else:
            papers = search_by_query(
                query=args.query,
                category=args.category,
                date_from=args.date_from,
                date_to=args.date_to,
                max_results=args.max_results,
                sort_by=args.sort_by,
            )
        print(json.dumps(papers, indent=2, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
