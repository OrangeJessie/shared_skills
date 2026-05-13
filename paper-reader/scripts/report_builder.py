#!/usr/bin/env python3
"""Fixed-module HTML report builder for the paper-reader skill.

The intent is to make every paper-reader report look and behave the same:
read the paper, fill a small content spec, then render a standalone HTML file.

Typical CLI usage:

    python3 scripts/report_builder.py report_spec.json --output report.html
    python3 scripts/report_builder.py --demo single --output /tmp/single_demo.html
    python3 scripts/report_builder.py --demo multi --output /tmp/multi_demo.html

Typical Python usage:

    from report_builder import render_report_from_spec, screenshot_figure, latex_formula, method_item

    spec = {
        "mode": "single",
        "title": "Paper title",
        "brand": "Paper Reader · Short Name",
        "pills": [{"text": "arXiv:2602.10445v2", "tone": "indigo"}],
        "lead": "One reader-facing paragraph.",
        "metadata": [{"label": "作者", "value": "Authors"}],
        "tldr": ["First TL;DR line.", "Second TL;DR line."],
        "metrics": [{"value": "+4.62%", "label": "Primary result"}],
        "sections": [
            {
                "id": "method",
                "title": "方法机制",
                "lead": "What this section explains.",
                "blocks": [
                    terms_block([
                        method_item(
                            "Named improvement",
                            ["Explain the failure mode and why this change fixes it."],
                            formulas=[latex_formula(r"L(\\theta)=\\sum_i x_i", note="Put equations beside the improvement they define.")],
                            figures=[screenshot_figure("/abs/path/figure.png", "Original Figure 1", "Caption", "Interpretation")],
                        )
                    ])
                ],
            }
        ],
    }
    html = render_report_from_spec(spec)
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import re
import sys
from pathlib import Path
from typing import Any, Iterable


SKILL_ROOT = Path(__file__).resolve().parents[1]


def pill(text: str, tone: str = "slate") -> dict[str, str]:
    return {"text": text, "tone": tone}


def metric(value: str, label: str) -> dict[str, str]:
    return {"value": value, "label": label}


def meta(label: str, value: Any) -> dict[str, Any]:
    return {"label": label, "value": value}


def prose(items: Iterable[Any], title: str | None = None, muted: bool = True) -> dict[str, Any]:
    block: dict[str, Any] = {"type": "prose", "items": list(items), "muted": muted}
    if title:
        block["title"] = title
    return block


def note(items: Iterable[Any], title: str | None = None, tone: str = "info") -> dict[str, Any]:
    block: dict[str, Any] = {"type": "note", "items": list(items), "tone": tone}
    if title:
        block["title"] = title
    return block


def latex_formula(latex: str, note: Any | None = None, title: str | None = None) -> dict[str, Any]:
    block: dict[str, Any] = {"type": "formula", "latex": latex}
    if note:
        block["note"] = note
    if title:
        block["title"] = title
    return block


def screenshot_figure(
    path: str,
    title: str,
    caption: Any,
    analysis: Any,
    *,
    alt: str | None = None,
    source_page: str | int | None = None,
    width: str | None = None,
) -> dict[str, Any]:
    """Return a default paper screenshot figure block.

    Images are embedded as base64 data URIs by the renderer. The default
    source_kind is intentionally "screenshot" so reports do not drift into
    arbitrary decorative images.
    """

    block: dict[str, Any] = {
        "type": "figure",
        "path": path,
        "title": title,
        "caption": caption,
        "analysis": analysis,
        "source_kind": "screenshot",
        "alt": alt or title,
    }
    if source_page is not None:
        block["source_page"] = str(source_page)
    if width:
        block["width"] = width
    return block


def result_table(columns: list[Any], rows: list[list[Any]], title: str | None = None) -> dict[str, Any]:
    block: dict[str, Any] = {"type": "table", "columns": columns, "rows": rows}
    if title:
        block["title"] = title
    return block


def term(name: str, details: Iterable[Any]) -> dict[str, Any]:
    return {"term": name, "details": list(details)}


def method_item(
    name: str,
    paragraphs: Iterable[Any] | str | None = None,
    *,
    formulas: Iterable[Any] | Any | None = None,
    figures: Iterable[Any] | Any | None = None,
    blocks: Iterable[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return a mechanism item with its explanation, equations, and figures colocated."""

    details: list[Any] = []
    if paragraphs:
        if isinstance(paragraphs, (str, dict)):
            details.append(paragraphs)
        else:
            details.extend(list(paragraphs))

    def as_list(value: Iterable[Any] | Any | None) -> list[Any]:
        if not value:
            return []
        if isinstance(value, dict) or isinstance(value, str):
            return [value]
        return list(value)

    for formula in as_list(formulas):
        details.append(latex_formula(formula) if isinstance(formula, str) else formula)
    details.extend(as_list(figures))
    if blocks:
        details.extend(list(blocks))
    return term(name, details)


def terms_block(items: Iterable[dict[str, Any]], title: str | None = None) -> dict[str, Any]:
    block: dict[str, Any] = {"type": "terms", "items": list(items)}
    if title:
        block["title"] = title
    return block


def mini_grid(items: Iterable[dict[str, Any]], columns: int = 3) -> dict[str, Any]:
    return {"type": "mini_grid", "items": list(items), "columns": columns}


def paper_card(
    key: str,
    title: str,
    pills: list[Any],
    summary: Any,
    *,
    mechanisms: list[dict[str, Any]] | None = None,
    blocks: list[dict[str, Any]] | None = None,
    caveats: list[Any] | None = None,
) -> dict[str, Any]:
    card: dict[str, Any] = {
        "key": key,
        "title": title,
        "pills": pills,
        "summary": summary,
    }
    if mechanisms:
        card["mechanisms"] = mechanisms
    if blocks:
        card["blocks"] = blocks
    if caveats:
        card["caveats"] = caveats
    return card


