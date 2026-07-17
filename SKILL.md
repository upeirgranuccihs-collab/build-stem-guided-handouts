---
name: build-stem-guided-handouts
description: Create textbook-aligned, print-ready Chinese high-school mathematics, physics, or chemistry guided handouts, matching teacher keys, stable LaTeX/PDF artifacts, and multi-lesson teaching progressions for weak-foundation students. Use when a model must research current textbook scope, split new knowledge into teachable lessons, generate student and teacher versions, calibrate questions and solutions, enforce fixed A4 styling and page breaks, compile and visually audit PDFs, or package a repeatable handout workflow that must remain consistent across models.
---

# Build STEM Guided Handouts

Use a manifest-first workflow. Let the language model create and justify structured content; let bundled scripts validate, render, compile, and inspect the documents. Never let a model freely redesign the LaTeX layout when stable pagination is required.

## Required deliverables

Produce these artifacts unless the user narrows the request:

1. `lesson.manifest.json` containing sources, scope, knowledge points, questions, solutions, and internal learner calibration.
2. `student.tex` and `student.pdf`.
3. `teacher.tex` and `teacher.pdf`, rendered from the same manifest.
4. `evidence.json` recording textbook and question provenance.
5. `toolchain-lock.json`, `qa-report.json`, checksums, and page renders.
6. A multi-lesson progression when the request concerns a chapter, volume, or tutoring program.

Do not print these labels in either the student or teacher handout:

- `适用对象`
- `本课暂缓`
- `课堂规则`

Keep learner baseline and scope boundary as internal manifest fields when needed; the renderer must not expose them.

## Read the required references

Before creating content, read:

- [manifest-contract.md](references/manifest-contract.md) for the model-independent input and output schema.
- [source-policy.md](references/source-policy.md) for textbook, curriculum, and question provenance.
- [instructional-design.md](references/instructional-design.md) for weak-foundation lesson design and question progression.
- [layout-pagination.md](references/layout-pagination.md) for locked typography, page budgets, answer spaces, and semantic page breaks.
- [qa-calibration.md](references/qa-calibration.md) for content parity, numerical checks, compilation gates, and visual review.
- [portability-failures.md](references/portability-failures.md) for toolchain locking, cross-model behavior, and failure states.

Also read [subject-rules.md](references/subject-rules.md) for the selected subject. Read [course-progression.md](references/course-progression.md) when planning more than one lesson.

For the exact People’s Education Press mathematics and chemistry Selective Compulsory Volume 1 program, also read [renjiao-optional1-math-chem-progression.md](references/renjiao-optional1-math-chem-progression.md).

## Workflow

### 1. Establish the textbook anchor

Confirm publisher, edition, volume, chapter, section, and school order. Prefer a user-provided cover and contents page. If unavailable, verify against an official textbook platform, publisher, curriculum standard, or education authority.

Do not infer printed page numbers. Record printed and PDF page numbers separately. If the edition or scope cannot be verified, set status to `BLOCKED_SOURCE` and label outputs as a draft.

`verified` requires a matching user-provided or official textbook anchor. A secondary source alone never authorizes verified status.

### 2. Define lesson scope before writing questions

Split a 120-minute lesson into two or three load-bearing modules for weak-foundation students. Diagnose only prerequisites required by the current lesson. Record internal `scope_boundary` so the model does not overload the lesson, but do not print a “本课暂缓” row.

Create measurable objectives, a knowledge dependency map, a short prerequisite diagnostic, repeated concept-example-practice-correction loops, controlled integration, an exit check, graded homework, and mastery tracking.

### 3. Build the manifest

Copy `assets/handout-manifest.example.json` and replace all sample content. Use stable question IDs. Store the full answer and independent verification for every scored item, even when the student version must hide them.

Use plain text in non-`_tex` display fields; the renderer escapes it. Double JSON backslashes in TeX fields. Never insert layout, spacing, page-break, font, color, answer-box, homework-tier, file-input, or template-control commands into content.

