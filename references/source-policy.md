# Source and Evidence Policy

## Source priority

Use sources in this order:

1. User-provided textbook pages, cover, contents, school handouts, or official assignments.
2. National textbook platforms and the publisher's official textbook or teaching resources.
3. Current national curriculum standards and education-authority documents.
4. Official examination papers and official reference answers.
5. Official school or teaching-research materials that clearly identify the textbook version.
6. High-quality secondary materials only for cross-checking, never as the sole basis for a textbook claim.

Prefer primary sources. Search only when information is missing or temporally unstable.

## Evidence workflow

For every lesson:

1. Verify publisher, edition, volume, chapter, and section.
2. Record the exact source URL or local file and access date.
3. Record printed page and PDF page separately when known.
4. Use OCR only for locating content; inspect the original page for formulas, subscripts, diagrams, and chemical symbols.
5. Summarize the supported claim in original wording. Do not paste large textbook passages.
6. Map every knowledge point to one or more `source_id` values.
7. Map every exact exam question to an official source and answer.

The item label must agree with the evidence type: `official-exam` resolves to official-exam evidence, `official-curriculum` to an official curriculum source, and `textbook-model-adapted` to user-provided or official textbook/publisher evidence. Every module needs at least one source that is not merely `secondary-cross-check`.

For `internal.content_status = verified`, at least one anchor source must be `user-provided-textbook`, `official-textbook`, or `official-publisher-resource`, and its publisher, edition, volume, chapter, and section must match the `textbook` record. `secondary-cross-check` may confirm a claim but can never be the only anchor.

## Evidence record

```json
{
  "source_id": "SRC-TEXTBOOK-1",
  "source_type": "official-textbook",
  "title": "普通高中教科书 数学 选择性必修 第一册",
  "publisher_or_authority": "人民教育出版社",
  "edition_or_year": "2019",
  "volume": "选择性必修 第一册",
  "chapter": "第一章",
  "section": "1.1.1",
  "printed_page": null,
  "pdf_page": null,
  "url": "https://...",
  "local_file": null,
  "access_date": "2026-07-17",
  "sha256": null,
  "evidence_summary": "Confirms the section title and order."
}
```

Use `null`, not a guess, for unknown fields.

When `local_file` is used, provide a path relative to and contained within the manifest directory tree plus a 64-character SHA-256 digest. Absolute paths, `..` traversal, and symlinks that resolve outside that tree fail validation. The validator requires the file to exist, recomputes the digest before rendering, and records the successful check in `evidence.json`; machine-specific absolute paths never enter the portable artifact.

## Textbook alignment gate

Set `internal.content_status` to `verified` only when:

- the version is confirmed;
- the chapter and section are confirmed;
- the lesson scope is supported by the textbook or curriculum;
- formulas and definitions have been checked against an original page or authoritative explanation.

Otherwise set `draft-needs-source` and final state `BLOCKED_SOURCE`.

## Exam provenance

Call a question `高考真题` only after verifying:

- year;
- region or national paper;
- subject;
- complete wording;
- answer or scoring reference.

If any element is missing, remove year and paper labels. Use `高考典型模型改编`, `课本模型改编`, or `原创`.

Store verified exam identity in the source `exam_meta` object: `year`, `region_or_paper`, `subject`, `wording_verified: true`, and `answer_source`. An item with `source_type: official-exam` must point to a source whose evidence type is also `official-exam`.

The normalized `exam_meta.subject` must equal the manifest subject (`math`/数学, `physics`/物理, or `chemistry`/化学). A nonempty but mismatched subject is a validation error.

Do not modify a real question and still label it verbatim. If context, values, or options change, label it adapted.

## Copyright discipline

- Use textbook anchors and concise definitions, not scanned-page reproduction.
- Paraphrase explanatory prose.
- Create original examples and exercises that test the same concept.
- Quote only the minimum wording required for accuracy.
- Preserve source notes in `evidence.json`; keep the student PDF visually clean.

## Conflict resolution

When sources conflict:

1. Prefer the edition actually used by the student.
2. Prefer the newer official source when the edition matches.
3. Compare formulas and definitions at the original page level.
4. Record the conflict and the selected interpretation in `internal.assumptions`.
5. Do not average incompatible textbook sequences.
