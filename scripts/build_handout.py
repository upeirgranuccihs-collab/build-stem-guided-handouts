#!/usr/bin/env python3
"""Render student and teacher LaTeX from one validated manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from validate_manifest import load_json, validate_local_source_files, validate_manifest


SKILL_ROOT = Path(__file__).resolve().parents[1]
ASSETS = SKILL_ROOT / "assets"
SUBJECT_DISPLAY = {"math": "数学", "physics": "物理", "chemistry": "化学"}
ANSWER_MACRO = {
    "short": r"\AnswerShort",
    "reason": r"\AnswerReason",
    "routine": r"\AnswerRoutine",
    "multi": r"\AnswerMulti",
    "proof": r"\AnswerProof",
}
NEED_HEIGHT = {
    "short": "36mm",
    "reason": "48mm",
    "routine": "68mm",
    "multi": "88mm",
    "proof": "108mm",
}
TYPE_DISPLAY = {
    "diagnostic": "起点诊断",
    "example": "例题",
    "practice": "即时训练",
    "model": "模型训练",
    "comprehensive": "综合题",
    "exit": "出口检测",
    "homework": "课后作业",
}
TIER_MACRO = {"A": r"\tierA", "B": r"\tierB", "C": r"\tierC"}
MODE_DISPLAY = {
    "student-micro": "学生微型实验",
    "teacher-demonstration": "教师演示",
    "official-video-data": "官方视频或数据分析",
    "formal-lab-only": "仅限正规实验室",
}
SAFETY_DISPLAY = {
    "low": "低风险",
    "controlled": "受控风险",
    "formal-lab-only": "正规实验室限定",
    "prohibited-residential": "住宅家教禁做",
}
SETTING_DISPLAY = {
    "residential-tutoring": "住宅家教场景",
    "school-laboratory": "学校实验室",
    "formal-laboratory": "正规实验室",
    "video-or-data": "视频或数据分析",
}


def tex_plain(value: Any) -> str:
    """Escape non-TeX manifest fields before inserting them into LaTeX."""
    replacements = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "$": r"\$",
        "&": r"\&",
        "%": r"\%",
        "#": r"\#",
        "_": r"\_",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in str(value))


def plain_list(values: list[str], empty: str = "无") -> str:
    return "；".join(tex_plain(value) for value in values) if values else empty


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def renderer_contract(lock: dict[str, Any]) -> dict[str, str]:
    return {
        "renderer_version": str(lock.get("renderer_version", "")),
        "renderer_sha256": str(lock.get("renderer_sha256", "")),
        "student_template_sha256": str(lock.get("student_template_sha256", "")),
        "teacher_template_sha256": str(lock.get("teacher_template_sha256", "")),
        "style_sha256": str(lock.get("style_sha256", "")),
    }


def renderer_contract_errors(lock: dict[str, Any]) -> list[str]:
    expected = renderer_contract(lock)
    actual = {
        "renderer_sha256": sha256(Path(__file__).resolve()),
        "student_template_sha256": sha256(ASSETS / "student-template.tex"),
        "teacher_template_sha256": sha256(ASSETS / "teacher-template.tex"),
        "style_sha256": sha256(ASSETS / "stemhandout.sty"),
    }
    errors: list[str] = []
    if not expected["renderer_version"]:
        errors.append("toolchain lock is missing renderer_version")
    for field, actual_hash in actual.items():
        if not re.fullmatch(r"[0-9a-f]{64}", expected[field]):
            errors.append(f"toolchain lock has invalid {field}")
        elif expected[field] != actual_hash:
            errors.append(f"renderer contract drift: {field}")
    return errors


def fill_template(template: str, *, subject: str, short_title: str, style_version: str, body: str) -> str:
    return (
        template.replace("%%SUBJECT%%", subject)
        .replace("%%SHORT_TITLE%%", short_title)
        .replace("%%STYLE_VERSION%%", style_version)
        .replace("%%BODY%%", body)
    )


def student_question(item: dict[str, Any]) -> str:
    answer_macro = ANSWER_MACRO[item["answer_space"]]
    need = NEED_HEIGHT[item["answer_space"]]
    tier = rf"{TIER_MACRO[item['tier']]}\enspace " if item["type"] == "homework" else ""
    return rf"""