REPORT_CSS = r"""
  :root {
    --bg: #f7f8fb;
    --paper: #ffffff;
    --ink: #111827;
    --sub: #475569;
    --muted: #64748b;
    --line: #dbe3ee;
    --line-2: #edf1f6;
    --indigo: #4f46e5;
    --cyan: #0e7490;
    --green: #047857;
    --amber: #b45309;
    --rose: #be123c;
    --shadow: 0 16px 44px rgba(15, 23, 42, 0.08);
  }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: Inter, "Noto Sans SC", "PingFang SC", "Microsoft YaHei", system-ui, -apple-system, sans-serif;
    line-height: 1.65;
    -webkit-font-smoothing: antialiased;
  }
  a { color: #3730a3; text-decoration-thickness: 1px; text-underline-offset: 3px; }
  .nav {
    position: sticky;
    top: 0;
    z-index: 30;
    background: rgba(247, 248, 251, 0.88);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--line);
  }
  .nav-inner {
    max-width: 1180px;
    margin: 0 auto;
    padding: 12px 24px;
    display: flex;
    align-items: center;
    gap: 18px;
  }
  .brand { display: flex; align-items: center; gap: 10px; min-width: max-content; font-weight: 850; }
  .brand-mark { width: 24px; height: 24px; border-radius: 6px; background: linear-gradient(135deg, var(--indigo), var(--cyan)); }
  .nav-links { margin-left: auto; display: flex; flex-wrap: wrap; gap: 4px; }
  .nav-links a { text-decoration: none; color: var(--sub); font-size: 13px; padding: 6px 9px; border-radius: 6px; }
  .nav-links a:hover { background: #eef2ff; color: #3730a3; }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 0 24px; }
  .hero { padding: 42px 0 28px; }
  .hero-card {
    border: 1px solid var(--line);
    border-radius: 8px;
    background:
      linear-gradient(120deg, rgba(79, 70, 229, 0.12), rgba(14, 116, 144, 0.10) 48%, rgba(4, 120, 87, 0.10)),
      var(--paper);
    box-shadow: var(--shadow);
    padding: 32px;
  }
  .multi-hero { padding: 44px 0 22px; }
  .multi-hero h1 {
    margin: 0;
    font-size: clamp(36px, 5vw, 64px);
    line-height: 1.04;
    letter-spacing: 0;
    font-weight: 900;
  }
  .heading-grad {
    background: linear-gradient(100deg, #0f172a 0%, #4f46e5 52%, #0891b2 100%);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
  }
  .eyebrow { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
  .pill { display: inline-flex; align-items: center; border-radius: 999px; padding: 4px 10px; font-size: 12px; font-weight: 800; letter-spacing: 0; white-space: nowrap; }
  .pill-indigo { background: #eef2ff; color: #4338ca; }
  .pill-cyan { background: #ecfeff; color: #0e7490; }
  .pill-green { background: #ecfdf5; color: #047857; }
  .pill-ok { background: #ecfdf5; color: #047857; }
  .pill-amber { background: #fffbeb; color: #b45309; }
  .pill-rose { background: #fff1f2; color: #be123c; }
  .pill-slate { background: #f1f5f9; color: #334155; }
  h1 {
    margin: 0;
    font-size: clamp(34px, 5.2vw, 64px);
    line-height: 1.04;
    letter-spacing: 0;
  }
  .hero-lead { max-width: 970px; margin: 18px 0 0; color: var(--sub); font-size: 19px; line-height: 1.75; }
  .ink-muted { color: var(--sub); }
  .hero-grid { display: grid; grid-template-columns: 1.25fr .75fr; gap: 18px; margin-top: 24px; }
  .meta-panel, .take-panel, .section-card, .figure-block, .card {
    background: var(--paper);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: var(--shadow);
  }
  .card { padding: 18px; }
  .issue { border-left: 4px solid var(--cyan); background: #f8fbff; }
  .meta-panel { padding: 0; overflow: hidden; }
  .meta-row { display: grid; grid-template-columns: 130px 1fr; gap: 14px; padding: 13px 16px; border-bottom: 1px solid var(--line-2); }
  .meta-row:last-child { border-bottom: 0; }
  .meta-label { color: var(--muted); font-size: 12px; font-weight: 850; text-transform: uppercase; letter-spacing: .04em; }
  .meta-value { color: var(--ink); font-size: 14px; }
  .take-panel { padding: 18px; }
  .take-panel h2 { margin: 0 0 10px; font-size: 17px; }
  .take-panel p { margin: 0; color: var(--sub); font-size: 15px; }
  .tldr-lines { display: grid; gap: 6px; margin: 0; }
  .tldr-line { margin: 0; color: var(--sub); line-height: 1.65; font-weight: 400; }
  .metric-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 18px; }
  .metric {
    border: 1px solid var(--line);
    border-radius: 8px;
    background: #fbfdff;
    padding: 14px;
  }
  .metric .value { font-size: 24px; font-weight: 900; letter-spacing: 0; line-height: 1.2; }
  .metric .label { margin-top: 4px; color: var(--sub); font-size: 13px; line-height: 1.45; }
  section { padding: 34px 0; scroll-margin-top: 76px; }
  .section-head { display: flex; align-items: flex-start; gap: 14px; margin-bottom: 14px; }
  .sec-no { color: #9aa9ff; font-size: 20px; font-weight: 900; font-variant-numeric: tabular-nums; line-height: 1.2; }
  h2 { margin: 0; font-size: clamp(28px, 3.4vw, 42px); line-height: 1.15; letter-spacing: 0; }
  h3 { margin: 0 0 10px; font-size: 19px; line-height: 1.3; letter-spacing: 0; }
  h4 { margin: 0 0 8px; font-size: 15px; color: var(--ink); letter-spacing: 0; }
  .card-title { color: var(--ink); font-weight: 850; letter-spacing: 0; }
  .section-lead { margin: 10px 0 0; color: var(--sub); font-size: 18px; max-width: 960px; }
  .section-card { padding: 22px; margin-top: 16px; }
  .section-card p { color: var(--sub); margin: 8px 0; }
  .grid-1 { display: grid; grid-template-columns: 1fr; gap: 18px; margin-top: 16px; }
  .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 16px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 16px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-top: 16px; }
  .mini-card { border: 1px solid var(--line); border-radius: 8px; padding: 15px; background: #fbfdff; }
  .mini-card p { margin: 0; font-size: 14px; color: var(--sub); }
  .note, .callout {
    border-left: 4px solid var(--cyan);
    background: #f8fbff;
    border-radius: 8px;
    padding: 13px 15px;
    color: var(--sub);
    margin-top: 16px;
  }
  .note p, .callout p { margin: 8px 0; }
  .note-warn { border-left-color: var(--amber); background: #fffbeb; }
  .note-risk { border-left-color: var(--rose); background: #fff7f8; }
  .note-ok { border-left-color: var(--green); background: #f0fdf4; }
  details.callout > summary {
    cursor: pointer;
    list-style: none;
    font-weight: 850;
    color: var(--ink);
    letter-spacing: 0;
  }
  details.callout > summary::-webkit-details-marker { display: none; }
  details.callout > summary::after {
    content: "展开";
    float: right;
    color: var(--muted);
    font-size: 13px;
    font-weight: 700;
  }
  details.callout[open] > summary::after { content: "收起"; }
  .fold-body { margin-top: 10px; }
  .formula { margin: 12px 0; padding: 15px 16px; border: 1px solid var(--line); border-radius: 8px; background: #fbfdff; overflow-x: auto; }
  .formula-title { margin: 0 0 8px; color: var(--ink); font-weight: 850; }
  .formula-note { max-width: none; color: var(--muted); font-size: 13px; line-height: 1.55; margin: 0 0 8px; }
  .formula mjx-container { margin: 0 !important; min-width: max-content; }
  .param {
    display: inline-flex;
    align-items: center;
    white-space: nowrap;
    border-radius: 6px;
    background: #f1f5f9;
    color: #334155;
    padding: 1px 6px;
    font-family: "SFMono-Regular", Consolas, ui-monospace, monospace;
    font-size: .88em;
    font-weight: 700;
  }
  .code-block { margin: 12px 0 0; background: #0f172a; color: #e2e8f0; border-radius: 8px; padding: 16px; font-size: 13px; line-height: 1.65; overflow-x: auto; font-family: "SFMono-Regular", Consolas, ui-monospace, monospace; }
  .figure-block { padding: 18px; margin-top: 16px; }
  .figure-title { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; color: #334155; font-size: 13px; font-weight: 850; letter-spacing: 0; }
  .figure-frame { display: flex; justify-content: center; overflow: auto; border: 1px solid var(--line-2); border-radius: 8px; background: #ffffff; padding: 12px; }
  .figure-zoom { display: flex; justify-content: center; width: 100%; border: 0; background: transparent; padding: 0; cursor: zoom-in; }
  .figure-frame img { display: block; width: auto; max-width: 100%; max-height: min(52vh, 520px); height: auto; object-fit: contain; }
  .figure-block[data-preview="full"] .figure-frame img { width: 100%; max-height: none; }
  .figure-zoom:focus-visible { outline: 3px solid rgba(79, 70, 229, 0.35); outline-offset: 4px; border-radius: 6px; }
  .caption { margin-top: 10px; color: var(--muted); font-size: 13px; line-height: 1.55; }
  .figure-analysis { margin-top: 12px; border: 1px solid #dbeafe; border-left: 4px solid var(--cyan); border-radius: 8px; background: #f8fbff; padding: 13px 15px; color: var(--sub); font-size: 14px; line-height: 1.7; }
  .figure-analysis strong { color: var(--ink); font-weight: 850; }
  .figure-lightbox[hidden] { display: none; }
  .figure-lightbox {
    position: fixed;
    inset: 0;
    z-index: 120;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 32px;
    background: rgba(15, 23, 42, 0.78);
  }
  .figure-lightbox img { max-width: min(96vw, 1500px); max-height: 88vh; object-fit: contain; border-radius: 8px; background: white; box-shadow: 0 24px 80px rgba(0, 0, 0, 0.35); }
  .figure-lightbox-close {
    position: fixed;
    top: 18px;
    right: 18px;
    border: 1px solid rgba(255, 255, 255, 0.45);
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.72);
    color: white;
    padding: 8px 13px;
    font: inherit;
    font-weight: 850;
    cursor: pointer;
  }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { padding: 11px 12px; border-bottom: 1px solid var(--line-2); text-align: left; vertical-align: top; line-height: 1.45; }
  th { background: #f1f5f9; color: #334155; font-weight: 850; white-space: nowrap; }
  tr:last-child td { border-bottom: 0; }
  td.num { font-variant-numeric: tabular-nums; font-family: "SFMono-Regular", Consolas, ui-monospace, monospace; }
  .table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; background: var(--paper); margin-top: 12px; }
  .table-block { margin-top: 28px; }
  .table-block:first-child { margin-top: 16px; }
  .table-block .card-title { margin-bottom: 14px; font-size: 21px; line-height: 1.25; }
  .table-block .table-wrap { margin-top: 0; }
  .table-block + .table-block { margin-top: 34px; }
  .best { color: var(--green); font-weight: 850; }
  .second { color: #0369a1; font-weight: 800; }
  .bad { color: var(--rose); font-weight: 800; }
  ul.clean, .cell-list { margin: 8px 0 0; padding-left: 20px; color: var(--sub); }
  ul.clean li + li, .cell-list li + li { margin-top: 6px; }
  .term-list { display: grid; gap: 0.75rem; }
  .term { display: grid; grid-template-columns: minmax(8.5rem, 12rem) 1fr; gap: 0.75rem; align-items: start; padding: 0.85rem 0; border-bottom: 1px solid var(--line); }
  .term:last-child { border-bottom: 0; padding-bottom: 0; }
  .term dt { font-weight: 850; color: #334155; }
  .term dd { margin: 0; color: var(--sub); line-height: 1.7; }
  .term dd p { margin: 0; }
  .term dd p + p { margin-top: 0.55rem; }
  .source-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
  .link-chip { display: inline-flex; align-items: center; border-radius: 999px; border: 1px solid #c7d2fe; background: #eef2ff; color: #4338ca; padding: 2px 8px; font-size: 12px; font-weight: 800; white-space: nowrap; text-decoration: none; }
  .link-chip:hover { background: #e0e7ff; text-decoration: none; }
  .glossary { position: relative; display: inline-block; }
  .glossary-trigger { border: 0; border-bottom: 1px dotted #64748b; background: transparent; color: inherit; padding: 0; font: inherit; cursor: pointer; }
  .glossary-trigger:hover, .glossary-trigger:focus-visible { color: var(--indigo); outline: none; }
  .glossary-popover {
    position: absolute;
    left: 50%;
    bottom: calc(100% + 9px);
    z-index: 60;
    display: none;
    width: min(22rem, 78vw);
    transform: translateX(-50%);
    border: 1px solid var(--line);
    border-radius: 12px;
    background: white;
    box-shadow: 0 18px 40px rgba(15, 23, 42, 0.16);
    color: #334155;
    padding: 13px 14px;
    font-size: 13px;
    line-height: 1.65;
  }
  .glossary-popover::after {
    content: "";
    position: absolute;
    left: 50%;
    bottom: -7px;
    width: 12px;
    height: 12px;
    transform: translateX(-50%) rotate(45deg);
    border-right: 1px solid var(--line);
    border-bottom: 1px solid var(--line);
    background: white;
  }
  .glossary-title { display: block; margin-bottom: 4px; color: var(--ink); font-weight: 800; }
  .glossary.is-open .glossary-popover { display: block; }
  footer { padding: 36px 0 56px; color: var(--muted); font-size: 13px; }
  @media (max-width: 900px) {
    .nav-links { display: none; }
    .hero-grid, .grid-2, .grid-3, .grid-4, .metric-grid { grid-template-columns: 1fr; }
    .hero-card { padding: 24px; }
    .meta-row, .term { grid-template-columns: 1fr; gap: 4px; }
    .wrap { padding: 0 16px; }
  }
"""


