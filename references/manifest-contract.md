# Manifest Contract

## Purpose

Use JSON as the boundary between any content model and the deterministic renderer. A model may propose content, but it must not control page geometry, fonts, colors, headers, answer-box construction, or page-break commands.

## Required top-level fields

```json
{
  "schema_version": "1.0",
  "template_version": "stemhandout-v1.0",
  "subject": "math",
  "lesson": {},
  "textbook": {},
  "internal": {},
  "experiments": [],
  "sources": [],
  "goals": [],
  "knowledge_map_tex": "",
  "diagnostics": [],
  "modules": [],
  "comprehensive": [],
  "exit_check": [],
  "homework": [],
  "common_errors": [],
  "timeline": [],
  "mindmap_tex": ""
}
```

Allowed subjects are `math`, `physics`, and `chemistry`.

## Plain-text and TeX contract

Only fields ending in `_tex` may contain subject-matter TeX such as formulas, vectors, `mhchem`, and `siunitx`. All other display fields, including `verification`, are plain text and are escaped by the renderer. Do not put styling or page-layout commands in any field.

IDs must match `[A-Za-z0-9-]+`. JSON backslashes inside TeX fields must be doubled, for example `"$\\Delta H$"`.

The validator rejects document, package, file-input/output, macro-construction, font, color, geometry, spacing, page-break, size, box, and template-control commands. It also rejects model-authored answer-space and homework-tier macros; use `answer_space` and `tier` fields instead. Unknown object fields, duplicate ID-reference entries, empty optional rule fields, and whitespace-only strings fail validation.

## Lesson record

Require:

```json
{
  "number": 1,
  "title": "空间向量及其线性运算",
  "short_title": "空间向量起步课",
  "duration_minutes": 120,
  "prerequisites_tex": "...",
  "coverage_tex": "...",
  "homework_minutes": "30--35"
}
```

The renderer prints duration, textbook anchor, prerequisites, and coverage. It never prints learner baseline, scope boundary, target student, postponement labels, or classroom rules.

## Textbook record

Require:

```json
{
  "publisher": "人民教育出版社",
  "edition": "2019 人教A版",
  "volume": "选择性必修 第一册",
  "chapter": "第一章 空间向量与立体几何",
  "section": "1.1.1 空间向量及其线性运算",
  "anchor_tex": "人教A版《数学 选择性必修 第一册》第一章 1.1.1"
}
```

Do not add a page number unless an evidence record verifies it.

## Internal record

Keep these fields for model calibration but never render them:

```json
{
  "learner_baseline": "基础较弱；平面向量可能遗忘",
  "scope_boundary": ["数量积", "坐标法"],
  "diagnostic_evidence": [],
  "assumptions": [],
  "experimental_content": false,
  "content_status": "verified"
}
```

Allowed `content_status` values are `verified` and `draft-needs-source`.

`verified` requires at least one user-provided or official textbook source whose publisher, edition, volume, chapter, and section match the textbook record. A secondary cross-check cannot be the only evidence.

## Source record

Require a unique `source_id` and the fields described in `source-policy.md`.

If `local_file` is present, it must be a relative path contained within the manifest directory tree; absolute paths, `..` traversal, and symlink escapes fail validation. The file must exist and its required `sha256` must match before rendering.

An official exam source also requires:

```json
{
  "exam_meta": {
    "year": 2025,
    "region_or_paper": "全国卷",
    "subject": "数学",
    "wording_verified": true,
    "answer_source": "official answer URL or local source"
  }
}
```

## Experiment record

Keep `experiments` empty when `internal.experimental_content` is false. Otherwise require one or more records:

```json
{
  "id": "EXP-1",
  "purpose": "verify the calorimetry relationship",
  "mode": "official-video-data",
  "safety_class": "prohibited-residential",
  "setting": "video-or-data",
  "student_operation": false,
  "hazards": ["corrosive reagent in the original procedure"],
  "ppe": [],
  "waste_plan": "no on-site waste; formal laboratory waste remains segregated",
  "replacement_evidence": "video supplies the temperature trend but not hands-on technique",
  "source_ids": ["SRC-TEXTBOOK-1"]
}
```

