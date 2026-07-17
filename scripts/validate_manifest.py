#!/usr/bin/env python3
"""Validate a guided-handout manifest without third-party dependencies."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any


SUBJECTS = {"math", "physics", "chemistry"}
SUBJECT_ALIASES = {
    "math": {"math", "mathematics", "数学", "高中数学", "普通高中数学"},
    "physics": {"physics", "物理", "高中物理", "普通高中物理"},
    "chemistry": {"chemistry", "化学", "高中化学", "普通高中化学"},
}
ANSWER_SPACES = {"short", "reason", "routine", "multi", "proof"}
QUESTION_TYPES = {"diagnostic", "example", "practice", "model", "comprehensive", "exit", "homework"}
SOURCE_TYPES = {"textbook-model-adapted", "official-exam", "official-curriculum", "original", "typical-model-adapted"}
EVIDENCE_SOURCE_TYPES = {
    "user-provided-textbook", "user-provided-school-material", "official-textbook",
    "official-curriculum", "official-exam", "official-publisher-resource",
    "official-education-authority", "verified-school-material", "secondary-cross-check",
}
CONTENT_STATUS = {"verified", "draft-needs-source"}
ID_PATTERN = re.compile(r"[A-Za-z0-9-]+")
FORBIDDEN_VISIBLE = ("适用对象", "本课暂缓", "课堂规则")
LEAK_PATTERNS = ("参考答案", "【答案】", "评分点", "错因与干预", "提示：", "【提示】")
FORBIDDEN_LAYOUT_COMMAND = re.compile(
    r"\\(?:documentclass|usepackage|geometry|newgeometry|restoregeometry|"
    r"setmainfont|setCJKmainfont|setCJKsansfont|setCJKmonofont|pagestyle|fancyhf|"
    r"newcommand|renewcommand|providecommand|def|input|include|write18|openout|special|"
    r"openin|closein|newread|read|ifeof|newwrite|write|closeout|immediate|"
    r"csname|endcsname|catcode|expandafter|futurelet|afterassignment|aftergroup|scantokens|everyeof|"
    r"includegraphics|pgfimage|verbatiminput|lstinputlisting|XeTeXpdffile|XeTeXpicfile|"
    r"pdfextension|pdffiledump|pdfmdfivesum|pdfobj|pdfximage|"
    r"pdfpagewidth|pdfpageheight|paperwidth|paperheight|textwidth|textheight|hoffset|voffset|"
    r"setlength|addtolength|settowidth|settoheight|settodepth|linespread|setstretch|"
    r"enlargethispage|newpage|clearpage|pagebreak|vspace|hspace|vskip|hskip|kern|mkern|"
    r"smallskip|medskip|bigskip|addvspace|"
    r"vfill|hfill|vadjust|penalty|parshape|everypar|baselineskip|parskip|topskip|"
    r"abovedisplayskip|belowdisplayskip|leftskip|rightskip|hangindent|fontsize|tiny|scriptsize|"
    r"footnotesize|small|large|Large|LARGE|huge|Huge|color|textcolor|scalebox|resizebox|"
    r"rotatebox|raisebox|rule|makebox|framebox|parbox|vbox|hbox|noindent|newline|linebreak|"
    r"displaybreak|allowdisplaybreaks|raggedbottom|flushbottom|Needspace|NeedSection|NeedModule|NeedExample|NeedQuestion|"
    r"NewMajorSection|StartModule|answerbox|AnswerShort|AnswerReason|AnswerRoutine|"
    r"AnswerMulti|AnswerProof|tierA|tierB|tierC|section|subsection|subsubsection)(?![A-Za-z@])"
)
FORBIDDEN_LAYOUT_ENVIRONMENT = re.compile(
    r"\\(?:begin|end)\s*\{\s*(?:document|minipage|table|figure|longtable|tcolorbox|"
    r"questionblock|teacherbox|knowledgebox|summarybox|spacing|center|flushleft|flushright)\s*\}"
)
FORBIDDEN_SPACED_LINEBREAK = re.compile(r"\\\\\s*\[[^\]]+\]")
EXPERIMENT_TRIGGER = re.compile(
    r"实验|试管|药品|观察(?:现象|颜色变化)|"
    r"量热(?:实验|测定|装置|操作)|滴定(?:实验|操作|步骤|装置|读数|润洗)|"
    r"电解(?:实验|装置|操作)|电镀(?:实验|装置|操作)|加热(?:实验|装置|操作)|"
    r"燃烧(?:实验|测定|装置)|腐蚀(?:实验|装置)|测定(?:反应热|pH|浓度)|配制(?:溶液|试剂)"
)
HIGH_RISK_EXPERIMENT = re.compile(
    r"Cr\s*\(?VI\)?|六价铬|NO_?2|N_?2O_?4|Cl_?2|氯气|浓盐酸|浓硫酸|浓硝酸|"
    r"浓碱|浓氢氧化钠|浓NaOH|浓KOH|高压|明火|"
    r"重金属|铅盐|银盐|汞盐|25\s*%\s*(?:CuCl_?2|氯化铜)|6\s*mol\s*/\s*L"
)


def load_json(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Manifest is not valid UTF-8: {exc}") from exc
    if "\ufffd" in text:
        raise ValueError("Manifest contains Unicode replacement characters")
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("Manifest root must be an object")
    return value


def file_sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_local_source_files(
    manifest: dict[str, Any], base_dir: Path
) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """Verify local evidence while keeping reports free of machine-specific absolute paths."""
    errors: list[str] = []
    verified: dict[str, dict[str, Any]] = {}
    sources = manifest.get("sources", [])
    if not isinstance(sources, list):
        return errors, verified
    for index, source in enumerate(sources, 1):
        if not isinstance(source, dict) or not source.get("local_file"):
            continue
        declared = source["local_file"]
        if not isinstance(declared, str) or not declared.strip():
            continue
        windows_path = PureWindowsPath(declared)
        posix_path = PurePosixPath(declared)
        if windows_path.drive or windows_path.is_absolute() or posix_path.is_absolute() or "~" in {
            windows_path.parts[0] if windows_path.parts else "",
            posix_path.parts[0] if posix_path.parts else "",
        }:
            errors.append(f"source[{index}].local_file must be relative to the manifest directory")
            continue
        if ".." in windows_path.parts or ".." in posix_path.parts:
            errors.append(f"source[{index}].local_file must not escape the manifest directory")
            continue
        root = base_dir.resolve()
        candidate = root / Path(declared)
        try:
            resolved = candidate.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            errors.append(f"source[{index}].local_file cannot be resolved: {declared!r} ({exc})")
            continue
        try:
            resolved.relative_to(root)
        except ValueError:
            errors.append(f"source[{index}].local_file resolves outside the manifest directory")
            continue
        if not resolved.is_file():
            errors.append(f"source[{index}].local_file is not a file: {declared!r}")
            continue
        expected = source.get("sha256")
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
            errors.append(f"source[{index}] with local_file requires a 64-character sha256")
            continue
        actual = file_sha256(resolved)
        if actual.lower() != expected.lower():
            errors.append(f"source[{index}].local_file sha256 mismatch: {declared!r}")
            continue
        sid = source.get("source_id")
        if isinstance(sid, str):
            verified[sid] = {
                "declared_path": declared,
                "sha256": actual,
                "verified": True,
            }
    return errors, verified


def require_keys(obj: dict[str, Any], keys: list[str], label: str, errors: list[str]) -> None:
    for key in keys:
        if key not in obj:
            errors.append(f"{label}: missing required field '{key}'")


def reject_unknown_keys(obj: dict[str, Any], allowed: set[str], label: str, errors: list[str]) -> None:
    unknown = sorted(set(obj) - allowed)
    if unknown:
        errors.append(f"{label}: unknown fields {unknown}")


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def valid_id(value: Any) -> bool:
    return nonempty(value) and bool(ID_PATTERN.fullmatch(value))


def contains_duplicates(values: list[Any]) -> bool:
    return any(value in values[:index] for index, value in enumerate(values))


def normalized_subject(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = re.sub(r"[\s_-]+", "", value).lower()
    for subject, aliases in SUBJECT_ALIASES.items():
        if cleaned in {re.sub(r"[\s_-]+", "", alias).lower() for alias in aliases}:
            return subject
    return None


def loosely_matches(left: Any, right: Any) -> bool:
    if not nonempty(left) or not nonempty(right):
        return False
    normalize = lambda value: re.sub(r"[\s《》〈〉“”‘’'\"·:：,，。()（）-]", "", value).lower()
    a, b = normalize(left), normalize(right)
    return bool(a and b and (a in b or b in a))


def visible_strings(manifest: dict[str, Any]) -> list[str]:
    visible_keys = [
        "lesson", "textbook", "goals", "knowledge_map_tex", "diagnostics", "modules",
        "comprehensive", "exit_check", "homework", "common_errors", "timeline",
        "mindmap_tex", "diagnostic_rule_tex", "next_rule_tex",
    ]
    results: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            results.append(value)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for key, item in value.items():
                if key not in {"answer_tex", "solution_tex", "verification", "scoring_tex", "intervention_tex", "teacher_note_tex"}:
                    walk(item)

    for key in visible_keys:
        if key in manifest:
            walk(manifest[key])
    return results


def authored_content_strings(manifest: dict[str, Any]) -> list[str]:
    """Return model-authored render content, excluding evidence and internal metadata."""
    results: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            results.append(value)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    for key, value in manifest.items():
        if key not in {"schema_version", "template_version", "subject", "internal", "sources"}:
            walk(value)
    return results


def iter_questions(manifest: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    questions: list[tuple[str, dict[str, Any]]] = []
    for field in ("diagnostics", "comprehensive", "exit_check", "homework"):
        values = manifest.get(field, [])
        if not isinstance(values, list):
            continue
        for item in values:
            if isinstance(item, dict):
                questions.append((field, item))
    modules = manifest.get("modules", [])
    if not isinstance(modules, list):
        return questions
    for index, module in enumerate(modules, 1):
        if isinstance(module, dict):
            for field in ("example", "practice", "model_problem"):
                item = module.get(field)
                if isinstance(item, dict):
                    questions.append((f"module[{index}].{field}", item))
    return questions


def question_kp_refs(item: dict[str, Any]) -> list[Any]:
    refs = item.get("knowledge_point_ids", [])
    return refs if isinstance(refs, list) else []


def validate_question(
    label: str,
    item: dict[str, Any],
    source_records: dict[str, dict[str, Any]],
    kp_ids: set[str],
    errors: list[str],
    warnings: list[str],
    expected_type: str,
) -> None:
    required = [
        "id", "short", "type", "difficulty", "tier", "knowledge_point_ids",
        "source_type", "source_id", "stem_tex", "answer_tex", "solution_tex",
        "verification", "common_errors", "answer_space", "show_solution_in_student",
        "student_visible", "teacher_visible", "scoring_tex", "intervention_tex",
    ]
    reject_unknown_keys(item, set(required), label, errors)
    require_keys(item, required, label, errors)
    if any(key not in item for key in required):
        return
    qid = item["id"]
    qlabel = qid if isinstance(qid, str) else repr(qid)
    if not valid_id(qid):
        errors.append(f"{label}: id must match [A-Za-z0-9-]+")
    if not nonempty(item["short"]):
        errors.append(f"{label}/{qlabel}: short must be nonempty")
    if not isinstance(item["type"], str) or item["type"] not in QUESTION_TYPES:
        errors.append(f"{label}/{qlabel}: invalid type {item['type']!r}")
    elif item["type"] != expected_type:
        errors.append(f"{label}/{qlabel}: type must be {expected_type!r} at this manifest location")
    if not isinstance(item["difficulty"], int) or isinstance(item["difficulty"], bool) or not 0 <= item["difficulty"] <= 5:
        errors.append(f"{label}/{qlabel}: difficulty must be an integer from 0 to 5")
    if not isinstance(item["answer_space"], str) or item["answer_space"] not in ANSWER_SPACES:
        errors.append(f"{label}/{qlabel}: invalid answer_space")
    if not isinstance(item["source_type"], str) or item["source_type"] not in SOURCE_TYPES:
        errors.append(f"{label}/{qlabel}: invalid source_type")
    source_id = item["source_id"]
    if not valid_id(source_id):
        errors.append(f"{label}/{qlabel}: source_id must match [A-Za-z0-9-]+")
    elif source_id not in source_records:
        errors.append(f"{label}/{qlabel}: unresolved source_id {source_id!r}")
    else:
        evidence_type = source_records[source_id].get("source_type")
        if item["source_type"] == "official-exam" and evidence_type != "official-exam":
            errors.append(f"{label}/{qlabel}: official-exam item must resolve to official-exam evidence")
        if item["source_type"] == "official-curriculum" and evidence_type != "official-curriculum":
            errors.append(f"{label}/{qlabel}: official-curriculum item must resolve to official-curriculum evidence")
        if item["source_type"] == "textbook-model-adapted" and evidence_type not in (
            "user-provided-textbook", "official-textbook", "official-publisher-resource",
        ):
            errors.append(f"{label}/{qlabel}: textbook-model-adapted item must resolve to textbook evidence")
    if not isinstance(item["tier"], str) or item["tier"] not in {"A", "B", "C"}:
        errors.append(f"{label}/{qlabel}: tier must be A, B, or C")
    if not isinstance(item["knowledge_point_ids"], list) or not item["knowledge_point_ids"]:
        errors.append(f"{label}/{qlabel}: knowledge_point_ids must be a nonempty list")
    else:
        invalid_kp = [value for value in item["knowledge_point_ids"] if not valid_id(value)]
        if invalid_kp:
            errors.append(f"{label}/{qlabel}: invalid knowledge point IDs {invalid_kp!r}")
        unknown = {value for value in item["knowledge_point_ids"] if valid_id(value)} - kp_ids
        if unknown:
            errors.append(f"{label}/{qlabel}: unknown knowledge point IDs {sorted(unknown)}")
        if contains_duplicates(item["knowledge_point_ids"]):
            errors.append(f"{label}/{qlabel}: knowledge_point_ids must not contain duplicates")
    for field in ("stem_tex", "answer_tex", "solution_tex", "verification", "scoring_tex", "intervention_tex"):
        if not nonempty(item[field]):
            errors.append(f"{label}/{qlabel}: {field} must be nonempty")
    if not isinstance(item["common_errors"], list) or not item["common_errors"] or not all(nonempty(value) for value in item["common_errors"]):
        errors.append(f"{label}/{qlabel}: common_errors must be a nonempty list of strings")
    for field in ("show_solution_in_student", "student_visible", "teacher_visible"):
        if not isinstance(item[field], bool):
            errors.append(f"{label}/{qlabel}: {field} must be boolean")
    if item["student_visible"] is not True or item["teacher_visible"] is not True:
        errors.append(f"{label}/{qlabel}: every scored item must be visible in both outputs")
    expected_solution_visibility = item["type"] == "example"
    if item["show_solution_in_student"] is not expected_solution_visibility:
        errors.append(
            f"{label}/{qlabel}: show_solution_in_student must be "
            f"{expected_solution_visibility} for type {item['type']!r}"
        )
    if item["student_visible"] and not item["show_solution_in_student"]:
        stem = item.get("stem_tex", "")
        if not isinstance(stem, str):
            stem = ""
        for pattern in LEAK_PATTERNS:
            if pattern in stem:
                errors.append(f"{label}/{qlabel}: possible student answer leakage pattern {pattern!r}")
    if item["difficulty"] == 0 and isinstance(item.get("common_errors"), list) and len(item["common_errors"]) >= 4:
        warnings.append(f"{label}/{qlabel}: difficulty 0 may be too low for a multi-assertion item")


def validate_manifest(manifest: dict[str, Any]) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    top_required = [
        "schema_version", "template_version", "subject", "lesson", "textbook", "internal",
        "experiments", "sources", "goals", "knowledge_map_tex", "diagnostics", "modules", "comprehensive",
        "exit_check", "homework", "common_errors", "timeline", "mindmap_tex",
    ]
    reject_unknown_keys(
        manifest,
        set(top_required) | {"diagnostic_rule_tex", "next_rule_tex"},
        "manifest",
        errors,
    )
    require_keys(manifest, top_required, "manifest", errors)
    if errors:
        return errors, warnings, {}
    if manifest["schema_version"] != "1.0":
        errors.append("schema_version must be '1.0'")
    if manifest["template_version"] != "stemhandout-v1.0":
        errors.append("template_version must be 'stemhandout-v1.0'")
    if not isinstance(manifest["subject"], str) or manifest["subject"] not in SUBJECTS:
        errors.append(f"subject must be one of {sorted(SUBJECTS)}")
    for field in ("diagnostic_rule_tex", "next_rule_tex"):
        if field in manifest and not nonempty(manifest[field]):
            errors.append(f"{field} must be nonempty when present")

    lesson = manifest["lesson"]
    textbook = manifest["textbook"]
    internal = manifest["internal"]
    if not isinstance(lesson, dict):
        errors.append("lesson must be an object")
    else:
        lesson_fields = ["number", "title", "short_title", "duration_minutes", "prerequisites_tex", "coverage_tex", "homework_minutes"]
        reject_unknown_keys(lesson, set(lesson_fields), "lesson", errors)
        require_keys(lesson, lesson_fields, "lesson", errors)
        for field in ("title", "short_title", "prerequisites_tex", "coverage_tex", "homework_minutes"):
            if field in lesson and not nonempty(lesson[field]):
                errors.append(f"lesson.{field} must be nonempty")
        if not isinstance(lesson.get("number"), (int, str)) or isinstance(lesson.get("number"), bool) or not str(lesson.get("number", "")).strip():
            errors.append("lesson.number must be a positive integer or nonempty label")
        if isinstance(lesson.get("number"), int) and lesson["number"] < 1:
            errors.append("lesson.number must be positive")
        duration = lesson.get("duration_minutes")
        if not isinstance(duration, int) or isinstance(duration, bool) or not 45 <= duration <= 240:
            errors.append("lesson.duration_minutes must be an integer from 45 to 240")
        elif duration != 120:
            warnings.append("lesson.duration_minutes differs from the 120-minute default")
    if not isinstance(textbook, dict):
        errors.append("textbook must be an object")
    else:
        textbook_fields = ["publisher", "edition", "volume", "chapter", "section", "anchor_tex"]
        reject_unknown_keys(textbook, set(textbook_fields), "textbook", errors)
        require_keys(textbook, textbook_fields, "textbook", errors)
        for field in textbook_fields:
            if field in textbook and not nonempty(textbook[field]):
                errors.append(f"textbook.{field} must be nonempty")
    if not isinstance(internal, dict):
        errors.append("internal must be an object")
    else:
        internal_fields = [
            "learner_baseline", "scope_boundary", "diagnostic_evidence", "assumptions",
            "experimental_content", "content_status",
        ]
        reject_unknown_keys(internal, set(internal_fields), "internal", errors)
        require_keys(internal, internal_fields, "internal", errors)
        if "learner_baseline" in internal and not nonempty(internal["learner_baseline"]):
            errors.append("internal.learner_baseline must be nonempty")
        for field in ("scope_boundary", "diagnostic_evidence", "assumptions"):
            if field in internal:
                if not isinstance(internal[field], list):
                    errors.append(f"internal.{field} must be a list")
                elif not all(isinstance(value, str) and value.strip() for value in internal[field]):
                    errors.append(f"internal.{field} entries must be nonempty strings")
        if "experimental_content" in internal and not isinstance(internal["experimental_content"], bool):
            errors.append("internal.experimental_content must be boolean")
        if not isinstance(internal.get("content_status"), str) or internal.get("content_status") not in CONTENT_STATUS:
            errors.append(f"internal.content_status must be one of {sorted(CONTENT_STATUS)}")
        elif internal["content_status"] == "draft-needs-source":
            warnings.append("source evidence is incomplete; final status must remain BLOCKED_SOURCE")

    cardinality = {
        "goals": (3, 5), "diagnostics": (2, 5), "modules": (2, 4),
        "comprehensive": (2, 3), "exit_check": (2, 4), "homework": (5, 8),
    }
    for field, (minimum, maximum) in cardinality.items():
        value = manifest[field]
        if not isinstance(value, list) or not minimum <= len(value) <= maximum:
            errors.append(f"{field} must contain {minimum}--{maximum} items")
    for field in ("diagnostics", "comprehensive", "exit_check", "homework"):
        value = manifest.get(field)
        if isinstance(value, list):
            for index, item in enumerate(value, 1):
                if not isinstance(item, dict):
                    errors.append(f"{field}[{index}] must be an object")
    if isinstance(manifest.get("goals"), list):
        for index, goal in enumerate(manifest["goals"], 1):
            if not nonempty(goal):
                errors.append(f"goal[{index}] must be nonempty")
    for field in ("knowledge_map_tex", "mindmap_tex"):
        if not nonempty(manifest.get(field)):
            errors.append(f"{field} must be nonempty")
    if not isinstance(manifest["common_errors"], list) or len(manifest["common_errors"]) < 3:
        errors.append("common_errors must contain at least 3 records")
    elif isinstance(manifest["common_errors"], list):
        for index, record in enumerate(manifest["common_errors"], 1):
            if not isinstance(record, dict):
                errors.append(f"common_errors[{index}] must be an object")
                continue
            require_keys(record, ["category", "symptom", "action"], f"common_errors[{index}]", errors)
            reject_unknown_keys(record, {"category", "symptom", "action"}, f"common_errors[{index}]", errors)
            for field in ("category", "symptom", "action"):
                if field in record and not nonempty(record[field]):
                    errors.append(f"common_errors[{index}].{field} must be nonempty")
    if not isinstance(manifest["timeline"], list) or len(manifest["timeline"]) < 5:
        errors.append("timeline must contain at least 5 stages")
    elif isinstance(manifest["timeline"], list) and isinstance(lesson, dict) and isinstance(lesson.get("duration_minutes"), int):
        expected_start = 0
        for index, record in enumerate(manifest["timeline"], 1):
            if not isinstance(record, dict):
                errors.append(f"timeline[{index}] must be an object")
                continue
            require_keys(record, ["minutes", "stage", "teacher_action", "evidence"], f"timeline[{index}]", errors)
            reject_unknown_keys(record, {"minutes", "stage", "teacher_action", "evidence"}, f"timeline[{index}]", errors)
            for field in ("stage", "teacher_action", "evidence"):
                if field in record and not nonempty(record[field]):
                    errors.append(f"timeline[{index}].{field} must be nonempty")
            match = re.fullmatch(r"\s*(\d+)\s*--\s*(\d+)\s*", str(record.get("minutes", "")))
            if not match:
                errors.append(f"timeline[{index}].minutes must use start--end integer syntax")
                continue
            start, end = map(int, match.groups())
            if start != expected_start:
                errors.append(f"timeline[{index}] must start at {expected_start}, not {start}")
            if end <= start:
                errors.append(f"timeline[{index}] end must be greater than start")
            expected_start = end
        if expected_start != lesson["duration_minutes"]:
            errors.append(
                f"timeline must end at lesson.duration_minutes={lesson['duration_minutes']}, "
                f"not {expected_start}"
            )

    if not isinstance(manifest["sources"], list) or not manifest["sources"]:
        errors.append("sources must be a nonempty list")
    sources = manifest["sources"] if isinstance(manifest["sources"], list) else []
    source_ids: set[str] = set()
    source_records: dict[str, dict[str, Any]] = {}
    for index, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            errors.append(f"source[{index}] must be an object")
            continue
        source_fields = [
            "source_id", "source_type", "title", "publisher_or_authority", "edition_or_year",
            "volume", "chapter", "section", "printed_page", "pdf_page", "url", "local_file",
            "access_date", "sha256", "evidence_summary",
        ]
        reject_unknown_keys(source, set(source_fields) | {"exam_meta"}, f"source[{index}]", errors)
        require_keys(source, source_fields, f"source[{index}]", errors)
        sid = source.get("source_id")
        if valid_id(sid) and sid in source_ids:
            errors.append(f"duplicate source_id {sid!r}")
        if sid is not None and not valid_id(sid):
            errors.append(f"source[{index}].source_id must match [A-Za-z0-9-]+")
        if valid_id(sid):
            source_ids.add(sid)
            source_records[sid] = source
        if not isinstance(source.get("source_type"), str) or source.get("source_type") not in EVIDENCE_SOURCE_TYPES:
            errors.append(f"source[{index}] has invalid source_type {source.get('source_type')!r}")
        for field in ("title", "publisher_or_authority", "evidence_summary"):
            if field in source and not nonempty(source[field]):
                errors.append(f"source[{index}].{field} must be nonempty")
        for field in ("edition_or_year", "volume", "chapter", "section", "url", "local_file"):
            value = source.get(field)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                errors.append(f"source[{index}].{field} must be null or a nonempty string")
        for field in ("printed_page", "pdf_page"):
            value = source.get(field)
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (str, int))
                or (isinstance(value, str) and not value.strip())
            ):
                errors.append(f"source[{index}].{field} must be null, an integer, or a nonempty string")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(source.get("access_date", ""))):
            errors.append(f"source[{index}].access_date must use YYYY-MM-DD")
        if source.get("sha256") is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", str(source["sha256"])):
            errors.append(f"source[{index}].sha256 must be null or a 64-character hexadecimal digest")
        if not source.get("url") and not source.get("local_file"):
            errors.append(f"source[{index}] must include url or local_file")
        if source.get("source_type") != "official-exam" and "exam_meta" in source:
            errors.append(f"source[{index}].exam_meta is allowed only for official-exam evidence")
        if source.get("source_type") == "official-exam":
            exam_meta = source.get("exam_meta")
            if not isinstance(exam_meta, dict):
                errors.append(f"source[{index}] official-exam evidence requires exam_meta")
            else:
                require_keys(
                    exam_meta,
                    ["year", "region_or_paper", "subject", "wording_verified", "answer_source"],
                    f"source[{index}].exam_meta",
                    errors,
                )
                reject_unknown_keys(
                    exam_meta,
                    {"year", "region_or_paper", "subject", "wording_verified", "answer_source"},
                    f"source[{index}].exam_meta",
                    errors,
                )
                if not isinstance(exam_meta.get("year"), int) or not 1977 <= exam_meta["year"] <= 2100:
                    errors.append(f"source[{index}].exam_meta.year is invalid")
                for field in ("region_or_paper", "subject", "answer_source"):
                    if not nonempty(exam_meta.get(field)):
                        errors.append(f"source[{index}].exam_meta.{field} must be nonempty")
                exam_subject = normalized_subject(exam_meta.get("subject"))
                if exam_subject is None:
                    errors.append(
                        f"source[{index}].exam_meta.subject must identify math, physics, or chemistry"
                    )
                elif exam_subject != manifest["subject"]:
                    errors.append(
                        f"source[{index}].exam_meta.subject {exam_meta.get('subject')!r} "
                        f"does not match manifest.subject {manifest['subject']!r}"
                    )
                if exam_meta.get("wording_verified") is not True:
                    errors.append(f"source[{index}].exam_meta.wording_verified must be true")

    if isinstance(internal, dict) and internal.get("content_status") == "verified":
        anchor_types = {"user-provided-textbook", "official-textbook", "official-publisher-resource"}
        anchor_sources = [
            source for source in source_records.values()
            if isinstance(source.get("source_type"), str)
            and source.get("source_type") in anchor_types
            and loosely_matches(source.get("publisher_or_authority"), textbook.get("publisher"))
            and loosely_matches(source.get("edition_or_year"), textbook.get("edition"))
            and loosely_matches(source.get("volume"), textbook.get("volume"))
            and loosely_matches(source.get("chapter"), textbook.get("chapter"))
            and loosely_matches(source.get("section"), textbook.get("section"))
        ] if isinstance(textbook, dict) else []
        if not anchor_sources:
            errors.append(
                "verified content requires at least one user-provided or official textbook source "
                "whose publisher, edition, volume, chapter, and section match the textbook record"
            )

    experiments = manifest["experiments"] if isinstance(manifest.get("experiments"), list) else []
    if not isinstance(manifest.get("experiments"), list):
        errors.append("experiments must be a list")
    experiment_ids: set[str] = set()
    experiment_fields = [
        "id", "purpose", "mode", "safety_class", "setting", "student_operation",
        "hazards", "ppe", "waste_plan", "replacement_evidence", "source_ids",
    ]
    for index, experiment in enumerate(experiments, 1):
        if not isinstance(experiment, dict):
            errors.append(f"experiment[{index}] must be an object")
            continue
        require_keys(experiment, experiment_fields, f"experiment[{index}]", errors)
        reject_unknown_keys(experiment, set(experiment_fields), f"experiment[{index}]", errors)
        eid = experiment.get("id")
        if not valid_id(eid):
            errors.append(f"experiment[{index}].id must match [A-Za-z0-9-]+")
        elif eid in experiment_ids:
            errors.append(f"duplicate experiment id {eid!r}")
        else:
            experiment_ids.add(eid)
        for field in ("purpose", "waste_plan", "replacement_evidence"):
            if field in experiment and not nonempty(experiment[field]):
                errors.append(f"experiment[{index}].{field} must be nonempty")
        if not isinstance(experiment.get("mode"), str) or experiment.get("mode") not in ("student-micro", "teacher-demonstration", "official-video-data", "formal-lab-only"):
            errors.append(f"experiment[{index}].mode is invalid")
        if not isinstance(experiment.get("safety_class"), str) or experiment.get("safety_class") not in ("low", "controlled", "formal-lab-only", "prohibited-residential"):
            errors.append(f"experiment[{index}].safety_class is invalid")
        if not isinstance(experiment.get("setting"), str) or experiment.get("setting") not in ("residential-tutoring", "school-laboratory", "formal-laboratory", "video-or-data"):
            errors.append(f"experiment[{index}].setting is invalid")
        if not isinstance(experiment.get("student_operation"), bool):
            errors.append(f"experiment[{index}].student_operation must be boolean")
        for field in ("hazards", "ppe", "source_ids"):
            if field in experiment and not isinstance(experiment[field], list):
                errors.append(f"experiment[{index}].{field} must be a list")
        hazards = experiment.get("hazards") if isinstance(experiment.get("hazards"), list) else []
        if not hazards or not all(nonempty(value) for value in hazards):
            errors.append(f"experiment[{index}].hazards must be a nonempty list")
        ppe = experiment.get("ppe") if isinstance(experiment.get("ppe"), list) else []
        if not all(isinstance(value, str) and value.strip() for value in ppe):
            errors.append(f"experiment[{index}].ppe entries must be nonempty strings")
        experiment_source_ids = experiment.get("source_ids") if isinstance(experiment.get("source_ids"), list) else []
        if contains_duplicates(experiment_source_ids):
            errors.append(f"experiment[{index}].source_ids must not contain duplicates")
        for sid in experiment_source_ids:
            if not valid_id(sid):
                errors.append(f"experiment[{index}] has invalid source_id {sid!r}")
                continue
            if sid not in source_ids:
                errors.append(f"experiment[{index}] has unresolved source_id {sid!r}")
        if not experiment_source_ids:
            errors.append(f"experiment[{index}].source_ids must be nonempty")
        if experiment.get("student_operation") is True:
            if experiment.get("mode") != "student-micro":
                errors.append(f"experiment[{index}]: student_operation requires mode student-micro")
            if experiment.get("safety_class") not in ("low", "controlled"):
                errors.append(f"experiment[{index}]: high-risk experiment cannot be student-operated")
            if not experiment.get("ppe"):
                errors.append(f"experiment[{index}]: student operation requires PPE")
        if experiment.get("setting") == "residential-tutoring" and experiment.get("safety_class") != "low":
            errors.append(f"experiment[{index}]: residential tutoring permits only low safety class")
        if experiment.get("mode") == "teacher-demonstration" and experiment.get("setting") == "residential-tutoring":
            errors.append(f"experiment[{index}]: teacher demonstration is not permitted in residential tutoring")
        if experiment.get("mode") == "official-video-data" and experiment.get("setting") != "video-or-data":
            errors.append(f"experiment[{index}]: official-video-data mode requires video-or-data setting")
        if experiment.get("mode") == "formal-lab-only" and experiment.get("setting") != "formal-laboratory":
            errors.append(f"experiment[{index}]: formal-lab-only mode requires formal-laboratory setting")
        if experiment.get("safety_class") in ("formal-lab-only", "prohibited-residential"):
            if experiment.get("student_operation") is not False:
                errors.append(f"experiment[{index}]: high-risk record must disable student operation")
            if experiment.get("mode") not in ("official-video-data", "formal-lab-only"):
                errors.append(f"experiment[{index}]: high-risk record must use video/data or formal laboratory")
        experiment_text = "\n".join(
            str(value)
            for field in ("purpose", "hazards", "waste_plan", "replacement_evidence")
            for value in (
                experiment.get(field, [])
                if isinstance(experiment.get(field), list)
                else [experiment.get(field, "")]
            )
        )
        if HIGH_RISK_EXPERIMENT.search(experiment_text):
            if experiment.get("student_operation") is not False:
                errors.append(f"experiment[{index}]: high-risk reagent or operation must disable student operation")
            if experiment.get("setting") not in ("formal-laboratory", "video-or-data"):
                errors.append(f"experiment[{index}]: high-risk reagent or operation requires formal laboratory or video/data")
            if experiment.get("mode") not in ("official-video-data", "formal-lab-only"):
                errors.append(f"experiment[{index}]: high-risk reagent or operation requires video/data or formal-lab-only mode")
            if experiment.get("safety_class") not in ("formal-lab-only", "prohibited-residential"):
                errors.append(f"experiment[{index}]: high-risk reagent or operation has an invalid safety class")

    rendered_without_experiment_records = "\n".join(
        text for key, value in manifest.items()
        if key not in {"internal", "sources", "experiments"}
        for text in ([value] if isinstance(value, str) else [])
    )
    broader_rendered_text = "\n".join(authored_content_strings({
        key: value for key, value in manifest.items() if key != "experiments"
    }))
    inferred_experiment = bool(EXPERIMENT_TRIGGER.search(rendered_without_experiment_records + "\n" + broader_rendered_text))
    declared_experiment = internal.get("experimental_content") is True if isinstance(internal, dict) else False
    if inferred_experiment and not declared_experiment:
        errors.append("rendered content refers to experimental work but internal.experimental_content is false")
    if declared_experiment and not experiments:
        errors.append("internal.experimental_content is true but experiments is empty")
    if not declared_experiment and experiments:
        errors.append("experiments must be empty when internal.experimental_content is false")
    if declared_experiment and HIGH_RISK_EXPERIMENT.search(broader_rendered_text):
        unsafe = [
            experiment.get("id") for experiment in experiments
            if experiment.get("student_operation") is True or experiment.get("setting") == "residential-tutoring"
        ]
        if unsafe:
            errors.append(f"high-risk chemistry content cannot be student-operated or residential: {unsafe}")

    modules = manifest["modules"] if isinstance(manifest["modules"], list) else []
    kp_ids: set[str] = set()
    for index, module in enumerate(modules, 1):
        if not isinstance(module, dict):
            errors.append(f"module[{index}] must be an object")
            continue
        require_keys(module, ["id", "title", "short", "textbook_anchor_tex", "source_ids", "core_understanding_tex", "knowledge_box_tex", "example", "practice", "model_problem", "summary_tex", "importance_tex", "teacher_note_tex"], f"module[{index}]", errors)
        reject_unknown_keys(
            module,
            {"id", "title", "short", "textbook_anchor_tex", "source_ids", "core_understanding_tex", "knowledge_box_tex", "example", "practice", "model_problem", "summary_tex", "importance_tex", "teacher_note_tex"},
            f"module[{index}]",
            errors,
        )
        mid = module.get("id")
        if valid_id(mid) and mid in kp_ids:
            errors.append(f"duplicate module id {mid!r}")
        if mid is not None and not valid_id(mid):
            errors.append(f"module[{index}].id must match [A-Za-z0-9-]+")
        if valid_id(mid):
            kp_ids.add(mid)
        for field in (
            "title", "short", "textbook_anchor_tex", "core_understanding_tex",
            "knowledge_box_tex", "summary_tex", "importance_tex", "teacher_note_tex",
        ):
            if field in module and not nonempty(module[field]):
                errors.append(f"module[{index}].{field} must be nonempty")
        module_source_ids = module.get("source_ids") if isinstance(module.get("source_ids"), list) else []
        if not module_source_ids:
            errors.append(f"module[{index}].source_ids must be a nonempty list")
        if contains_duplicates(module_source_ids):
            errors.append(f"module[{index}].source_ids must not contain duplicates")
        for sid in module_source_ids:
            if not valid_id(sid):
                errors.append(f"module[{index}] has invalid source_id {sid!r}")
                continue
            if sid not in source_ids:
                errors.append(f"module[{index}] has unresolved source_id {sid!r}")
        if module_source_ids and not any(
            source_records.get(sid, {}).get("source_type") != "secondary-cross-check"
            for sid in module_source_ids
            if valid_id(sid) and sid in source_records
        ):
            errors.append(f"module[{index}] requires at least one non-secondary source")
        for field in ("example", "practice", "model_problem"):
            if field in module and not isinstance(module[field], dict):
                errors.append(f"module[{index}].{field} must be an object")

    questions = iter_questions(manifest)
    question_ids: set[str] = set()
    for label, item in questions:
        expected_type = {
            "diagnostics": "diagnostic",
            "comprehensive": "comprehensive",
            "exit_check": "exit",
            "homework": "homework",
        }.get(label)
        if expected_type is None:
            expected_type = {
                "example": "example",
                "practice": "practice",
                "model_problem": "model",
            }.get(label.rsplit(".", 1)[-1], "")
        validate_question(label, item, source_records, kp_ids, errors, warnings, expected_type)
        qid = item.get("id")
        if valid_id(qid) and qid in question_ids:
            errors.append(f"duplicate question id {qid!r}")
        if valid_id(qid):
            question_ids.add(qid)

    for index, module in enumerate(modules, 1):
        if not isinstance(module, dict):
            continue
        mid = module.get("id")
        if not mid:
            continue
        for field in ("example", "practice", "model_problem"):
            field_value = module.get(field)
            refs = question_kp_refs(field_value) if isinstance(field_value, dict) else []
            if mid not in refs:
                errors.append(f"module[{index}].{field} must train its own knowledge point {mid}")
        downstream = [
            item for label, item in questions
            if label in {"comprehensive", "homework"} and mid in question_kp_refs(item)
        ]
        if not downstream:
            errors.append(f"knowledge point {mid} has no comprehensive or homework coverage")

    exit_items = manifest.get("exit_check", [])
    if not isinstance(exit_items, list):
        exit_items = []
    exit_coverage = {
        kp
        for item in exit_items
        if isinstance(item, dict)
        for kp in question_kp_refs(item)
        if valid_id(kp)
    }
    missing_exit = kp_ids - exit_coverage
    if missing_exit:
        errors.append(f"exit_check must cover every knowledge point; missing {sorted(missing_exit)}")

    homework = manifest.get("homework", []) if isinstance(manifest.get("homework"), list) else []
    homework_tiers = [item.get("tier") for item in homework if isinstance(item, dict)]
    if "A" not in homework_tiers or "B" not in homework_tiers:
        errors.append("homework must include both A and B tiers")
    if homework_tiers.count("C") > 1:
        errors.append("homework may contain at most one C-tier item for a weak-foundation lesson")
    valid_difficulties = [
        item.get("difficulty") for _, item in questions
        if isinstance(item.get("difficulty"), int) and not isinstance(item.get("difficulty"), bool)
    ]
    if any(level == 5 for level in valid_difficulties):
        warnings.append("difficulty level 5 requires an explicit user request and manual scope review")
    level4_count = sum(level == 4 for level in valid_difficulties)
    allowed_level4 = max(1, (len(valid_difficulties) + 19) // 20)
    if level4_count > allowed_level4:
        warnings.append(
            f"difficulty level 4 appears {level4_count} times; weak-foundation target is at most about 5%"
        )

    for text in authored_content_strings(manifest):
        for forbidden in FORBIDDEN_VISIBLE:
            if forbidden in text:
                errors.append(f"visible content contains forbidden printed label {forbidden!r}")

    for text in authored_content_strings(manifest):
        command = FORBIDDEN_LAYOUT_COMMAND.search(text)
        if command:
            errors.append(f"model-authored content contains forbidden layout command {command.group(0)!r}")
        environment = FORBIDDEN_LAYOUT_ENVIRONMENT.search(text)
        if environment:
            errors.append(f"model-authored content contains forbidden layout environment {environment.group(0)!r}")
        spaced_break = FORBIDDEN_SPACED_LINEBREAK.search(text)
        if spaced_break:
            errors.append(f"model-authored content contains forbidden spaced line break {spaced_break.group(0)!r}")

    stats = {
        "source_count": len(source_ids),
        "knowledge_point_count": len(kp_ids),
        "question_count": len(question_ids),
        "experiment_count": len(experiment_ids),
        "content_status": internal.get("content_status") if isinstance(internal, dict) else None,
    }
    return errors, warnings, stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        manifest = load_json(args.manifest)
        errors, warnings, stats = validate_manifest(manifest)
        local_errors, local_verified = validate_local_source_files(
            manifest, args.manifest.resolve().parent
        )
        errors.extend(local_errors)
        stats["verified_local_source_count"] = len(local_verified)
    except Exception as exc:
        errors, warnings, stats = [str(exc)], [], {}
    report = {"passed": not errors, "errors": errors, "warnings": warnings, "stats": stats}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
