---
name: paper-reader
description: >
  Academic paper reading assistant that fetches papers, reads the actual content, and generates standalone HTML paper reports.
  TRIGGER when: user mentions "read paper", "paper report", "阅读论文", "论文报告", "paper summary", "论文总结",
  "analyze paper", "分析论文", arXiv URLs/IDs, GitHub repo URLs with paper/model context,
  official technical reports/PDFs, paper titles with "help me read", or asks to compare multiple papers.
  DO NOT TRIGGER when: general web search, non-academic document reading, or code review tasks.
---

# Paper Reader Skill

Use this skill to fetch, read, and synthesize research papers into high-quality standalone HTML reports. The report is an artifact: it must be useful, readable, and visually inspected before delivery.

## Setup

- Resolve `SKILL_DIR` as the directory containing this `SKILL.md`.
- Run bundled scripts from `SKILL_DIR`; paths in this skill are relative to `SKILL_DIR`.
- Prefer `scripts/report_builder.py` for final HTML generation. Build a small content spec or Python dict, then call the builder so report modules, spacing, cards, formulas, screenshots, and source tables stay consistent across runs.
- For named method improvements, use the builder helper `method_item(...)` instead of a loose paragraph plus separate formula/figure blocks. `method_item` accepts prose, `formulas=[...]`, and `figures=[...]`, and renders them together in the same definition item.
- Prefer `scripts/xhs_screenshots.mjs` for Xiaohongshu-ready screenshots. Do not hand-write one-off Playwright screenshot scripts for each report.
- Prefer `scripts/report_lint.py` after HTML generation. It catches detached formulas/figures in method sections, missing figure captions/interpretations, missing figure lightbox support, unfinished placeholders, Mermaid leftovers, and accidental "同名方法说明" warning cards.
- Keep `references/html_report_template.html` and `references/multi_paper_deep_read_template.html` as visual references and fallback templates only. The default single-paper builder style follows `workspace/paper-reports/2601.05242_gdpo_paper_report.html`: compact sticky nav, gradient hero card, metadata panel + TL;DR panel, four metric cards, numbered sections (`问题背景` / `方法机制` / `实验结果` / `实现细节` / `边界与风险` / `来源`), section cards, formula blocks, result tables, source chips, and the same CSS tokens. The multi-paper builder style follows `grpo_algorithm_fixes_reading_report_2026.html`.
- Save only the final `.html`. If the user specifies an output directory, use it. Otherwise prefer `workspace/paper-reports/` under the current workspace when present, and create it if needed.

## Workflow

### 1. Parse the Request

Classify the input:

- Paper title or topic query
- arXiv URL/ID
- Official PDF or technical report URL
- GitHub repo URL with paper/model context
- Conference/time-range query
- Multi-paper comparison

For current or emerging topics, verify sources online before deciding the reading list. Prefer official arXiv, publisher, conference, author, company, or project pages.

### 2. Find and Fetch Papers

Use bundled scripts when applicable:

```bash
cd "$SKILL_DIR"
python3 scripts/search_arxiv.py "attention is all you need"
python3 scripts/search_arxiv.py --category cs.CL --date-from 2024-01-01 --date-to 2024-12-31 "retrieval augmented generation"
python3 scripts/search_semantic_scholar.py "attention is all you need"
python3 scripts/extract_github_papers.py https://github.com/google-research/bert
python3 scripts/fetch_paper_pdf.py <arxiv_id_or_url>
```

Rules:

- If the user gives an arXiv ID/URL, skip search and fetch directly.
- If the user gives a non-arXiv official PDF, fetch directly, record the original URL, and verify the source is official before treating it as authoritative.
- If the user gives a GitHub repo, extract paper references first, then fetch the paper PDFs.
- For multiple papers, include a paper only after reading enough of it to justify inclusion; do not include papers just because a search script returned them.

### 3. Read Before Writing

Do not generate a report from metadata, screenshots, abstract pages, or script output alone.