Modes are `student-micro`, `teacher-demonstration`, `official-video-data`, and `formal-lab-only`. Safety classes are `low`, `controlled`, `formal-lab-only`, and `prohibited-residential`. See `subject-rules.md` for mandatory combinations.

## Generic scored item

Every diagnostic, practice, model problem, comprehensive problem, exit item, and homework item must contain:

```json
{
  "id": "M-P1",
  "short": "向量相等辨析",
  "type": "practice",
  "difficulty": 2,
  "tier": "A",
  "knowledge_point_ids": ["K1"],
  "source_type": "original",
  "source_id": "SRC-1",
  "stem_tex": "...",
  "answer_tex": "...",
  "solution_tex": "...",
  "verification": "independent recalculation and endpoint check",
  "common_errors": ["只比较模"],
  "answer_space": "reason",
  "show_solution_in_student": false,
  "student_visible": true,
  "teacher_visible": true,
  "scoring_tex": "...",
  "intervention_tex": "..."
}
```

Allowed `type` values are `diagnostic`, `example`, `practice`, `model`, `comprehensive`, `exit`, and `homework`.

Allowed `source_type` values are `textbook-model-adapted`, `official-exam`, `official-curriculum`, `original`, and `typical-model-adapted`.

Allowed answer-space classes are:

- `short`: 12 mm.
- `reason`: 24 mm.
- `routine`: 42 mm.
- `multi`: 62 mm.
- `proof`: 82 mm.

Only `example` items may set `show_solution_in_student` to `true`. All other scored student items must set it to `false`.

Every scored item must set both visibility flags to true. The renderer prints the homework tier from `tier`; do not put `\\tierA`, `\\tierB`, or `\\tierC` inside `stem_tex`. The teacher version repeats the exact stem and covers examples as well as independent items.

## Module record

Require two to four modules:

```json
{
  "id": "K1",
  "title": "空间向量的概念",
  "short": "空间向量概念",
  "textbook_anchor_tex": "1.1.1 开头",
  "source_ids": ["SRC-1"],
  "core_understanding_tex": "...",
  "knowledge_box_tex": "...",
  "example": {},
  "practice": {},
  "model_problem": {},
  "summary_tex": "...",
  "importance_tex": "...",
  "teacher_note_tex": "..."
}
```

Each module must have exactly one worked example, one independent practice, and one model problem. The example solution appears in both versions. Practice and model solutions appear only in the teacher version.

All three module questions must include the module's own ID in `knowledge_point_ids`. Every module must also appear in integration or homework and in at least one exit-check item. The union of exit-check knowledge IDs must cover every module before the lesson can use an exit-based advancement rule.

## Common-error record

```json
{
  "category": "符号错误",
  "symptom": "放热反应写成正焓变",
  "action": "固定写生成物减反应物"
}
```

## Timeline record

```json
{
  "minutes": "0--10",
  "stage": "微诊断",
  "teacher_action": "记录独立启动能力",
  "evidence": "3题中至少2题独立正确"
}
```

## Output tree

Use this minimum required structure. Compilation logs, auxiliary files, and extracted-text audit files may also appear in the lesson directory:

```text
dist/<lesson-slug>/
├── lesson.manifest.json
├── evidence.json
├── student.tex
├── student.pdf
├── teacher.tex
├── teacher.pdf
├── stemhandout.sty
├── toolchain-lock.json
├── qa-report.json
├── checksums.json
└── render/
    ├── student/
    ├── teacher/
    └── contact-sheets/
```

Only status `PASSED` in `qa-report.json` authorizes “可直接打印”.

`evidence.json` contains the textbook source map, knowledge-point source map, experiment source map, local-source hash verification, and `question_id -> source_id/source_type/adapted` map. `checksums.json` contains the renderer/template/style contract, question order, and normalized stem hashes in addition to artifact hashes.
