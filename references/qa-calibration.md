# Quality Gates and Calibration

## Gate sequence

Use these gates in order:

1. Source gate.
2. Scope and dependency gate.
3. Content and answer gate.
4. Student-teacher parity gate.
5. LaTeX source gate.
6. Compilation gate.
7. Automated PDF gate.
8. Page-by-page visual gate.

Do not skip an earlier gate because a later artifact looks plausible.

## Content and answer gate

For every scored item:

1. Solve from the stem without reading the proposed answer.
2. Compare the independent solution with `answer_tex` and `solution_tex`.
3. Reverse-check or use a second method when possible.
4. Check units, conditions, signs, domains, special cases, and numerical magnitude.
5. Check that the difficulty and answer-space class match the actual work.
6. Check that the item depends only on introduced or prerequisite knowledge.

If two independent solutions disagree, set `CONTENT_FAIL`; do not vote or average.

## Coverage and parity gate

Build these sets:

- student scored question IDs;
- teacher answer IDs;
- knowledge-point IDs referenced by each item;
- source IDs referenced by each claim and item.

Require:

- all IDs unique;
- student scored IDs exactly equal teacher answer IDs;
- normalized stems and order identical between versions;
- each module has example, independent practice, and model problem;
- each knowledge point reaches homework or integration;
- every source ID resolves;
- only example solutions are visible in the student version.

Hash normalized stems and store the hashes in `checksums.json`.

## LaTeX gate

Require:

- exactly one `\begin{document}` and one `\end{document}`;
- UTF-8 encoding;
- no placeholders such as `TODO`, `TBD`, or `待填写`;
- no forbidden printed labels;
- balanced braces and environments;
- only allowed answer-space macros;
- no model-authored geometry, font, color, or page-size override.

Plain-text fields are escaped by the renderer. Model-authored TeX fields are scanned for layout, spacing, page-break, size, template, and file-input commands before rendering. Generated sources are checked again for the locked document class, the sole `stemhandout` package, balanced braces and environments, exact question order, and exact stem coverage in both versions.

## Compilation gate

Use XeLaTeX with:

```text
-no-shell-escape -interaction=nonstopmode -halt-on-error -file-line-error
```

Compile until references stabilize, up to three passes.

Fail on:

- nonzero exit code;
- missing glyph;
- undefined control sequence;
- undefined reference after final pass;
- font substitution or unavailable locked font;
- malformed or unclosed environment;
- overfull box greater than 0.5 pt;
- missing PDF.

Record underfull warnings but do not automatically fail unless visual inspection shows a defect.

Before compilation, remove stale PDFs, auxiliary files, extracted text, and page renders. Compare the copied style and toolchain lock with the installed Skill, verify all build-input checksums, require the locked TeX Live, Poppler, and Pillow versions, disable shell escape, and fail if references do not stabilize after three passes.

## Automated PDF gate

Require:

- A4 page size within 0.5 pt;
- stable page count after final compile;
- unique sequential pages;
- no unexpected blank page;
- no stale renders from an earlier build;
- text extraction contains expected title and question IDs;
- student extraction does not contain `参考答案`, `评分点`, or teacher-only fields.

Render every page at 200 dpi. Create full-resolution page PNGs, a contact sheet, and a gray-scale contact sheet.

## Page-by-page visual gate

Inspect every page at full size. Check:

- clipping, overlap, missing text, black squares, or unreadable glyphs;
- formulas, radicals, superscripts, subscripts, matrices, vectors, units, and chemical equations;
- diagram labels, arrows, axes, and legends;
- table width, row breaks, repeated headers, and empty columns;
- orphan headings or a title at the bottom of a page;
- question stem separated from its answer box;
- answer box split across pages;
- accidental blank or nearly blank page;
- unexpected large empty area not serving as answer space;
- density so high that annotation becomes impractical;
- gray-scale hierarchy and contrast;
- student-answer leakage.

The contact sheet helps locate anomalies but does not replace full-page review.

## Change impact

After a content change, rebuild both versions and recheck the affected question, parity hashes, compilation, and every page whose pagination changed.

After a renderer, template, or style change, rebuild and visually inspect all pages of at least one math sample and one chemistry sample. Increment `renderer_version` and/or `template_version` as applicable, then refresh the locked hashes deliberately.

## Passing status

Automated checks may set only `AUTOMATED_PASSED_NEEDS_VISUAL`. A reviewer who actually inspected all rendered pages may set `PASSED` by using `mark_visual_qa.py`.

`mark_visual_qa.py` rechecks the manifest, TeX, style, lock, PDF, every page PNG, and both contact-sheet hashes. Missing, changed, or stale artifacts set `QA_BLOCKED`; a previous visual review never carries across a rebuild.

If visual review finds a defect, run the command with `--fail --notes "..."`; the report records the reviewer and defect and changes status to `LAYOUT_FAIL`. Contact-sheet locations in the report are relative to the build directory, so a complete artifact folder remains self-contained after it is moved.