\begin{{questionblock}}{{{need}}}
\qid{{{tex_plain(item['id'])}}}\enspace\difficulty{{{item['difficulty']}}}\enspace {tier}{item['stem_tex']}
{answer_macro}
\end{{questionblock}}
"""


def teacher_answer(item: dict[str, Any]) -> str:
    return rf"""
\Needspace{{45mm}}
\begin{{teacherbox}}[\qid{{{tex_plain(item['id'])}}}\enspace {tex_plain(item['short'])}]
\textbf{{题干：}}{item['stem_tex']}

\textbf{{参考答案：}}{item['answer_tex']}

\textbf{{完整解析：}}{item['solution_tex']}

\textbf{{独立校验：}}{tex_plain(item['verification'])}

\textbf{{评分点：}}{item['scoring_tex']}

\textbf{{错因与干预：}}{item['intervention_tex']}
\end{{teacherbox}}
"""


def worked_example(item: dict[str, Any]) -> str:
    return rf"""
\NeedExample
\subsubsection*{{例题演示}}
\qid{{{tex_plain(item['id'])}}}\enspace\difficulty{{{item['difficulty']}}}\enspace {item['stem_tex']}

\textbf{{【过程答案】}}

{item['solution_tex']}

\textbf{{【结果校验】}}{tex_plain(item['verification'])}
"""


def module_student(index: int, module: dict[str, Any], first: bool = False) -> str:
    module_title = tex_plain(module["title"])
    heading = rf"\subsection*{{知识点 {index}：{module_title}}}" if first else rf"\StartModule{{知识点 {index}：{module_title}}}"
    return rf"""
{heading}
\textbf{{【课本位置】}}{module['textbook_anchor_tex']}

\textbf{{【核心理解】}}{module['core_understanding_tex']}

\begin{{knowledgebox}}[逻辑推导与最低必会流程]
{module['knowledge_box_tex']}
\end{{knowledgebox}}

{worked_example(module['example'])}

\subsubsection*{{对应训练与举一反三}}
{student_question(module['practice'])}

\begin{{summarybox}}[本知识点小结]
{module['summary_tex']}
\end{{summarybox}}

\subsubsection*{{高考典型模型演练}}
{student_question(module['model_problem'])}

{{\small\color{{HandoutRule}}【高考重要程度】{module['importance_tex']}}}
"""


def numbered_questions(items: list[dict[str, Any]]) -> str:
    return "\n".join(student_question(item) for item in items)


def ordered_scored_questions(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    items.extend(manifest["diagnostics"])
    for module in manifest["modules"]:
        items.extend([module["example"], module["practice"], module["model_problem"]])
    items.extend(manifest["comprehensive"])
    items.extend(manifest["exit_check"])
    items.extend(manifest["homework"])
    return items


def mastery_rows(manifest: dict[str, Any]) -> str:
    rows: list[str] = []
    for item in manifest["diagnostics"]:
        rows.append(rf"{tex_plain(item['id'])} & {tex_plain(item['short'])} & 起点诊断 & & \\")
    for index, module in enumerate(manifest["modules"], 1):
        rows.append(rf"{tex_plain(module['id'])} & {tex_plain(module['short'])} & 知识点 & & \\")
        for field in ("practice", "model_problem"):
            item = module[field]
            rows.append(rf"{tex_plain(item['id'])} & {tex_plain(item['short'])} & {TYPE_DISPLAY[item['type']]} & & \\")
    for field in ("comprehensive", "exit_check", "homework"):
        for item in manifest[field]:
            rows.append(rf"{tex_plain(item['id'])} & {tex_plain(item['short'])} & {TYPE_DISPLAY[item['type']]} & & \\")
    return "\n".join(rows)


def errors_table(errors: list[dict[str, Any]]) -> str:
    rows = "\n".join(
        rf"{tex_plain(item['category'])} & {tex_plain(item['symptom'])} & {tex_plain(item['action'])} \\" for item in errors
    )
    return rf"""