For each paper, inspect enough text to answer:

- Main claim and why it matters
- Core method, architecture, algorithm, or training recipe
- Implementation details: model size, data, loss, optimizer, hyperparameters, context length, rollout/inference setup, hardware, system assumptions
- Experiments, metrics, baselines, and which results are comparable
- Limitations, missing details, and reproduction risks

Minimum reading coverage for a full report:

- Title, abstract, introduction
- Method/architecture/algorithm section
- Training or implementation details
- Experiments/results and ablations
- Limitations/conclusion
- Appendices containing hyperparameters, prompts, data, or evaluation details

Keep a compact evidence inventory while reading: `paper`, `section/page`, `fact`, `confidence`. If a detail is absent or not read, write `未在论文中提及` rather than guessing.

### 4. Select Original Figures and Tables

Figures are evidence, not decoration.

Asset priority:

1. Prefer original embedded PDF assets or paper-provided images/tables. Use tools such as `pdfimages -list` and `pdfimages -j -png`.
2. If the figure is vector-only, render the page at high DPI and crop only the specific figure/table region after visual inspection.
3. If the visual would be blurry, incomplete, or low-signal, omit it and rebuild the point as a styled HTML table/list/card.

Figure quality gates:

- Never use random whole-page screenshots as filler.
- Never add a figure before reading its section and caption.
- Place each figure exactly where its explanation is needed: inside or immediately after the mechanism, formula, experiment, or ablation item it supports. Do not collect figures into a detached block after a method list; if a figure visualizes a formula, put it next to that formula with a one-sentence purpose before the image.
- Do not rely on `pdfimages` blindly. Verify extracted assets against a rendered PDF page; arXiv PDFs often split plots, legends, axes, or labels across separate objects.
- Preserve every panel, axis label, legend, table boundary, and subfigure label such as `(a)`, `(b)`, `(c)`.
- Do not include paper caption/body text inside a cropped image unless it is intentionally part of the figure.
- Do not put paper figures in fixed-height containers with `overflow: hidden`.
- Do not stretch low-resolution images to full width. A main/full-width figure should normally be at least 1600 px wide or roughly 2x expected CSS display width.
- For large or dense figures, prefer a compact inline preview rather than forcing the image to dominate the page. The preview must be clickable/tappable to open a larger lightbox/modal view that preserves the readable original dimensions.
- Every embedded figure/table needs a caption and a nearby interpretation block explaining axes/rows/modules, takeaway, support for the paper claim, and caveats.
- Keep an asset manifest: figure/table id, PDF page, extraction method, source dimensions, embedded dimensions, and completeness check.

### 5. Write the HTML Report

Build the final HTML through `scripts/report_builder.py` whenever possible. Do not create a Markdown report as an intermediate deliverable.

Fixed-module builder usage:

```bash
cd "$SKILL_DIR"
python3 scripts/report_builder.py /path/to/report_spec.json --output /path/to/final_report.html
python3 scripts/report_builder.py --demo single --output /tmp/paper_reader_single_demo.html
python3 scripts/report_builder.py --demo multi --output /tmp/paper_reader_multi_demo.html
```

Or import the builder from Python and fill the module content directly:

```python
from scripts.report_builder import (
    latex_formula,
    method_item,
    metric,
    meta,
    mini_grid,
    note,
    paper_card,
    pill,
    render_report_from_spec,
    result_table,
    screenshot_figure,
    term,
)

spec = {
    "mode": "single",  # "single" or "multi"
    "title": "Paper title",
    "brand": "Paper Reader · Short Name",
    "pills": [pill("arXiv:2602.10445v2", "indigo")],
    "lead": "Reader-facing one-paragraph summary.",
    "metadata": [meta("作者", "Authors"), meta("来源", {"html": "<a href='...'>PDF</a>"})],
    "tldr": ["Plain TL;DR line 1.", "Plain TL;DR line 2."],
    "metrics": [metric("+4.62%", "Primary reported gain")],
    "sections": [
        {
            "id": "method",
            "title": "方法机制",
            "lead": "What this section explains.",
            "blocks": [
                    terms_block([
                        method_item(
                            "Named improvement",
                            [
                                "先写它修复的 failure mode，再写信号如何改变。",
                                "公式和图必须跟在这个改进下面，不要放到章节末尾。",
                            ],
                            formulas=[
                                latex_formula(r"L_{\mathrm{method}}(\theta)=\sum_i x_i", note="Display MathJax only for real equations.")
                            ],
                            figures=[
                                screenshot_figure("/abs/path/paper_figure.png", "Original Figure 1", "Caption", "Interpretation")
                            ],
                        )
                    ], title="机制拆解"),
                    result_table(["Metric", "Value"], [["HR@5", "+4.62%"]]),
            ],
        }
    ],
}
html = render_report_from_spec(spec)
```

Module contract:

- Single-paper reports use `mode: "single"`: fixed UniSID-style hero card, metadata panel, TL;DR panel, metric cards, numbered sections, formula blocks, screenshot figure blocks, tables, and source section.
- Multi-paper reports use `mode: "multi"`: compact GRPO-style hero, problem/comparison sections, then one fixed `paper_card(...)` per paper. Each card should include metadata pills, mechanism terms, formula blocks, experiment/result table, and caveats when relevant.
- Figures must go through `screenshot_figure(...)` or a JSON block with `"type": "figure"` and local `"path"`; the renderer defaults `source_kind` to `"screenshot"` and embeds the image as base64 `data:`. Do not link loose local image paths or external decorative images.
- Formulas must go through `latex_formula(...)` or a JSON block with `"type": "formula"` and `"latex"`; the renderer wraps display equations for MathJax. Use `.param` HTML spans for short inline symbolic mentions in prose.
- Named improvements must be represented with `method_item(...)` or a `terms_block` item whose `details` list contains the relevant `latex_formula(...)` and `screenshot_figure(...)` blocks. The builder rejects standalone formula/figure blocks inside method/mechanism sections unless `scope: "section"` is explicitly set for a whole-section summary.
- Tables must use `result_table(...)` or a JSON block with `"type": "table"` so wide content is always horizontally scrollable.
- Use raw HTML only when intentionally needed, by passing `{"html": "..."}` in a text slot. Plain strings are escaped by default.

For multi-paper deep-read reports, use `mode: "multi"` in `scripts/report_builder.py` and preserve this reader-facing structure unless the user asks otherwise:

- Sticky top navigation, compact hero/summary, pill metadata, TL;DR lines, and summary metric cards.
- A problem/decision mapping section near the top when the papers share a common research thread.
- Optional tutorial section for concepts that the user is likely to confuse, using collapsible `<details>` or glossary popovers.
- One `card p-5 issue` article per paper, with short metadata pills, a mechanism-focused introduction, definition-list style method explanation, experiment/result table, and caveat/interpretation callout.
- A method comparison table after the paper cards.
- Optional landing/engineering advice section only when it adds value; omit reading-order sections unless the user asks for them.
- A source table with explicit `arXiv` and `PDF` link chips for every paper, plus project/code links when available.

If the builder cannot cover a genuinely unusual report shape and you fall back to `references/multi_paper_deep_read_template.html`, remove all GRPO-specific text, section titles, links, glossary entries, tables, and examples that do not belong to the new report. Keep only the layout, CSS utilities, and proven interaction patterns.

Content requirements:

- Chinese + English mixed style; keep technical terms in English when standard.
- Fill paper/source metadata completely where useful: title, authors, affiliations/company, venue/year/source, arXiv/original URL, DOI when available, version, and code availability. Do not surface workflow metadata such as local PDF paths, generation date, "output type", or validation notes in the first viewport.
- Include TL;DR, methodology/mechanism, experiments, limitations, reproduction risks, and implementation takeaways when relevant.
- Do not skip experiments just because a paper is mostly mechanistic or critical. For each included paper, add a concise experiment/results section with the most important reported numbers or curves, unless the paper truly has no experiments.
- Format TL;DR as plain readable lines, not as a single dense paragraph. For multi-paper reports, use one normal-weight line per method or paper, e.g. `DAPO：...`; do not bold method names or make the TL;DR look like a table unless the user asks for a table.
- Match the user's requested focus. If the user asks for mechanisms, principles, or "原理", prioritize causal explanation over hyperparameter lists; implementation details can be omitted or moved to a short note. If the user asks for reproduction or engineering, then prioritize hyperparameters, batch sizes, rollout counts, optimizer, LR, context length, reward design, clipping, data, hardware, and training duration.
- Distinguish author claims, direct evidence, and your interpretation.
- Explain non-obvious mechanisms at tutorial depth: what failure mode it fixes, why the previous objective/system causes that failure, what mathematical or systems principle the new method changes, how the signal flows through training, a small concrete example, and the caveat. Do not leave mechanism sections as label-plus-one-sentence summaries.
- When a method has named sub-improvements, keep each sub-improvement's prose, formulas, and figures together in the same item/card. Readers should not have to match a standalone formula or figure back to a preceding method name.
- When a mechanism paragraph uses multiple RL/ML prerequisites such as value model, reward model, advantage, GAE, TD error, bootstrapping, credit assignment, entropy, or KL, first define the objects and their roles before explaining the paper's fix. Prefer a compact "signal flow" explanation from observed reward to token-level update, plus one concrete trajectory example. Do not assume these terms are self-evident just because they are standard.
- Split dense mechanism text into short paragraphs. A mechanism item should usually contain 2-4 short `<p>` blocks rather than one long `dd` or bullet. Each paragraph should express one step of the reasoning chain.
- Use concise formal headings such as `实验结果`, `实现细节`, `方法机制`, `复现风险`. Avoid colloquial question headings such as `为什么重要` or `怎么读`.

Layout requirements:

- Single standalone HTML file with sticky top nav, reader-facing hero, summary cards, section cards, styled tables, readable formulas, and optional original figures.
- Do not place an internal "reading metadata" card in the hero. If source coverage, comparability notes, or report caveats are useful, put them in the sources/appendix section as concise reader-facing notes.
- Include local CSS fallback for core utilities used by the page: `grid`, `flex`, spacing, widths, typography, responsive columns, tables, figures, and code blocks. Do not rely solely on Tailwind CDN or any external stylesheet.
- Keep section spacing compact; avoid large blank gaps between headings and content.
- Avoid dense two-column cards for long Chinese prose, formulas, or many variables. Prefer one-column flow, definition lists, compact tables, or separated formula blocks.
- Do not create standalone formula/image galleries for a method section. A formula or figure may be a top-level block only when it summarizes the whole section; otherwise place it under the specific improvement, baseline, ablation, or result it explains.
- Avoid wall-of-text callouts. Use definition lists, small tables, or stacked items when summarizing multiple methods.
- If a table cell mentions multiple papers/methods, split them into a short list inside the cell instead of joining them with semicolons.
- For jargon that may confuse readers, prefer a small click-to-open glossary popover on the term instead of adding a long parenthetical explanation into the paragraph. Glossary popovers must be click/tap triggered, not hover-only tooltips, so they work on mobile and match existing report behavior. Use the established pattern: `<span class="glossary" data-glossary><button type="button" class="glossary-trigger" aria-expanded="false" aria-controls="...">term</button><span id="..." class="glossary-popover" role="tooltip"><span class="glossary-title">...</span>...</span></span>` plus JavaScript that toggles `.is-open`, closes other popovers, and closes on outside click / Escape.
- For abbreviations or compact technical terms, the first meaningful occurrence should use a glossary popover whose title expands the full English name, for example `GAE: Generalized Advantage Estimation` or `TD error: Temporal-Difference Error`, and whose body gives the Chinese role/intuition in the current paper context.
- During report review, if the user asks a conceptual follow-up, answer it first. Once the explanation is clear or stable, fold the distilled answer back into the report as a glossary popover near the relevant term, so the report accumulates the user's clarified understanding.
- Keep `letter-spacing: 0` for Chinese-heavy reports. Do not use negative tracking classes on headings or card titles.
- Do not nest cards inside cards. Cards are for repeated items, modals, or framed tools, not for every section wrapper.
- Tables must be wrapped in horizontal scroll containers when wide.
- Large figure previews should stay visually secondary to the surrounding explanation. Use stable max-width/max-height constraints for the inline preview, and implement a click/tap lightbox with the full image, close button, outside-click close, Escape close, focus handling, and responsive max-width/max-height so the enlarged figure is readable on desktop and mobile.