GLOSSARY_JS = r"""
  document.querySelectorAll('[data-glossary]').forEach((node) => {
    const trigger = node.querySelector('.glossary-trigger');
    if (!trigger) return;
    trigger.addEventListener('click', (event) => {
      event.stopPropagation();
      const nextOpen = !node.classList.contains('is-open');
      document.querySelectorAll('[data-glossary].is-open').forEach((openNode) => {
        openNode.classList.remove('is-open');
        const openTrigger = openNode.querySelector('.glossary-trigger');
        if (openTrigger) openTrigger.setAttribute('aria-expanded', 'false');
      });
      node.classList.toggle('is-open', nextOpen);
      trigger.setAttribute('aria-expanded', String(nextOpen));
    });
  });
  document.addEventListener('click', () => {
    document.querySelectorAll('[data-glossary].is-open').forEach((node) => {
      node.classList.remove('is-open');
      const trigger = node.querySelector('.glossary-trigger');
      if (trigger) trigger.setAttribute('aria-expanded', 'false');
    });
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    document.querySelectorAll('[data-glossary].is-open').forEach((node) => {
      node.classList.remove('is-open');
      const trigger = node.querySelector('.glossary-trigger');
      if (trigger) trigger.setAttribute('aria-expanded', 'false');
    });
  });
"""