\noindent\begin{{tabularx}}{{\textwidth}}{{@{{}}p{{32mm}}XX@{{}}}}
\toprule
常见错误类型 & 典型表现 & 纠正动作 \\
\midrule
{rows}
\bottomrule
\end{{tabularx}}
"""


def experiment_boxes(
    experiments: list[dict[str, Any]],
    *,
    student_only: bool,
    first_box_reserved: bool = False,
) -> str:
    selected = [item for item in experiments if item["student_operation"]] if student_only else experiments
    boxes: list[str] = []
    for index, item in enumerate(selected):
        needspace = "" if first_box_reserved and index == 0 else r"\Needspace{58mm}"
        boxes.append(rf"""
{needspace}
\begin{{summarybox}}[{tex_plain(item['id'])}｜{tex_plain(item['purpose'])}]
\textbf{{实施方式：}}{tex_plain(MODE_DISPLAY[item['mode']])}；
\textbf{{安全等级：}}{tex_plain(SAFETY_DISPLAY[item['safety_class']])}；
\textbf{{实施场所：}}{tex_plain(SETTING_DISPLAY[item['setting']])}。

\textbf{{主要风险：}}{plain_list(item['hazards'])}

\textbf{{个人防护：}}{plain_list(item['ppe'])}

\textbf{{废物处理：}}{tex_plain(item['waste_plan'])}

\textbf{{替代证据与局限：}}{tex_plain(item['replacement_evidence'])}
\end{{summarybox}}
""")
    return "".join(boxes)


def student_body(manifest: dict[str, Any]) -> str:
    lesson = manifest["lesson"]
    textbook = manifest["textbook"]
    subject = SUBJECT_DISPLAY[manifest["subject"]]
    goals = "\n".join(rf"\item {tex_plain(goal)}" for goal in manifest["goals"])
    parts = [rf"""
\LessonTitle{{{tex_plain(lesson['number'])}}}{{{tex_plain(lesson['title'])}}}
\StudentMeta{{{lesson['duration_minutes']} 分钟}}{{{textbook['anchor_tex']}}}{{{lesson['prerequisites_tex']}}}{{{lesson['coverage_tex']}}}

\NeedSection\section*{{一、课时教学目标与起点诊断}}
\subsection*{{1. 可检测目标}}
\begin{{enumerate}}
{goals}
\end{{enumerate}}

\subsection*{{2. 知识点全景图}}
\begin{{knowledgebox}}[本课学习链]
{manifest['knowledge_map_tex']}
\end{{knowledgebox}}

\subsection*{{3. 课前微诊断}}
"""]
    parts.append(numbered_questions(manifest["diagnostics"]))
    student_experiments = experiment_boxes(
        manifest["experiments"], student_only=True, first_box_reserved=True
    )
    if student_experiments:
        parts.append("\n\\Needspace{85mm}\\subsection*{4. 实验实施与安全}\n")
        parts.append(student_experiments)
    parts.append("\n\\Needspace{105mm}\\section*{二、核心知识点循环讲练}\n")
    for index, module in enumerate(manifest["modules"], 1):
        parts.append(module_student(index, module, first=(index == 1)))
    parts.append("\n\\NewMajorSection{三、知识整合与综合提升}\n")
    parts.append(numbered_questions(manifest["comprehensive"]))
    parts.append("\n\\NeedSection\\section*{四、课堂出口检测}\n")
    parts.append(numbered_questions(manifest["exit_check"]))
    parts.append(rf"""
\NewMajorSection{{五、课后习题}}
建议总用时不超过 {tex_plain(lesson['homework_minutes'])} 分钟。A 层全部必做，B 层原则上必做，C 层选做。
""")
    parts.append(numbered_questions(manifest["homework"]))
    parts.append(rf"""
\NewMajorSection{{六、全课总结梳理}}
\begin{{knowledgebox}}[文字版思维导图]
{manifest['mindmap_tex']}
\end{{knowledgebox}}

{errors_table(manifest['common_errors'])}