Formula requirements:

- Use MathJax only where it improves clarity.
- Do not put multiple inline MathJax formulas inside long Chinese bullets, table cells, or narrow cards; they can wrap into vertical fragments.
- Do not use inline MathJax inside formula notes, captions, or narrow definition-list cells for short symbolic mentions such as objective names, loss names, bounds, or scalar variables. Use nonwrapping `.param` spans instead, for example `<span class="param">J_DAPO</span>` and `<span class="param">L = -J</span>`.
- Keep explanatory prose outside display equations as plain text paragraphs. Do not mix explanatory bullets, `<br>` line breaks, and display MathJax in the same visual block in a way that makes symbols render on their own lines.
- Use short nonwrapping parameter spans such as `<span class="param">eps_low</span>` for simple variables in prose.
- Reserve display MathJax `$$...$$` for real equations and put prose explanation before/after the block.
- Display formulas belong next to the mechanism, objective, bound, or loss they define, not in a detached formula section. If several methods each have formulas, put each formula under its method item.
- Use `\mathrm{...}` for semantic labels such as `SID`, `Emb`, and model/module names.

Visual requirements:

- Use original paper figures/tables only when they materially help the report.
- Embed selected assets as base64 `data:` images only after completeness and readability checks.
- Do not include Mermaid unless the user explicitly asks for Mermaid. Reports must not contain Mermaid scripts, `.mermaid` blocks, or `mermaid.initialize`.
- If no reliable original visual is needed, use styled HTML tables/lists instead of invented diagrams.

### 6. Validate Before Delivery

Treat validation as a required quality gate. Do not stop because a script ran successfully.

Required checks:

- Run `python3 -m html.parser <report.html>` and fix parse errors.
- Search the final report for unfinished/forbidden content: `mermaid`, `flowchart`, `{{`, `TODO`, `placeholder`, broken local paths, accidental tool-output dumps, unintended screenshots.
- Verify the page still has sane structure when external CSS fails. If grids, spacing, or nav collapse without network access, add local CSS fallback.
- Inspect dense cards, lists, formulas, and tables at medium width. Reject layouts where words, variables, or MathJax fragments stack vertically.
- Confirm all important formulas are valid MathJax and not corrupted by escaping.
- If images are embedded, decode/list dimensions, compare with the asset manifest and rendered PDF page, and reject incomplete or blurry figures.
- Verify every embedded figure/table has a substantive interpretation block nearby.
- Check that every formula and embedded figure answers an immediately adjacent paragraph/item. If it depends on a specific improvement, move it into that improvement instead of leaving it as a standalone card.
- For large figures, verify the inline preview is not oversized and the click/tap enlargement works: the modal opens, shows the uncropped readable image, and closes by button, outside click, and Escape.
- Run `python3 "$SKILL_DIR/scripts/report_lint.py" <report.html>` and fix every issue. Treat lint failure as a report bug, not as optional advice.
- Confirm the report content covers the reading inventory, especially implementation details and limitations.
- Visually inspect the generated HTML when possible. If the artifact looks bad, revise it before returning the path.

### 7. Deliver

Return the final HTML path and briefly state the validation performed. Mention any unavailable details or papers that could not be fetched/read.

