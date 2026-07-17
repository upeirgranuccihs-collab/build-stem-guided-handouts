# Layout and Pagination Specification

## Locked style

Use `assets/stemhandout.sty` version `stemhandout-v1.0`. The model must not override geometry, fonts, line spacing, color palette, header, footer, answer-box style, or break penalties.

The locked values are:

- A4 portrait, one-sided print.
- Top 17 mm, bottom 18 mm, left 18 mm, right 18 mm.
- 11 pt document body with FandolSong for Chinese body text, FandolHei for bold Chinese headings, TeX Gyre Termes for Latin text, and Latin Modern Math.
- Line spread 1.18 and paragraph gap 4 pt.
- Main blue `#244A6B`, pale blue `#EAF2F7`, gray `#F3F4F6`, green `#276E5A`, orange `#B85C20`.
- Information must remain understandable in gray-scale print.
- Header: subject, short title, role, page number.
- Footer: style version only.

Do not use emoji, OS-dependent icons, proprietary fonts, underscore answer lines, decorative rule lines, or color alone to encode meaning.

## Spacing scale

Use only these conceptual spacing classes:

- 4 pt: related line or list-item separation.
- 8 pt: subsection internal separation.
- 12 pt: block separation.
- 18 pt: major transition.

Do not add ad hoc `\vspace` values to rescue individual pages. Use answer-space classes or semantic breaks.

## Semantic break rules

The style sets:

```latex
\raggedbottom
\widowpenalty=10000
\clubpenalty=10000
\displaywidowpenalty=10000
```

The renderer must insert:

- `\NeedSection` before a major heading; require at least 36 mm.
- `\StartModule` before a new module; require at least 70 mm.
- `\NeedExample` before an example; require at least 55 mm.
- `questionblock` around each independent question and its answer box.
- `\Needspace{85mm}` before a student experiment subsection so its heading and first safety box remain together; later experiment boxes require 58 mm each.
- `\NewMajorSection` before student integration and student homework. Use `\NeedSection` for every teacher answer group, including integration, so short groups may share a page without orphaning headings or creating sparse trailing pages.

Do not leave a heading as the last line of a page. Do not split a question stem from its answer box. Do not split a table row. Do not insert an even-page filler in one-sided mode.

Teacher answer boxes are breakable only when they do not fit on one page. A continued box repeats its title with “（续）”. Natural paragraph line breaks are allowed, so every continuation page must be visually checked; when a long derivation has meaningful numbered steps, author `solution_tex` with paragraph boundaries between those steps so TeX has safe break opportunities.

## Answer-space classes

Use the smallest class that still supports the expected student work:

| Class | Height | Typical use |
|---|---:|---|
| `short` | 12 mm | choice, fill, brief judgment |
| `reason` | 24 mm | explanation or one derivation |
| `routine` | 42 mm | standard calculation |
| `multi` | 62 mm | multi-step integration |
| `proof` | 82 mm | proof, experiment design, long modeling |

The answer area must be at least 1.2 times the estimated handwritten height of the standard teacher solution. If a stem plus required space cannot fit on one page, split the problem by meaningful subparts. Never shrink global text.

## Page-budget guidance

For a 120-minute weak-foundation handout, target:

- Student version: 8--12 pages.
- Teacher compact key: 4--8 pages.

Treat these as density guides, not hard caps. A page with more than 45% unplanned whitespace or with visually cramped formulas requires review. Large intentional answer space is not wasted space.

## Tables

Use `tabularx` for short tables and `longtable` for mastery tables. Avoid vertical rules. Keep headers repeated on every long-table page. Do not globally scale a table. Shorten text, adjust column allocation within the locked width, or split the table semantically.

## Diagrams

Prefer TikZ or another vector format. Keep labels at printable size. Verify all directions, vertices, reaction arrows, axes, units, and legends. A diagram must not depend on color alone; use labels and line styles.

## Layout repair order

When a page fails:

1. Remove redundant prose or duplicated instructions.
2. Move the next semantic block to a new page.
3. Split a long problem at a real subtask boundary.
4. Select the correct answer-space class.
5. Simplify a diagram without removing meaning.

Never reduce global font size, margins, line spacing, or formula size.