\NeedSection\section*{{七、掌握度自评表}}
\textbf{{填写方式：}}5=能独立讲给别人；4=独立做对；3=提示或翻书后能做对；2=提示后能做但不熟练；1=听懂但不会启动；0=基本不会。

\BeginMasteryTable
{mastery_rows(manifest)}
\EndMasteryTable

\begin{{summarybox}}[下节课回流]
下节课开头从掌握度最低的项目中选择 2 项进行延迟回测。必须记录具体错因与下一步动作。
\end{{summarybox}}
""")
    return "".join(parts)


def timeline_table(items: list[dict[str, Any]]) -> str:
    rows = "\n".join(
        rf"{tex_plain(item['minutes'])} & {tex_plain(item['stage'])} & {tex_plain(item['teacher_action'])} & {tex_plain(item['evidence'])} \\" for item in items
    )
    return rf"""
\begin{{longtable}}{{@{{}}p{{22mm}}p{{30mm}}p{{60mm}}p{{49mm}}@{{}}}}
\toprule
时间 & 环节 & 教师动作 & 达标证据 \\
\midrule
\endfirsthead
\toprule
时间 & 环节 & 教师动作 & 达标证据 \\
\midrule
\endhead
{rows}
\bottomrule
\end{{longtable}}
"""


def teacher_body(manifest: dict[str, Any]) -> str:
    lesson = manifest["lesson"]
    textbook = manifest["textbook"]
    subject = SUBJECT_DISPLAY[manifest["subject"]]
    parts = [rf"""
\begin{{center}}
{{\fontsize{{19pt}}{{24pt}}\selectfont\bfseries 第 {tex_plain(lesson['number'])} 课时｜{subject}｜教师解析与教学流程}}\\[8pt]
{{\color{{HandoutRule}}与学生版题号和题干一一对应}}
\end{{center}}

\TeacherMeta{{{lesson['duration_minutes']} 分钟}}{{{textbook['anchor_tex']}}}{{学生例题含完整示范；独立训练答案仅见本册。}}

{experiment_boxes(manifest['experiments'], student_only=False)}

\NeedSection\section*{{一、教学时间轴}}
{timeline_table(manifest['timeline'])}

\NeedSection\section*{{二、起点诊断答案与分流}}
"""]
    for item in manifest["diagnostics"]:
        parts.append(teacher_answer(item))
    parts.append(rf"""
\begin{{knowledgebox}}[诊断分流规则]
{manifest.get('diagnostic_rule_tex', '依据独立正确率决定是否补桥；提示后做对不得记为独立掌握。')}
\end{{knowledgebox}}

\NewMajorSection{{三、逐知识点教学抓手与训练解析}}
""")
    for index, module in enumerate(manifest["modules"], 1):
        parts.append(rf"""
\StartModule{{知识点 {index}：{tex_plain(module['title'])}}}
\begin{{summarybox}}[板书主线与课堂追问]
{module['teacher_note_tex']}
\end{{summarybox}}
""")
        parts.append(teacher_answer(module["example"]))
        parts.append(teacher_answer(module["practice"]))
        parts.append(teacher_answer(module["model_problem"]))
    for title, field in (
        ("四、知识整合与综合提升解析", "comprehensive"),
        ("五、课堂出口检测解析", "exit_check"),
        ("六、课后习题解析", "homework"),
    ):
        parts.append(rf"\NeedSection\section*{{{title}}}" + "\n")
        for item in manifest[field]:
            parts.append(teacher_answer(item))
    parts.append(rf"""
\NeedSection\section*{{七、整课复盘与后续安排}}
{errors_table(manifest['common_errors'])}