Set `internal.experimental_content` explicitly. When it is true, create `experiments` records with mode, safety class, setting, hazards, PPE, waste route, replacement evidence and limitation, and source IDs. Residential tutoring permits only low-risk student micro-experiments.

Every claim and question must have a source type. Use exact historical Gaokao labels only after verifying year, region or paper, subject, wording, and official answer. Otherwise label the item `原创` or `高考典型模型改编`.

### 4. Validate content before rendering

Run:

```text
python scripts/validate_manifest.py lesson.manifest.json
```

Resolve every error. Do not bypass missing answers, duplicate IDs, invalid difficulty, absent source links, untrained knowledge points, student-answer leakage, or missing teacher coverage.

Unknown fields and duplicate reference entries fail validation. Local evidence files must exist and match their declared SHA-256. `draft-needs-source` may render a draft but can never compile to `PASSED`.

Perform subject-specific independent recalculation from [subject-rules.md](references/subject-rules.md). A model-generated answer is not evidence that the answer is correct.

### 5. Render both versions from one source

Run:

```text
python scripts/build_handout.py lesson.manifest.json --out-dir dist/<lesson-slug>
```

The renderer copies the locked `stemhandout.sty` and fills the student and teacher templates. Do not manually edit one generated version. Change the manifest or the shared style, then rebuild both.

### 6. Compile and run automated PDF gates

Run:

```text
python scripts/compile_and_qa.py dist/<lesson-slug>
```

Require XeLaTeX and Poppler. Compile until references stabilize, up to three passes. Treat missing glyphs, undefined references, font substitution, malformed environments, page-size drift, answer leakage, or overfull boxes above the configured tolerance as failures.

The compiler enforces the bundled toolchain and renderer contract, disables shell escape, clears stale outputs, checks both sources and every PDF page, and rejects changed renderers, templates, copied styles, or build inputs. A different renderer, template, style, or toolchain requires a deliberate version update and complete math-and-chemistry regression QA.

The script renders every page at 200 dpi and creates contact sheets. Automatic success means only `AUTOMATED_PASSED_NEEDS_VISUAL`.

### 7. Inspect every rendered page

View every student and teacher page, not only the contact sheet. Check cropping, overlap, formulas, chemical symbols, diagrams, table widths, orphan headings, split question blocks, broken answer boxes, unintended blank pages, page density, gray-scale readability, and student-answer leakage.

After actual page-by-page review, run:

```text
python scripts/mark_visual_qa.py dist/<lesson-slug> --student all --teacher all --reviewer <name>
```

Only status `PASSED` may be described as “可直接打印”. If the current model cannot view images, retain `QA_BLOCKED` and say that visual verification remains.

### 8. Plan a sequence when requested

For a chapter or volume, produce a lesson table containing lesson number, textbook anchor, topic, prerequisite bridge, measurable completion threshold, experiment or diagram requirements, assessment gate, and internal scope boundary. Base progression on textbook dependency, not page count alone.

Use trigger-based remediation lessons rather than hiding prerequisite gaps inside harder practice. Put chapter reviews and delayed retrieval into the plan.

## Locked layout rule

Use `assets/stemhandout.sty`, `student-template.tex`, and `teacher-template.tex` without model-authored style overrides. Do not shrink the global font, line spacing, margins, or tables to rescue a crowded page. Fix layout by shortening redundant prose, selecting a larger answer-space class, splitting at a semantic boundary, or starting a block on the next page.

## Output status

Use exactly one of these final states:

- `BLOCKED_SOURCE`
- `CONTENT_FAIL`
- `PARITY_FAIL`
- `TOOLCHAIN_FAIL`
- `LAYOUT_FAIL`
- `QA_BLOCKED`
- `AUTOMATED_PASSED_NEEDS_VISUAL`
- `PASSED`

Never silently downgrade the engine, substitute an unverified textbook, invent a source, or claim a visually unreviewed PDF is complete.