FIGURE_LIGHTBOX_JS = r"""
  const figureLightbox = document.querySelector('[data-figure-lightbox]');
  if (figureLightbox) {
    const lightboxImg = figureLightbox.querySelector('img');
    const closeButton = figureLightbox.querySelector('[data-figure-lightbox-close]');
    let previousFocus = null;
    const closeLightbox = () => {
      figureLightbox.hidden = true;
      if (lightboxImg) {
        lightboxImg.removeAttribute('src');
        lightboxImg.removeAttribute('alt');
      }
      if (previousFocus && typeof previousFocus.focus === 'function') previousFocus.focus();
      previousFocus = null;
    };
    document.querySelectorAll('[data-lightbox-src]').forEach((button) => {
      button.addEventListener('click', () => {
        previousFocus = document.activeElement;
        if (lightboxImg) {
          lightboxImg.src = button.getAttribute('data-lightbox-src') || '';
          lightboxImg.alt = button.getAttribute('data-lightbox-alt') || '';
        }
        figureLightbox.hidden = false;
        if (closeButton) closeButton.focus();
      });
    });
    if (closeButton) closeButton.addEventListener('click', closeLightbox);
    figureLightbox.addEventListener('click', (event) => {
      if (event.target === figureLightbox) closeLightbox();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !figureLightbox.hidden) closeLightbox();
    });
  }
"""


def e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def rich(value: Any) -> str:
    """Render text by default; render raw HTML only when explicitly requested."""

    if value is None:
        return ""
    if isinstance(value, dict):
        if "html" in value:
            return str(value["html"])
        if "text" in value:
            return e(value["text"])
    return e(value)


def slugify(value: str, fallback: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip().lower()).strip("-")
    return slug or fallback


def tone_class(tone: str | None, prefix: str) -> str:
    valid = {"indigo", "cyan", "green", "ok", "amber", "rose", "slate", "warn", "risk", "info"}
    tone = tone or "slate"
    if tone not in valid:
        tone = "slate"
    if prefix == "note":
        if tone in {"warn", "amber"}:
            return "note note-warn"
        if tone in {"risk", "rose"}:
            return "note note-risk"
        if tone in {"ok", "green"}:
            return "note note-ok"
        return "note"
    return f"{prefix}-{tone}"


def render_pills(items: Iterable[Any]) -> str:
    parts: list[str] = []
    for item in items or []:
        if isinstance(item, str):
            text, tone = item, "slate"
        else:
            text, tone = item.get("text", ""), item.get("tone", "slate")
        parts.append(f'<span class="pill {tone_class(tone, "pill")}">{rich(text)}</span>')
    return "".join(parts)


def render_paragraphs(items: Iterable[Any], class_name: str | None = None) -> str:
    cls = f' class="{class_name}"' if class_name else ""
    return "".join(f"<p{cls}>{rich(item)}</p>" for item in items or [])


def is_structured_block(item: Any) -> bool:
    return isinstance(item, dict) and item.get("type") in {
        "prose",
        "note",
        "formula",
        "figure",
        "table",
        "terms",
        "mini_grid",
        "list",
        "details",
        "code",
        "html",
    }


def render_mixed_details(items: Iterable[Any]) -> str:
    parts: list[str] = []
    pending_paragraphs: list[Any] = []

    def flush_paragraphs() -> None:
        if pending_paragraphs:
            parts.append(render_paragraphs(pending_paragraphs))
            pending_paragraphs.clear()

    for item in items or []:
        if is_structured_block(item):
            flush_paragraphs()
            parts.append(render_block(item, in_paper_card=True))
        else:
            pending_paragraphs.append(item)
    flush_paragraphs()
    return "".join(parts)


def render_tldr(items: Any) -> str:
    if not items:
        return ""
    if isinstance(items, (str, dict)):
        items = [items]
    lines = "".join(f'<p class="tldr-line">{rich(item)}</p>' for item in items)
    return f'<div class="tldr-lines">{lines}</div>'


def render_metric_grid(items: Iterable[dict[str, Any]]) -> str:
    metrics = list(items or [])
    if not metrics:
        return ""
    body = []
    for item in metrics:
        body.append(
            '<div class="metric">'
            f'<div class="value">{rich(item.get("value", ""))}</div>'
            f'<div class="label">{rich(item.get("label", ""))}</div>'
            "</div>"
        )
    return f'<div class="metric-grid">{"".join(body)}</div>'


