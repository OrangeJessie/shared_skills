#!/usr/bin/env python3
"""Lint generated paper-reader HTML reports for common layout/content mistakes."""

from __future__ import annotations

import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


FORBIDDEN_TEXT = [
    "{{",
    "TODO",
    "placeholder",
    "mermaid.initialize",
    "flowchart",
    "同名方法说明",
]

METHOD_SECTION_IDS = {"method", "methods", "mechanism", "mechanisms"}


def class_set(attrs: list[tuple[str, str | None]]) -> set[str]:
    for key, value in attrs:
        if key == "class" and value:
            return set(value.split())
    return set()


def attr_value(attrs: list[tuple[str, str | None]], name: str) -> str:
    for key, value in attrs:
        if key == name:
            return value or ""
    return ""


def attr_present(attrs: list[tuple[str, str | None]], name: str) -> bool:
    return any(key == name for key, _ in attrs)


class PaperReportLinter(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[dict[str, Any]] = []
        self.issues: list[str] = []
        self.figure_stack: list[dict[str, Any]] = []
        self.figure_count = 0
        self.lightbox_found = False
        self.lightbox_trigger_found = False
        self.heading_capture_depth: int | None = None
        self.heading_text: list[str] = []

    def in_method_section(self) -> bool:
        for node in reversed(self.stack):
            if node["tag"] == "section":
                section_id = node.get("id", "").lower()
                return (
                    section_id in METHOD_SECTION_IDS
                    or "method" in section_id
                    or "mechanism" in section_id
                    or bool(node.get("method_heading"))
                )
        return False

    def in_definition_item(self) -> bool:
        return any(node["tag"] == "dd" for node in self.stack)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = class_set(attrs)
        node = {
            "tag": tag,
            "classes": classes,
            "id": attr_value(attrs, "id"),
            "data_scope": attr_value(attrs, "data-scope"),
        }
        self.stack.append(node)

        if attr_present(attrs, "data-figure-lightbox"):
            self.lightbox_found = True
        if attr_present(attrs, "data-lightbox-src"):
            self.lightbox_trigger_found = True
        if tag == "h2" and any(node["tag"] == "section" for node in self.stack):
            self.heading_capture_depth = len(self.stack)
            self.heading_text = []

        if tag == "div" and "figure-block" in classes:
            self.figure_count += 1
            self.figure_stack.append({"depth": len(self.stack), "caption": False, "analysis": False})
            if self.in_method_section() and not self.in_definition_item() and node["data_scope"] not in {"section", "whole_section"}:
                self.issues.append(
                    "method section contains a standalone figure-block; put it inside the matching method item, "
                    "or mark it data-scope=\"section\" only for whole-section summaries."
                )

        if tag == "div" and "formula" in classes:
            if self.in_method_section() and not self.in_definition_item() and node["data_scope"] not in {"section", "whole_section"}:
                self.issues.append(
                    "method section contains a standalone formula; put it inside the matching method item, "
                    "or mark it data-scope=\"section\" only for whole-section summaries."
                )

        if self.figure_stack and tag == "div" and "caption" in classes:
            self.figure_stack[-1]["caption"] = True
        if self.figure_stack and tag == "div" and "figure-analysis" in classes:
            self.figure_stack[-1]["analysis"] = True

    def handle_data(self, data: str) -> None:
        if self.heading_capture_depth is not None:
            self.heading_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "h2" and self.heading_capture_depth == len(self.stack):
            heading = "".join(self.heading_text)
            if "方法" in heading or "机制" in heading:
                for node in reversed(self.stack):
                    if node["tag"] == "section":
                        node["method_heading"] = True
                        break
            self.heading_capture_depth = None
            self.heading_text = []
        if self.figure_stack and len(self.stack) == self.figure_stack[-1]["depth"]:
            figure = self.figure_stack.pop()
            if not figure["caption"]:
                self.issues.append("figure-block is missing a caption.")
            if not figure["analysis"]:
                self.issues.append("figure-block is missing a nearby interpretation block (.figure-analysis).")
        if self.stack:
            self.stack.pop()


def lint_html(path: Path) -> list[str]:
    html = path.read_text(encoding="utf-8")
    issues: list[str] = []
    for token in FORBIDDEN_TEXT:
        if token in html:
            issues.append(f"forbidden or unfinished text found: {token}")

    parser = PaperReportLinter()
    parser.feed(html)
    issues.extend(parser.issues)
    if parser.figure_count:
        if not parser.lightbox_found:
            issues.append("report has figures but no shared figure lightbox.")
        if not parser.lightbox_trigger_found:
            issues.append("report has figures but no clickable lightbox triggers.")
    return issues


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lint a generated paper-reader HTML report.")
    parser.add_argument("report", help="Path to the generated HTML report.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    report = Path(args.report).expanduser()
    if not report.exists():
        print(f"Report not found: {report}", file=sys.stderr)
        return 2
    issues = lint_html(report)
    if issues:
        print("paper-reader report lint failed:", file=sys.stderr)
        for issue in issues:
            print(f"- {issue}", file=sys.stderr)
        return 1
    print(f"OK: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
