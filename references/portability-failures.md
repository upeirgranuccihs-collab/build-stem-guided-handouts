# Portability and Failure Policy

## What portability means

Any capable model may create the JSON manifest by following the same schema. Consistent PDF pagination is guaranteed only when the same manifest, style version, fonts, XeLaTeX toolchain, and renderer are used.

Do not claim pixel-identical output across different TeX distributions or font versions. Record the toolchain in `qa-report.json` and `checksums.json`.

## Model-independent division of labor

The model may:

- research sources;
- select lesson scope;
- write explanations, examples, questions, and solutions;
- assign sources and difficulty;
- inspect rendered pages and decide content revisions.

The model may not:

- redefine page geometry, fonts, colors, or headers;
- manually maintain separate student and teacher copies;
- bypass manifest validation;
- label an unverified question as a real exam item;
- mark visual QA passed without viewing every page.

## Toolchain discovery

Find these tools in order:

- `xelatex`;
- `pdfinfo`;
- `pdftoppm`;
- `pdftotext`;
- Python 3.10 or newer;
- Pillow.

Read `assets/toolchain-lock.json` before compilation. The shipped v1.0 style requires TeX Live 2026, Poppler major 25, and Pillow major 12. The lock also contains the renderer version plus SHA-256 hashes for `build_handout.py`, both templates, and the shared style. `build_handout.py` and `compile_and_qa.py` reject any contract drift, a modified copied lock/style, or generated source changed after rendering. Changing the renderer, either template, the style, or the toolchain requires a deliberate renderer/style version update and full math and chemistry visual regression tests.

Do not silently use pdfLaTeX, wkhtmltopdf, browser print, Word export, or ReportLab as a replacement. A different engine requires a new style version and full validation.

## Failure states

- `BLOCKED_SOURCE`: edition, chapter, or core claim cannot be verified.
- `CONTENT_FAIL`: ambiguous problem, conflicting answer, missing condition, unsafe experiment, or out-of-scope dependency.
- `PARITY_FAIL`: student and teacher ID, stem, order, or answer coverage mismatch.
- `TOOLCHAIN_FAIL`: required engine, fonts, package, or renderer missing.
- `LAYOUT_FAIL`: overflow, broken page block, blank page, clipping, or density defect.
- `QA_BLOCKED`: page images cannot be viewed by the current environment.
- `AUTOMATED_PASSED_NEEDS_VISUAL`: automated gates passed; visual review remains.
- `PASSED`: source, content, parity, compilation, automated PDF, and visual gates passed.

## Recovery rules

- If a source is missing, produce a clearly marked draft manifest; do not claim textbook alignment.
- If a real-question source is incomplete, relabel it as adapted or original and remove year/region.
- If an answer is disputed, remove or rewrite the item until independent methods agree.
- If parity fails, rebuild both versions from the corrected manifest.
- If the page is crowded, split or move semantic blocks; do not shrink global typography.
- If the page is unexpectedly sparse, check answer-space intent and page-break rules before compressing.
- If the engine is missing, deliver manifest and TeX with `TOOLCHAIN_FAIL` only.
- If images cannot be inspected, deliver with `QA_BLOCKED`, never “可直接打印”.

## Encoding

Store JSON, Markdown, YAML, Python, TeX, and reports as UTF-8. Invoke Python in UTF-8 mode on Windows when the default locale is not UTF-8. Treat replacement characters or garbled Chinese as a build failure.