def render_meta_panel(items: Iterable[dict[str, Any]]) -> str:
    rows = []
    for item in items or []:
        rows.append(
            '<div class="meta-row">'
            f'<div class="meta-label">{rich(item.get("label", ""))}</div>'
            f'<div class="meta-value">{rich(item.get("value", ""))}</div>'
            "</div>"
        )
    return f'<div class="meta-panel">{"".join(rows)}</div>'


def guess_mime(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "image/png"


def image_data_uri(path: str | Path) -> tuple[str, int]:
    image_path = Path(path).expanduser()
    if not image_path.is_absolute():
        image_path = (Path.cwd() / image_path).resolve()
    if not image_path.exists():
        raise FileNotFoundError(f"Figure image not found: {image_path}")
    data = image_path.read_bytes()
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{guess_mime(image_path)};base64,{encoded}", len(data)


def render_formula(block: dict[str, Any]) -> str:
    title = f'<div class="formula-title">{rich(block["title"])}</div>' if block.get("title") else ""
    note_html = f'<p class="formula-note">{rich(block["note"])}</p>' if block.get("note") else ""
    latex = str(block.get("latex", "")).strip()
    scope = f' data-scope="{e(block["scope"])}"' if block.get("scope") else ""
    if not latex:
        return ""
    if latex.startswith("$$") or latex.startswith("\\["):
        formula_html = latex
    else:
        formula_html = f"$${latex}$$"
    return f'<div class="formula"{scope}>{title}{note_html}{formula_html}</div>'


def render_figure(block: dict[str, Any]) -> str:
    src = block.get("src")
    if not src and block.get("path"):
        src, _ = image_data_uri(block["path"])
    if not src:
        raise ValueError("Figure block requires path or src")
    if not str(src).startswith("data:"):
        raise ValueError("Figure src must be a base64 data URI; use path to embed local screenshots")

    source_kind = block.get("source_kind") or "screenshot"
    badge_text = block.get("badge") or ("paper screenshot" if source_kind == "screenshot" else "paper figure")
    page = block.get("source_page")
    if page:
        badge_text = f"{badge_text} · p.{page}"
    width = f' style="max-width: {e(block["width"])};"' if block.get("width") else ""
    preview = block.get("preview") or "compact"
    scope = block.get("scope") or ""
    analysis = block.get("analysis")
    analysis_html = f'<div class="figure-analysis"><strong>图解读：</strong>{rich(analysis)}</div>' if analysis else ""
    alt = e(block.get("alt", block.get("title", "paper screenshot")))
    return (
        f'<div class="figure-block" data-source-kind="{e(source_kind)}" data-preview="{e(preview)}" data-scope="{e(scope)}">'
        '<div class="figure-title">'
        f'<span>{rich(block.get("title", "Original paper screenshot"))}</span>'
        f'<span class="pill pill-slate">{e(badge_text)}</span>'
        "</div>"
        f'<div class="figure-frame"><button type="button" class="figure-zoom" data-lightbox-src="{src}" data-lightbox-alt="{alt}" aria-label="放大图片">'
        f'<img src="{src}" alt="{alt}" loading="lazy"{width} /></button></div>'
        f'<div class="caption">{rich(block.get("caption", ""))}</div>'
        f"{analysis_html}"
        "</div>"
    )


def render_table(block: dict[str, Any]) -> str:
    columns = block.get("columns") or []
    rows = block.get("rows") or []
    title = f'<h3 class="card-title">{rich(block["title"])}</h3>' if block.get("title") else ""
    thead = "".join(f"<th>{rich(col)}</th>" for col in columns)
    body_rows = []
    for row in rows:
        cells = "".join(f"<td>{rich(cell)}</td>" for cell in row)
        body_rows.append(f"<tr>{cells}</tr>")
    table_html = f'<div class="table-wrap"><table><thead><tr>{thead}</tr></thead><tbody>{"".join(body_rows)}</tbody></table></div>'
    return f'<div class="table-block">{title}{table_html}</div>'


def render_terms(block: dict[str, Any], *, in_card: bool = True) -> str:
    items = block.get("items") or []
    title = f'<h3 class="card-title">{rich(block["title"])}</h3>' if block.get("title") else ""
    terms_html = []
    for item in items:
        details = item.get("details", [])
        if isinstance(details, (str, dict)):
            details = [details]
        terms_html.append(
            '<div class="term">'
            f'<dt>{rich(item.get("term", ""))}</dt>'
            f'<dd>{render_mixed_details(details)}</dd>'
            "</div>"
        )
    inner = f'{title}<dl class="term-list">{"".join(terms_html)}</dl>'
    if in_card:
        return f'<div class="section-card">{inner}</div>'
    return inner


def render_mini_grid(block: dict[str, Any]) -> str:
    columns = int(block.get("columns", 3))
    columns = 4 if columns >= 4 else 2 if columns == 2 else 3
    cards = []
    for item in block.get("items") or []:
        cards.append(
            '<div class="mini-card">'
            f'<h4>{rich(item.get("title", ""))}</h4>'
            f'<p>{rich(item.get("body", ""))}</p>'
            "</div>"
        )
    return f'<div class="grid-{columns}">{"".join(cards)}</div>'


def render_list(block: dict[str, Any]) -> str:
    tag = "ol" if block.get("ordered") else "ul"
    items = "".join(f"<li>{rich(item)}</li>" for item in block.get("items") or [])
    return f'<{tag} class="clean">{items}</{tag}>'


def render_details(block: dict[str, Any]) -> str:
    body = render_blocks(block.get("blocks") or [prose(block.get("items", []))], in_paper_card=False)
    return (
        '<details class="callout">'
        f'<summary>{rich(block.get("summary", block.get("title", "展开")))}</summary>'
        f'<div class="fold-body">{body}</div>'
        "</details>"
    )


def render_note(block: dict[str, Any]) -> str:
    title = f'<h3 class="card-title">{rich(block["title"])}</h3>' if block.get("title") else ""
    return f'<div class="{tone_class(block.get("tone"), "note")}">{title}{render_paragraphs(block.get("items") or [])}</div>'


def render_prose(block: dict[str, Any], *, in_paper_card: bool) -> str:
    title = f'<h3 class="card-title">{rich(block["title"])}</h3>' if block.get("title") else ""
    class_name = "ink-muted" if block.get("muted", True) else None
    inner = title + render_paragraphs(block.get("items") or [], class_name=class_name)
    if in_paper_card:
        return f'<div class="callout">{inner}</div>' if block.get("title") else inner
    return f'<div class="section-card">{inner}</div>'


def render_block(block: dict[str, Any], *, in_paper_card: bool = False) -> str:
    block_type = block.get("type", "prose")
    if block_type == "prose":
        return render_prose(block, in_paper_card=in_paper_card)
    if block_type == "note":
        return render_note(block)
    if block_type == "formula":
        return render_formula(block)
    if block_type == "figure":
        return render_figure(block)
    if block_type == "table":
        return render_table(block)
    if block_type == "terms":
        return render_terms(block, in_card=not in_paper_card)
    if block_type == "mini_grid":
        return render_mini_grid(block)
    if block_type == "list":
        return render_list(block)
    if block_type == "details":
        return render_details(block)
    if block_type == "code":
        return f'<pre class="code-block"><code>{e(block.get("code", ""))}</code></pre>'
    if block_type == "html":
        return str(block.get("html", ""))
    raise ValueError(f"Unknown block type: {block_type}")


def render_blocks(blocks: Iterable[dict[str, Any]], *, in_paper_card: bool = False) -> str:
    return "".join(render_block(block, in_paper_card=in_paper_card) for block in blocks or [])


def render_section(section: dict[str, Any], index: int) -> str:
    section_id = section.get("id") or slugify(section.get("title", ""), f"section-{index:02d}")
    lead = f'<p class="section-lead">{rich(section["lead"])}</p>' if section.get("lead") else ""
    return (
        f'<section id="{e(section_id)}"><div class="wrap">'
        '<div class="section-head">'
        f'<div class="sec-no">{index:02d}</div>'
        f'<div><h2>{rich(section.get("title", ""))}</h2>{lead}</div>'
        "</div>"
        f'{render_blocks(section.get("blocks") or [])}'
        "</div></section>"
    )


def render_single_hero(spec: dict[str, Any]) -> str:
    tldr = render_tldr(spec.get("tldr"))
    take_panel = ""
    if tldr:
        take_panel = f'<div class="take-panel"><h2>TL;DR</h2>{tldr}</div>'
    hero_grid = ""
    metadata = spec.get("metadata") or []
    if metadata or take_panel:
        hero_grid = f'<div class="hero-grid">{render_meta_panel(metadata)}{take_panel}</div>'
    return (
        '<header id="overview" class="hero"><div class="wrap"><div class="hero-card">'
        f'<div class="eyebrow">{render_pills(spec.get("pills") or [])}</div>'
        f'<h1>{rich(spec.get("title", ""))}</h1>'
        f'<p class="hero-lead">{rich(spec.get("lead", ""))}</p>'
        f"{hero_grid}"
        f'{render_metric_grid(spec.get("metrics") or [])}'
        "</div></div></header>"
    )


def render_multi_hero(spec: dict[str, Any]) -> str:
    tldr = render_tldr(spec.get("tldr"))
    tldr_callout = f'<div class="callout">{tldr}</div>' if tldr else ""
    return (
        '<header id="overview" class="multi-hero"><div class="wrap">'
        f'<div class="eyebrow">{render_pills(spec.get("pills") or [])}</div>'
        f'<h1 class="heading-grad">{rich(spec.get("title", ""))}</h1>'
        f'<p class="hero-lead">{rich(spec.get("lead", ""))}</p>'
        f"{tldr_callout}"
        f'{render_metric_grid(spec.get("metrics") or [])}'
        "</div></header>"
    )


def render_paper_cards(papers: Iterable[dict[str, Any]], section_index: int) -> str:
    cards = []
    for paper in papers or []:
        mechanisms = paper.get("mechanisms") or []
        mechanisms_html = ""
        if mechanisms:
            mechanisms_html = (
                '<div class="callout">'
                '<h4 class="card-title">方法机制</h4>'
                f'{render_terms({"items": mechanisms}, in_card=False)}'
                "</div>"
            )
        caveat_html = ""
        if paper.get("caveats"):
            caveat_html = render_note({"type": "note", "title": "复现风险 / Caveats", "tone": "warn", "items": paper["caveats"]})
        cards.append(
            '<article class="card issue">'
            f'<div class="eyebrow">{render_pills(paper.get("pills") or [])}</div>'
            f'<h3 class="card-title">{rich(paper.get("title", ""))}</h3>'
            f'<p class="ink-muted">{rich(paper.get("summary", ""))}</p>'
            f"{mechanisms_html}"
            f'{render_blocks(paper.get("blocks") or [], in_paper_card=True)}'
            f"{caveat_html}"
            "</article>"
        )
    if not cards:
        return ""
    return (
        f'<section id="papers"><div class="wrap">'
        '<div class="section-head">'
        f'<div class="sec-no">{section_index:02d}</div>'
        '<div><h2>逐篇精读</h2><p class="section-lead">每篇论文固定为一个卡片：元信息、机制、实验、风险和来源分别落在同一组模块里。</p></div>'
        "</div>"
        f'<div class="grid-1">{"".join(cards)}</div>'
        "</div></section>"
    )


def render_sources(sources: Iterable[dict[str, Any]], section_index: int) -> str:
    sources = list(sources or [])
    if not sources:
        return ""
    rows = []
    for source in sources:
        links = []
        for label, url in (source.get("links") or {}).items():
            if url:
                links.append(f'<a class="link-chip" href="{e(url)}">{e(label)}</a>')
        link_html = f'<div class="source-actions">{"".join(links)}</div>' if links else ""
        rows.append(
            "<tr>"
            f'<td><strong>{rich(source.get("title", ""))}</strong>{link_html}</td>'
            f'<td>{rich(source.get("authors", ""))}</td>'
            f'<td>{rich(source.get("venue", ""))}</td>'
            f'<td>{rich(source.get("note", ""))}</td>'
            "</tr>"
        )
    table = (
        '<div class="table-wrap"><table><thead><tr>'
        "<th>论文 / 链接</th><th>作者</th><th>来源</th><th>备注</th>"
        f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )
    return (
        f'<section id="sources"><div class="wrap">'
        '<div class="section-head">'
        f'<div class="sec-no">{section_index:02d}</div>'
        '<div><h2>来源</h2><p class="section-lead">保留官方来源、PDF、代码和复现备注；不把本地工作流信息放在首屏。</p></div>'
        "</div>"
        f"{table}"
        "</div></section>"
    )


def render_nav(spec: dict[str, Any], links: list[tuple[str, str]]) -> str:
    brand = spec.get("brand") or "Paper Reader · HTML Report"
    nav_links = "".join(f'<a href="#{e(anchor)}">{e(label)}</a>' for anchor, label in links)
    return (
        '<nav class="nav"><div class="nav-inner">'
        f'<div class="brand"><span class="brand-mark"></span><span>{rich(brand)}</span></div>'
        f'<div class="nav-links">{nav_links}</div>'
        "</div></nav>"
    )


def build_nav_links(spec: dict[str, Any]) -> list[tuple[str, str]]:
    links = [("overview", "概览")]
    for index, section in enumerate(spec.get("sections") or [], start=1):
        section_id = section.get("id") or slugify(section.get("title", ""), f"section-{index:02d}")
        label = section.get("nav") or section.get("title") or section_id
        links.append((section_id, str(label)))
    if spec.get("papers"):
        links.append(("papers", "逐篇精读"))
    if spec.get("sources"):
        links.append(("sources", "来源"))
    return links


def render_document(spec: dict[str, Any], body: str) -> str:
    title = spec.get("html_title") or f'{spec.get("title", "Paper Report")} · Paper Report'
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{e(title)}</title>
<script>
  window.MathJax = {{
    tex: {{
      inlineMath: [['$', '$'], ['\\\\(', '\\\\)']],
      displayMath: [['$$', '$$'], ['\\\\[', '\\\\]']],
      processEscapes: true
    }},
    svg: {{ fontCache: 'global' }}
  }};
</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-svg.js"></script>
<style>
{REPORT_CSS}
</style>
</head>
<body>
{body}
<div class="figure-lightbox" data-figure-lightbox hidden aria-modal="true" role="dialog">
  <button type="button" class="figure-lightbox-close" data-figure-lightbox-close>关闭</button>
  <img alt="" />
</div>
<footer><div class="wrap">Generated with paper-reader fixed report modules.</div></footer>
<script>
{GLOSSARY_JS}
{FIGURE_LIGHTBOX_JS}
</script>
</body>
</html>
"""


def is_method_section(section: dict[str, Any]) -> bool:
    text = " ".join(str(section.get(key, "")) for key in ("id", "title", "nav")).lower()
    return any(token in text for token in ("method", "mechanism", "方法", "机制"))


def validate_spec(spec: dict[str, Any]) -> None:
    issues: list[str] = []
    for section in spec.get("sections") or []:
        if not is_method_section(section):
            continue
        for index, block in enumerate(section.get("blocks") or [], start=1):
            if not isinstance(block, dict):
                continue
            if block.get("type") in {"formula", "figure"} and block.get("scope") not in {"section", "whole_section"}:
                issues.append(
                    f"Section '{section.get('title') or section.get('id')}' block #{index} is a standalone "
                    f"{block.get('type')}. Put it inside the corresponding method_item(..., formulas=[...], figures=[...]) "
                    "or set scope='section' only when it summarizes the whole section."
                )
    if issues:
        raise ValueError("paper-reader report spec failed structural validation:\n- " + "\n- ".join(issues))


def render_report_from_spec(spec: dict[str, Any]) -> str:
    mode = spec.get("mode", "single")
    if mode not in {"single", "multi"}:
        raise ValueError('spec["mode"] must be "single" or "multi"')
    validate_spec(spec)

    links = build_nav_links(spec)
    pieces = [render_nav(spec, links)]
    pieces.append(render_multi_hero(spec) if mode == "multi" else render_single_hero(spec))
    section_index = 1
    for section in spec.get("sections") or []:
        pieces.append(render_section(section, section_index))
        section_index += 1
    if spec.get("papers"):
        pieces.append(render_paper_cards(spec["papers"], section_index))
        section_index += 1
    if spec.get("sources"):
        pieces.append(render_sources(spec["sources"], section_index))
    return render_document(spec, "\n".join(pieces))


def read_spec(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_output(path: str | Path, content: str) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")


def demo_spec(mode: str) -> dict[str, Any]:
    if mode == "multi":
        return {
            "mode": "multi",
            "title": "GRPO 算法修正论文阅读报告",
            "brand": "Paper Reader · Multi Paper",
            "pills": [pill("RLVR / GRPO", "indigo"), pill("多篇精读", "ok"), pill("Fixed Cards", "amber")],
            "lead": "这个 demo 展示多篇论文报告的固定模块：顶部问题映射，下面每篇论文一个卡片。",
            "tldr": [
                "DAPO：固定写成一行 TL;DR，不把多篇摘要挤进大段落。",
                "Dr. GRPO：机制、公式、实验、风险都落在同一个论文卡片结构。",
            ],
            "metrics": [metric("1 card / paper", "多篇论文默认逐篇卡片"), metric("MathJax", "公式统一渲染"), metric("Screenshot", "图片默认截图嵌入")],
            "sections": [
                {
                    "id": "map",
                    "title": "问题映射",
                    "lead": "先用表格把共同问题、根因和论文修正对齐。",
                    "blocks": [
                        result_table(
                            ["症状", "根因", "对应修正"],
                            [["训练不稳定", "低概率探索 token 被 clip 限制", "DAPO / ASPO / SAPO"], ["长度偏置", "response length normalization", "Dr. GRPO / LUSPO"]],
                        )
                    ],
                }
            ],
            "papers": [
                paper_card(
                    "dapo",
                    "DAPO: Decoupled Clip and Dynamic Sampling Policy Optimization",
                    [pill("DAPO", "indigo"), pill("arXiv", "slate")],
                    "DAPO 把 naive GRPO 跑不出 R1-Zero 的原因拆成可复现 recipe。",
                    mechanisms=[
                        method_item(
                            "Clip-Higher",
                            ["放宽正 advantage token 的 clipping 上界，让低概率但正确的探索 token 更容易被学习。"],
                            formulas=[latex_formula(r"L_{\mathrm{DAPO}}(\theta)=-\frac{1}{\sum_i m_i}\sum_i\sum_t l_{i,t}", title="Clip-Higher objective")],
                        ),
                        term("Dynamic Sampling", ["过滤全对/全错 prompt，提高有效 policy-gradient 样本密度。"]),
                    ],
                    caveats=["采样成本上升；不同任务需要重新校准 overlong penalty。"],
                )
            ],
            "sources": [
                {
                    "title": "DAPO",
                    "authors": "Authors",
                    "venue": "arXiv",
                    "links": {"arXiv": "https://arxiv.org/", "PDF": "https://arxiv.org/pdf/"},
                    "note": "Demo source row",
                }
            ],
        }

    return {
        "mode": "single",
        "title": "GDPO: Group reward-Decoupled Normalization Policy Optimization for Multi-reward RL Optimization",
        "brand": "Paper Reader · GDPO",
        "pills": [pill("arXiv:2601.05242v1", "indigo"), pill("NVIDIA Tech Report", "cyan"), pill("Multi-reward RL / GRPO", "green")],
        "lead": "这个 demo 固定为 GDPO 单篇精读风格：compact sticky nav、gradient hero card、metadata panel + TL;DR panel、四个 metric cards、编号章节、公式块、结果表和 source chips。",
        "metadata": [
            meta("作者", "Shih-Yang Liu et al."),
            meta("机构 / 公司", "NVIDIA；HKUST affiliations"),
            meta("来源", {"html": '<a href="https://arxiv.org/abs/2601.05242">arXiv abstract</a> · <a href="https://arxiv.org/pdf/2601.05242">PDF</a> · <a href="https://arxiv.org/html/2601.05242v1">HTML v1</a>'}),
            meta("代码 / 项目", {"html": '<a href="https://nvlabs.github.io/GDPO/">Project</a> · <a href="https://github.com/NVlabs/GDPO">GitHub</a>'}),
        ],
        "tldr": [
            "问题：multi-reward GRPO 先加权求和再 group-normalize，会把不同 reward combination 压成相同 advantage。",
            "方法：每个 reward 先单独 group-wise normalization，再按权重聚合，最后做 batch-wise normalization。",
            "结果：tool calling、math reasoning、coding reasoning 中，GDPO 比 GRPO 更好保留主指标和约束指标。",
            "工程判断：如果 pipeline 是 reward = w1*r1 + w2*r2 后直接归一化，GDPO 应作为第一优先级替换 baseline。",
        ],
        "metrics": [
            metric("+2.63pp", "Qwen2.5-1.5B tool-calling Avg Acc: 30.18% -> 32.81%"),
            metric("+6.3pp", "DeepSeek-R1-1.5B AIME Acc: 23.1% -> 29.4%"),
            metric("0.2% / 0.1%", "7B 与 Qwen3 AIME exceed ratio under GDPO"),
            metric("3 rewards", "coding: pass + conditioned length + bug ratio"),
        ],
        "sections": [
            {
                "id": "background",
                "title": "问题背景",
                "lead": "单篇报告默认使用 GDPO 风格的章节顺序：问题背景、方法机制、实验结果、实现细节、边界与风险、来源。",
                "blocks": [
                    mini_grid(
                        [
                            {"title": "GRPO 的默认做法", "body": "先把同一 response 的多个 reward 加权求和，再在 prompt group 内计算 mean/std advantage。"},
                            {"title": "隐藏损失", "body": "sum reward 只保留标量总分，丢掉 reward 组合结构。"},
                            {"title": "训练后果", "body": "advantage 分辨率降低，格式、长度、正确性等目标可能互相压制。"},
                        ]
                    ),
                    latex_formula(r"A_{i,k}=\frac{r_{i,k}-\mathrm{mean}_j r_{j,k}}{\mathrm{std}_j r_{j,k}}", note="公式块使用 GDPO 风格的 title + note + display MathJax。", title="Per-reward group normalization"),
                ],
            },
            {
                "id": "method",
                "title": "方法机制",
                "lead": "方法章节使用 section-card、term-list 和 formula block 解释机制，不写成松散长文。",
                "blocks": [
                    terms_block(
                        [
                            term("Decoupled normalization", ["每个 reward 维度先在 group 内独立归一化，保留 reward-specific relative signal。"]),
                            term("Batch-wise normalization", ["聚合后的 advantage 再做 batch mean/std normalization，稳定 reward 数增加后的数值尺度。"]),
                        ],
                        title="机制拆解",
                    )
                ],
            },
            {
                "id": "experiments",
                "title": "实验结果",
                "lead": "结果章节默认用 table-block 重排论文表格，并在表格后写解释性 note。",
                "blocks": [
                    result_table(
                        ["场景", "reward", "结论"],
                        [["Tool calling", "format + tool-call accuracy", "GDPO 同时提升 accuracy 和 correct format。"], ["Math", "correctness + length", "GDPO 改善 accuracy-efficiency trade-off。"]],
                        title="Result table demo",
                    )
                ],
            },
            {
                "id": "implementation",
                "title": "实现细节",
                "lead": "实现章节放落地清单、监控项和复现提醒。",
                "blocks": [note(["保留 reward vector；逐 reward 归一化；聚合；batch-wise normalize；再进入原 clipped loss。"], title="落地清单", tone="ok")],
            },
            {
                "id": "risks",
                "title": "边界与风险",
                "lead": "风险章节默认保留，避免报告只写优点。",
                "blocks": [note(["不是 Pareto optimizer；reward 质量仍是上限；大模型和复杂 agent 场景需要本地验证。"], title="结论", tone="warn")],
            },
        ],
        "sources": [
            {
                "title": "GDPO: Group reward-Decoupled Normalization Policy Optimization for Multi-reward RL Optimization",
                "authors": "Shih-Yang Liu et al.",
                "venue": "arXiv:2601.05242v1",
                "links": {"arXiv": "https://arxiv.org/abs/2601.05242", "PDF": "https://arxiv.org/pdf/2601.05242", "Project": "https://nvlabs.github.io/GDPO/"},
                "note": "This demo is the canonical single-paper style example.",
            }
        ],
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render a fixed-style paper-reader HTML report from a JSON spec.")
    parser.add_argument("spec", nargs="?", help="Path to report spec JSON.")
    parser.add_argument("--output", "-o", help="Output HTML path. Defaults to stdout.")
    parser.add_argument("--demo", choices=["single", "multi"], help="Render a built-in demo spec instead of reading JSON.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    if args.demo:
        spec = demo_spec(args.demo)
    elif args.spec:
        spec = read_spec(args.spec)
    else:
        print("Provide a spec JSON path or --demo {single,multi}.", file=sys.stderr)
        return 2
    output = render_report_from_spec(spec)
    if args.output:
        write_output(args.output, output)
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