\begin{{knowledgebox}}[下节课进入条件]
{manifest.get('next_rule_tex', '出口检测和对应训练达到既定标准后推进；否则先做定点补救。')}
\end{{knowledgebox}}
""")
    return "".join(parts)


def build(manifest_path: Path, out_dir: Path) -> dict[str, Any]:
    manifest = load_json(manifest_path)
    errors, warnings, stats = validate_manifest(manifest)
    local_errors, local_verification = validate_local_source_files(
        manifest, manifest_path.resolve().parent
    )
    errors.extend(local_errors)
    lock = load_json(ASSETS / "toolchain-lock.json")
    errors.extend(renderer_contract_errors(lock))
    if lock.get("style_version") != manifest.get("template_version"):
        errors.append("manifest.template_version does not match the locked style version")
    if errors:
        raise ValueError("Manifest validation failed:\n- " + "\n- ".join(errors))
    out_dir.mkdir(parents=True, exist_ok=True)
    resolved_out = out_dir.resolve()
    render_dir = (resolved_out / "render").resolve()
    if render_dir.parent != resolved_out:
        raise ValueError("Render directory escaped output directory")
    if render_dir.exists():
        shutil.rmtree(render_dir)
    for role in ("student", "teacher"):
        for suffix in (
            "pdf", "aux", "log", "out", "toc", "xdv", "synctex.gz", "extracted.txt",
        ):
            stale = resolved_out / f"{role}.{suffix}"
            if stale.exists():
                stale.unlink()
        for stale in resolved_out.glob(f"{role}.compile-pass-*.txt"):
            stale.unlink()
    (out_dir / "lesson.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    shutil.copy2(ASSETS / "stemhandout.sty", out_dir / "stemhandout.sty")
    shutil.copy2(ASSETS / "toolchain-lock.json", out_dir / "toolchain-lock.json")
    student_template = (ASSETS / "student-template.tex").read_text(encoding="utf-8")
    teacher_template = (ASSETS / "teacher-template.tex").read_text(encoding="utf-8")
    subject = SUBJECT_DISPLAY[manifest["subject"]]
    lesson = manifest["lesson"]
    style_version = manifest["template_version"]
    student_tex = fill_template(
        student_template,
        subject=subject,
        short_title=tex_plain(lesson["short_title"]),
        style_version=style_version,
        body=student_body(manifest),
    )
    teacher_tex = fill_template(
        teacher_template,
        subject=subject,
        short_title=tex_plain(lesson["short_title"]),
        style_version=style_version,
        body=teacher_body(manifest),
    )
    (out_dir / "student.tex").write_text(student_tex, encoding="utf-8")
    (out_dir / "teacher.tex").write_text(teacher_tex, encoding="utf-8")
    ordered_questions = ordered_scored_questions(manifest)
    evidence = {
        "schema_version": manifest["schema_version"],
        "template_version": style_version,
        "textbook": manifest["textbook"],
        "content_status": manifest["internal"]["content_status"],
        "sources": manifest["sources"],
        "knowledge_source_map": {
            module["id"]: module["source_ids"] for module in manifest["modules"]
        },
        "question_source_map": {
            item["id"]: {
                "source_id": item["source_id"],
                "source_type": item["source_type"],
                "adapted": item["source_type"] != "official-exam",
            }
            for item in ordered_questions
        },
        "experiment_source_map": {
            item["id"]: item["source_ids"] for item in manifest["experiments"]
        },
        "local_source_verification": local_verification,
    }
    (out_dir / "evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    checksums = {
        name: sha256(out_dir / name)
        for name in (
            "lesson.manifest.json", "student.tex", "teacher.tex", "stemhandout.sty",
            "toolchain-lock.json", "evidence.json",
        )
    }
    checksums["renderer_contract"] = renderer_contract(lock)
    checksums["question_order"] = [item["id"] for item in ordered_questions]
    checksums["normalized_stem_sha256"] = {
        item["id"]: hashlib.sha256(
            re.sub(r"\s+", " ", item["stem_tex"]).strip().encode("utf-8")
        ).hexdigest()
        for item in ordered_questions
    }
    (out_dir / "checksums.json").write_text(
        json.dumps(checksums, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report = {
        "status": (
            "QA_BLOCKED"
            if manifest["internal"]["content_status"] == "verified"
            else "BLOCKED_SOURCE"
        ),
        "stage": "rendered-not-compiled",
        "manifest_warnings": warnings,
        "manifest_stats": stats,
    }
    (out_dir / "qa-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = build(args.manifest, args.out_dir)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