### 8. Generate Xiaohongshu Screenshots When Requested

When the user asks for 小红书 / XHS screenshots for a paper report, or says "我要发小红书" / "发小红书", use the fixed script:

```bash
cd "$SKILL_DIR"
node scripts/xhs_screenshots.mjs /path/to/report.html
```

If the bundled Node runtime is available in the Codex desktop workspace dependencies, discover it at runtime and prefer that executable:

```bash
$BUNDLED_NODE scripts/xhs_screenshots.mjs /path/to/report.html
```

Default behavior:

- Output directory: `<report-dir>/xhs_screenshots/<report-file-name>/`.
- Image size: `1080 x 1440`, suitable for Xiaohongshu carousel posts.
- Mode: `auto`, which captures the cover and each main `section[id]`; if a report has no sections, it falls back to full-page vertical slices.
- Extra outputs: `00_contact_sheet.png`, `manifest.json`, and a sibling `.zip` archive.
- Copy outputs: `xhs_copy.md` and `xhs_copy.json`. The script extracts title/brand/pills/TL;DR/metadata from the report and generates a conservative Xiaohongshu draft.

Useful variants:

```bash
node scripts/xhs_screenshots.mjs /path/to/report.html --mode slices --max 8
node scripts/xhs_screenshots.mjs /path/to/report.html --target '#overview' --target '#method' --target 'Table 1'
node scripts/xhs_screenshots.mjs /path/to/report.html --out-dir /path/to/xhs_output --archive
```

Quality gate:

- Open or inspect `00_contact_sheet.png` after generation.
- If a section screenshot starts too low or cuts an important card, rerun with explicit `--target` values or a JSON `--config`, instead of creating a new ad-hoc browser script.
- Do not include `00_full_page.png` in the Xiaohongshu upload set; it is only an archive when `--archive` is used.
- Check `xhs_copy.md`. If it contains `【补公司】` or warnings, fill company/affiliation from the report before replying.

After screenshots, always provide Xiaohongshu copy in this fixed structure and title formula:

- `标题`：给 3 个候选，控制在 18-28 个中文字符左右，必须包含 `公司/机构 + 方法名 + 主要解决问题`。例：`Baichuan DCPO：修GRPO零梯度`、`NVIDIA GDPO：修多reward归一化`。不要只写方法名或只写论文结论。
- `文案`：一段可直接发布的正文，3-6 个短段落；第一段说这篇论文解决什么问题，第二段解释核心机制，第三段总结实验或工程启发。用中文为主，必要技术词保留英文。
- `Tags`：8-12 个，以 `#` 开头；混合论文主题、方法名、技术方向和读书笔记类标签。

Style rules:

- 不写“家人们”“狠狠”“封神”等泛营销语。
- 不把未在报告/论文中支持的结论写成事实。
- 不要默认把文案写入 Markdown 或其他文件；在最终回复里直接给出完整标题候选、文案、Tags，并附截图目录和 zip 路径。

## Multi-Paper Mode

When comparing papers or surveying a topic:

1. Build a source list with official links.
2. Fetch/read each included paper enough to support its summary.
3. Use `scripts/report_builder.py` with `mode: "multi"` for multi-paper intensive reading reports, especially when the user asks to “精读”, “完整调研”, “重新整理”, or iteratively refines a reading report.
4. Generate one comparison HTML unless the user explicitly asks for separate reports.
5. Put a problem mapping or comparison table near the top.
6. Compare approach, architecture/training recipe, data, results, limitations, implementation risk, and when to use each method.
7. Avoid false ranking when model sizes, data, context length, or compute differ.

## Error Handling

- If arXiv search fails, try Semantic Scholar, official project pages, publisher/conference pages, or the user-provided URL.
- If PDF download fails, use the official abstract/project page for metadata and clearly mark full-text coverage as incomplete.
- If a paper is paywalled, report the limitation and use only accessible official metadata unless the user provides the PDF.
- If the user requested an output directory that does not exist, create it when permitted.
