#!/usr/bin/env python3
"""Compile both handouts, render every page, and run automated PDF gates."""

from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from make_contact_sheet import build_contact_sheet
from validate_manifest import load_json, validate_manifest


SKILL_ROOT = Path(__file__).resolve().parents[1]
ASSETS = SKILL_ROOT / "assets"
A4_WIDTH = 595.28
A4_HEIGHT = 841.89
PAGE_TOLERANCE = 0.5
OVERFULL_TOLERANCE = 0.5
LEAK_PATTERNS = ("参考答案", "评分点", "错因与干预", "完整解析")
FORBIDDEN_PRINTED_LABELS = ("适用对象", "本课暂缓", "课堂规则")
PLACEHOLDER_PATTERNS = ("TODO", "TBD", "待填写")
FORBIDDEN_GENERATED_COMMANDS = (
    r"\geometry", r"\newgeometry", r"\restoregeometry", r"\setmainfont",
    r"\setCJKmainfont", r"\setCJKsansfont",
)


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ordered_questions(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    items.extend(manifest["diagnostics"])
    for module in manifest["modules"]:
        items.extend([module["example"], module["practice"], module["model_problem"]])
    items.extend(manifest["comprehensive"])
    items.extend(manifest["exit_check"])
    items.extend(manifest["homework"])
    return items


def tex_plain(value: Any) -> str:
    replacements = {
        "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$",
        "&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_",
        "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in str(value))


def strip_tex_comments(text: str) -> str:
    cleaned: list[str] = []
    for line in text.splitlines():
        cut = len(line)
        for index, char in enumerate(line):
            if char != "%":
                continue
            slash_count = 0
            cursor = index - 1
            while cursor >= 0 and line[cursor] == "\\":
                slash_count += 1
                cursor -= 1
            if slash_count % 2 == 0:
                cut = index
                break
        cleaned.append(line[:cut])
    return "\n".join(cleaned)


def braces_balanced(text: str) -> bool:
    depth = 0
    for index, char in enumerate(text):
        if char not in "{}":
            continue
        slash_count = 0
        cursor = index - 1
        while cursor >= 0 and text[cursor] == "\\":
            slash_count += 1
            cursor -= 1
        if slash_count % 2:
            continue
        depth += 1 if char == "{" else -1
        if depth < 0:
            return False
    return depth == 0


def latex_source_gate(path: Path, role: str, manifest: dict[str, Any]) -> tuple[list[str], list[str]]:
    layout_errors: list[str] = []
    parity_errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    clean = strip_tex_comments(text)
    expected_documentclass = r"\documentclass[a4paper,11pt,UTF8]{ctexart}"
    if clean.count(expected_documentclass) != 1:
        layout_errors.append(f"{role}: generated source must contain the locked documentclass exactly once")
    if len(re.findall(r"\\documentclass\b", clean)) != 1:
        layout_errors.append(f"{role}: generated source has an unexpected documentclass command")
    packages = re.findall(r"\\usepackage(?:\[[^\]]*\])?\{([^}]*)\}", clean)
    if packages != ["stemhandout"]:
        layout_errors.append(f"{role}: generated source may load only stemhandout, found {packages}")
    if clean.count(r"\begin{document}") != 1 or clean.count(r"\end{document}") != 1:
        layout_errors.append(f"{role}: generated source must contain exactly one document environment")
    for pattern in PLACEHOLDER_PATTERNS:
        if pattern in clean:
            parity_errors.append(f"{role}: unresolved placeholder {pattern!r}")
    for label in FORBIDDEN_PRINTED_LABELS:
        if label in clean:
            parity_errors.append(f"{role}: forbidden printed label {label!r}")
    for command in FORBIDDEN_GENERATED_COMMANDS:
        if command in clean:
            layout_errors.append(f"{role}: generated source contains forbidden layout command {command!r}")
    if not braces_balanced(clean):
        layout_errors.append(f"{role}: unbalanced LaTeX braces")
    begins = Counter(re.findall(r"\\begin\{([^}]+)\}", clean))
    ends = Counter(re.findall(r"\\end\{([^}]+)\}", clean))
    if begins != ends:
        layout_errors.append(f"{role}: unbalanced LaTeX environments")

    items = ordered_questions(manifest)
    expected_order = [item["id"] for item in items]
    actual_positions: list[int] = []
    for item in items:
        marker = rf"\qid{{{item['id']}}}"
        count = clean.count(marker)
        if count != 1:
            parity_errors.append(f"{role}: expected one rendered marker for {item['id']}, found {count}")
        actual_positions.append(clean.find(marker))
        if item["stem_tex"] not in clean:
            parity_errors.append(f"{role}: missing exact stem for {item['id']}")
        if role == "teacher":
            expected_fields = {
                "answer_tex": item["answer_tex"],
                "solution_tex": item["solution_tex"],
                "verification": tex_plain(item["verification"]),
                "scoring_tex": item["scoring_tex"],
                "intervention_tex": item["intervention_tex"],
            }
            for field, expected in expected_fields.items():
                if expected not in clean:
                    parity_errors.append(f"{role}: missing exact {field} for {item['id']}")
    if any(position < 0 for position in actual_positions) or actual_positions != sorted(actual_positions):
        parity_errors.append(f"{role}: question order differs from manifest order {expected_order}")
    return layout_errors, parity_errors


def verify_build_checksums(build_dir: Path, checksums: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for name in ("lesson.manifest.json", "student.tex", "teacher.tex", "evidence.json"):
        expected = checksums.get(name)
        path = build_dir / name
        if not isinstance(expected, str) or not path.exists() or file_hash(path) != expected:
            errors.append(f"build input checksum mismatch: {name}")
    return errors


def renderer_contract_errors(lock: dict[str, Any], checksums: dict[str, Any]) -> list[str]:
    expected = {
        "renderer_version": str(lock.get("renderer_version", "")),
        "renderer_sha256": str(lock.get("renderer_sha256", "")),
        "student_template_sha256": str(lock.get("student_template_sha256", "")),
        "teacher_template_sha256": str(lock.get("teacher_template_sha256", "")),
        "style_sha256": str(lock.get("style_sha256", "")),
    }
    current = {
        "renderer_sha256": file_hash(SKILL_ROOT / "scripts" / "build_handout.py"),
        "student_template_sha256": file_hash(ASSETS / "student-template.tex"),
        "teacher_template_sha256": file_hash(ASSETS / "teacher-template.tex"),
        "style_sha256": file_hash(ASSETS / "stemhandout.sty"),
    }
    errors: list[str] = []
    if not expected["renderer_version"]:
        errors.append("toolchain lock is missing renderer_version")
    for field, actual_hash in current.items():
        if not re.fullmatch(r"[0-9a-f]{64}", expected[field]):
            errors.append(f"toolchain lock has invalid {field}")
        elif expected[field] != actual_hash:
            errors.append(f"renderer contract drift: {field}")
    if checksums.get("renderer_contract") != expected:
        errors.append("build renderer contract does not match the installed lock")
    return errors


def find_tool(explicit: str | None, name: str) -> str | None:
    if explicit:
        candidate = Path(explicit)
        if candidate.exists():
            return str(candidate)
        resolved = shutil.which(explicit)
        return resolved
    return shutil.which(name) or shutil.which(name + ".exe") or shutil.which(name + ".cmd")


def run(command: list[str], cwd: Path, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        check=False,
    )


def compile_tex(engine: str, build_dir: Path, role: str) -> tuple[list[str], list[str], list[str], int]:
    toolchain_errors: list[str] = []
    layout_errors: list[str] = []
    warnings: list[str] = []
    for suffix in ("aux", "log", "out", "toc", "pdf", "xdv", "synctex.gz", "extracted.txt"):
        path = build_dir / f"{role}.{suffix}"
        if path.exists():
            path.unlink()
    for old_report in build_dir.glob(f"{role}.compile-pass-*.txt"):
        old_report.unlink()
    previous_aux: str | None = None
    pass_count = 0
    stable = False
    nonzero_message: str | None = None
    for pass_count in range(1, 4):
        result = run(
            [
                engine, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                "-file-line-error", f"-jobname={role}", f"{role}.tex",
            ],
            build_dir,
        )
        (build_dir / f"{role}.compile-pass-{pass_count}.txt").write_text(result.stdout, encoding="utf-8")
        if result.returncode != 0:
            nonzero_message = f"{role}: XeLaTeX pass {pass_count} returned {result.returncode}"
            break
        aux = build_dir / f"{role}.aux"
        if not aux.exists():
            layout_errors.append(f"{role}: missing auxiliary file after pass {pass_count}")
            break
        aux_hash = file_hash(aux)
        if pass_count >= 2 and aux_hash == previous_aux:
            stable = True
            break
        previous_aux = aux_hash
    if nonzero_message is None and not layout_errors and not stable:
        layout_errors.append(f"{role}: references did not stabilize after three XeLaTeX passes")

    log_path = build_dir / f"{role}.log"
    if not log_path.exists():
        toolchain_errors.append(f"{role}: missing LaTeX log")
        if nonzero_message:
            toolchain_errors.append(nonzero_message)
        return toolchain_errors, layout_errors, warnings, pass_count
    log = log_path.read_text(encoding="utf-8", errors="replace")
    toolchain_patterns = {
        "missing glyph": r"Missing character:",
        "missing package or input file": r"LaTeX Error: File [`']?[^'`\n]+(?:\.sty|\.cls|\.def|\.fd)['`]? not found",
        "fontspec font not found": r"fontspec (?:error|warning).*?(?:not found|cannot be found)",
        "font loading failure": r"font .*?(?:not loadable|cannot be found)",
        "font warning": r"LaTeX Font Warning",
    }
    layout_patterns = {
        "undefined control sequence": r"Undefined control sequence",
        "undefined references": r"There were undefined references|Reference .* undefined",
        "emergency stop": r"Emergency stop|Fatal error",
    }
    for label, pattern in toolchain_patterns.items():
        if re.search(pattern, log, flags=re.IGNORECASE):
            toolchain_errors.append(f"{role}: {label}")
    for label, pattern in layout_patterns.items():
        if re.search(pattern, log, flags=re.IGNORECASE):
            if label == "emergency stop" and toolchain_errors:
                continue
            layout_errors.append(f"{role}: {label}")
    if nonzero_message:
        if toolchain_errors:
            toolchain_errors.append(nonzero_message)
        else:
            layout_errors.append(nonzero_message)
    for match in re.finditer(r"Overfull \\[hv]box \(([-+]?\d+(?:\.\d+)?)pt too (?:wide|high)\)", log):
        amount = abs(float(match.group(1)))
        if amount > OVERFULL_TOLERANCE:
            layout_errors.append(f"{role}: overfull box {amount:.3f}pt exceeds {OVERFULL_TOLERANCE}pt")
    underfull_count = len(re.findall(r"Underfull \\[hv]box", log))
    if underfull_count:
        warnings.append(f"{role}: {underfull_count} underfull box warnings require visual review")
    pdf = build_dir / f"{role}.pdf"
    if not pdf.exists() or pdf.stat().st_size == 0:
        target = toolchain_errors if toolchain_errors else layout_errors
        target.append(f"{role}: missing or empty PDF")
    return toolchain_errors, layout_errors, warnings, pass_count


def pdf_info(pdfinfo: str, pdf: Path, cwd: Path) -> dict[str, Any]:
    result = run([pdfinfo, str(pdf)], cwd)
    if result.returncode != 0:
        raise RuntimeError(f"pdfinfo failed for {pdf.name}: {result.stdout}")
    pages_match = re.search(r"^Pages:\s+(\d+)", result.stdout, flags=re.MULTILINE)
    if not pages_match:
        raise RuntimeError(f"Could not parse pdfinfo output for {pdf.name}")
    pages = int(pages_match.group(1))
    detail = run([pdfinfo, "-f", "1", "-l", str(pages), "-box", str(pdf)], cwd)
    if detail.returncode != 0:
        raise RuntimeError(f"pdfinfo page inspection failed for {pdf.name}: {detail.stdout}")
    page_sizes = [
        (float(width), float(height))
        for width, height in re.findall(
            r"^Page\s+\d+\s+size:\s+([\d.]+) x ([\d.]+) pts",
            detail.stdout,
            flags=re.MULTILINE,
        )
    ]
    if len(page_sizes) != pages:
        raise RuntimeError(f"Could not inspect every page size for {pdf.name}")
    return {
        "pages": pages,
        "width_pt": page_sizes[0][0],
        "height_pt": page_sizes[0][1],
        "page_sizes_pt": page_sizes,
    }


def render_pdf(pdftoppm: str, pdf: Path, image_dir: Path, cwd: Path) -> list[Path]:
    image_dir.mkdir(parents=True, exist_ok=True)
    prefix = image_dir / "page"
    result = run([pdftoppm, "-png", "-r", "200", str(pdf), str(prefix)], cwd, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"pdftoppm failed for {pdf.name}: {result.stdout}")
    files = sorted(image_dir.glob("page-*.png"))
    if not files:
        raise RuntimeError(f"No page renders produced for {pdf.name}")
    return files


def blank_page_candidates(files: list[Path]) -> list[str]:
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise RuntimeError("Pillow is required for blank-page inspection") from exc
    candidates: list[str] = []
    for file in files:
        image = Image.open(file).convert("L")
        width, height = image.size
        body = image.crop((int(width * 0.05), int(height * 0.10), int(width * 0.95), int(height * 0.90)))
        ink = ImageOps.invert(body).point(lambda value: 255 if value > 25 else 0)
        histogram = ink.histogram()
        ink_fraction = histogram[255] / (body.width * body.height)
        if ink_fraction < 0.00025:
            candidates.append(file.name)
    return candidates


def sparse_page_candidates(files: list[Path]) -> list[str]:
    """Flag pages whose non-header content ends unusually high on the page."""
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise RuntimeError("Pillow is required for page-density inspection") from exc
    candidates: list[str] = []
    for file in files:
        image = Image.open(file).convert("L")
        width, height = image.size
        crop = image.crop((int(width * 0.05), int(height * 0.10), int(width * 0.95), int(height * 0.90)))
        ink = ImageOps.invert(crop).point(lambda value: 255 if value > 20 else 0)
        bbox = ink.getbbox()
        if bbox is None or bbox[3] / crop.height < 0.65:
            candidates.append(file.name)
    return candidates


def extract_text(pdftotext: str | None, pdf: Path, cwd: Path) -> str | None:
    if not pdftotext:
        return None
    target = cwd / f"{pdf.stem}.extracted.txt"
    result = run([pdftotext, "-enc", "UTF-8", str(pdf), str(target)], cwd)
    if result.returncode != 0 or not target.exists():
        return None
    return target.read_text(encoding="utf-8", errors="replace")


def tool_version(tool: str) -> str:
    for flag in ("--version", "-v"):
        try:
            result = subprocess.run([tool, flag], text=True, encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
            output = result.stdout.strip()
            if output and "I/O Error" not in output:
                return output.splitlines()[0]
        except Exception:
            pass
    return "unknown"


def safe_recreate_render(build_dir: Path) -> Path:
    build_dir = build_dir.resolve()
    render = (build_dir / "render").resolve()
    if render.parent != build_dir:
        raise RuntimeError("Render directory escaped build directory")
    if render.exists():
        shutil.rmtree(render)
    render.mkdir(parents=True)
    return render


def remove_stale_outputs(build_dir: Path) -> None:
    build_dir = build_dir.resolve()
    render = (build_dir / "render").resolve()
    if render.parent != build_dir:
        raise RuntimeError("Render directory escaped build directory")
    if render.exists():
        shutil.rmtree(render)
    for role in ("student", "teacher"):
        for suffix in ("pdf", "aux", "log", "out", "toc", "xdv", "synctex.gz", "extracted.txt"):
            path = build_dir / f"{role}.{suffix}"
            if path.exists():
                path.unlink()
        for old_report in build_dir.glob(f"{role}.compile-pass-*.txt"):
            old_report.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_dir", type=Path)
    parser.add_argument("--xelatex")
    parser.add_argument("--pdfinfo")
    parser.add_argument("--pdftoppm")
    parser.add_argument("--pdftotext")
    args = parser.parse_args()
    build_dir = args.build_dir.resolve()
    report_path = build_dir / "qa-report.json"
    report: dict[str, Any] = {
        "status": "TOOLCHAIN_FAIL",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "errors": [],
        "warnings": [],
        "documents": {},
        "visual_qa": {"status": "not-reviewed"},
    }
    remove_stale_outputs(build_dir)
    try:
        required_files = [
            "lesson.manifest.json", "student.tex", "teacher.tex", "stemhandout.sty",
            "toolchain-lock.json", "evidence.json", "checksums.json",
        ]
        for name in required_files:
            if not (build_dir / name).exists():
                report["errors"].append(f"Missing build input: {name}")
        if report["errors"]:
            raise RuntimeError("Build inputs incomplete")
        manifest = load_json(build_dir / "lesson.manifest.json")
        manifest_errors, manifest_warnings, manifest_stats = validate_manifest(manifest)
        report["warnings"].extend(manifest_warnings)
        report["manifest_stats"] = manifest_stats
        if manifest_errors:
            report["errors"].extend(manifest_errors)
            report["status"] = "CONTENT_FAIL"
            raise RuntimeError("Manifest validation failed")
        if manifest["internal"]["content_status"] != "verified":
            report["errors"].append("Textbook or content evidence is not verified")
            report["status"] = "BLOCKED_SOURCE"
            raise RuntimeError("Source verification incomplete")

        checksums_path = build_dir / "checksums.json"
        checksums = json.loads(checksums_path.read_text(encoding="utf-8"))
        integrity_errors = verify_build_checksums(build_dir, checksums)
        if integrity_errors:
            report["errors"].extend(integrity_errors)
            report["status"] = "PARITY_FAIL"
            raise RuntimeError("Generated inputs changed after manifest rendering")
        for name in ("stemhandout.sty", "toolchain-lock.json"):
            expected_asset = ASSETS / name
            if file_hash(build_dir / name) != file_hash(expected_asset):
                report["errors"].append(f"Locked asset differs from installed skill: {name}")
        lock = json.loads((build_dir / "toolchain-lock.json").read_text(encoding="utf-8"))
        report["errors"].extend(renderer_contract_errors(lock, checksums))
        if lock.get("style_version") != manifest.get("template_version"):
            report["errors"].append("manifest.template_version does not match the locked style version")
        if report["errors"]:
            report["status"] = "TOOLCHAIN_FAIL"
            raise RuntimeError("Locked asset integrity failure")

        source_layout_errors: list[str] = []
        source_parity_errors: list[str] = []
        for role in ("student", "teacher"):
            layout_errors, parity_errors = latex_source_gate(build_dir / f"{role}.tex", role, manifest)
            source_layout_errors.extend(layout_errors)
            source_parity_errors.extend(parity_errors)
        if source_layout_errors or source_parity_errors:
            report["errors"].extend(source_layout_errors)
            report["errors"].extend(source_parity_errors)
            report["status"] = "LAYOUT_FAIL" if source_layout_errors else "PARITY_FAIL"
            raise RuntimeError("Generated LaTeX source failed static gates")

        xelatex = find_tool(args.xelatex, "xelatex")
        pdfinfo = find_tool(args.pdfinfo, "pdfinfo")
        pdftoppm = find_tool(args.pdftoppm, "pdftoppm")
        pdftotext = find_tool(args.pdftotext, "pdftotext")
        missing = [
            name for name, value in (
                ("xelatex", xelatex), ("pdfinfo", pdfinfo), ("pdftoppm", pdftoppm),
                ("pdftotext", pdftotext),
            ) if not value
        ]
        if missing:
            report["errors"].append("Missing required tools: " + ", ".join(missing))
            raise RuntimeError("Toolchain incomplete")
        try:
            import PIL
            pillow_version = PIL.__version__
        except Exception as exc:
            report["errors"].append(f"Pillow is required: {exc}")
            raise RuntimeError("Toolchain incomplete") from exc
        xelatex_version = tool_version(xelatex)
        pdfinfo_version = tool_version(pdfinfo)
        pdftoppm_version = tool_version(pdftoppm)
        pdftotext_version = tool_version(pdftotext)
        report["toolchain"] = {
            "xelatex": xelatex_version,
            "pdfinfo": pdfinfo_version,
            "pdftoppm": pdftoppm_version,
            "pdftotext": pdftotext_version,
            "pillow": pillow_version,
            "python": sys.version.split()[0],
            "renderer_version": lock["renderer_version"],
        }
        if f"TeX Live {lock['required_texlive']}" not in xelatex_version:
            report["errors"].append(
                f"XeLaTeX toolchain drift: required TeX Live {lock['required_texlive']}"
            )
        for name, version in (
            ("pdfinfo", pdfinfo_version), ("pdftoppm", pdftoppm_version),
            ("pdftotext", pdftotext_version),
        ):
            if not re.search(rf"(?:version\s+)?{re.escape(lock['required_poppler_major'])}\.", version, re.IGNORECASE):
                report["errors"].append(
                    f"{name} toolchain drift: required Poppler major {lock['required_poppler_major']}"
                )
        if pillow_version.split(".", 1)[0] != str(lock["required_pillow_major"]):
            report["errors"].append(
                f"Pillow toolchain drift: required major {lock['required_pillow_major']}"
            )
        required_python = tuple(int(part) for part in str(lock["required_python_minimum"]).split(".")[:2])
        if sys.version_info[:2] < required_python:
            report["errors"].append(
                f"Python {lock['required_python_minimum']} or newer is required"
            )
        if report["errors"]:
            report["status"] = "TOOLCHAIN_FAIL"
            raise RuntimeError("Toolchain lock mismatch")

        render_root = safe_recreate_render(build_dir)
        contact_dir = render_root / "contact-sheets"
        all_toolchain_errors: list[str] = []
        all_layout_errors: list[str] = []
        all_parity_errors: list[str] = []
        for role in ("student", "teacher"):
            toolchain_errors, layout_errors, compile_warnings, passes = compile_tex(
                xelatex, build_dir, role
            )
            report["warnings"].extend(compile_warnings)
            all_toolchain_errors.extend(toolchain_errors)
            all_layout_errors.extend(layout_errors)
            pdf = build_dir / f"{role}.pdf"
            document: dict[str, Any] = {
                "compile_passes": passes,
                "source_sha256": file_hash(build_dir / f"{role}.tex"),
            }
            if pdf.exists():
                try:
                    info = pdf_info(pdfinfo, pdf, build_dir)
                    document.update(info)
                    bad_sizes = [
                        index for index, (width, height) in enumerate(info["page_sizes_pt"], 1)
                        if abs(width - A4_WIDTH) > PAGE_TOLERANCE or abs(height - A4_HEIGHT) > PAGE_TOLERANCE
                    ]
                    if bad_sizes:
                        all_layout_errors.append(f"{role}: non-A4 page sizes at pages {bad_sizes}")
                    files = render_pdf(pdftoppm, pdf, render_root / role, build_dir)
                    if len(files) != info["pages"]:
                        all_layout_errors.append(f"{role}: rendered page count differs from PDF page count")
                    blanks = blank_page_candidates(files)
                    if blanks:
                        all_layout_errors.append(f"{role}: possible blank pages {blanks}")
                    sparse = sparse_page_candidates(files)
                    if sparse:
                        report["warnings"].append(f"{role}: possible sparse pages {sparse} require visual review")
                    document["rendered_pages"] = len(files)
                    document["pdf_sha256"] = file_hash(pdf)
                    document["rendered_page_sha256"] = {
                        file.name: file_hash(file) for file in files
                    }
                    document["blank_page_candidates"] = blanks
                    document["sparse_page_candidates"] = sparse
                    color = contact_dir / f"{role}-contact.png"
                    gray = contact_dir / f"{role}-contact-gray.png"
                    contact = build_contact_sheet(render_root / role, color, gray)
                    document["contact_sheet"] = {
                        "pages": contact["pages"],
                        "color": color.relative_to(build_dir).as_posix(),
                        "grayscale": gray.relative_to(build_dir).as_posix(),
                    }
                    document["contact_sheet_sha256"] = {
                        "color": file_hash(color),
                        "grayscale": file_hash(gray),
                    }
                    extracted = extract_text(pdftotext, pdf, build_dir)
                    if extracted is None:
                        all_layout_errors.append(f"{role}: text extraction failed")
                    else:
                        document["extracted_characters"] = len(extracted)
                        document["extracted_text_sha256"] = file_hash(build_dir / f"{role}.extracted.txt")
                        compact = re.sub(r"\s+", "", extracted)
                        expected_title = re.sub(r"\s+", "", manifest["lesson"]["short_title"])
                        if expected_title not in compact:
                            all_parity_errors.append(f"{role}: expected short title missing from extracted PDF text")
                        for item in ordered_questions(manifest):
                            if item["id"] not in compact:
                                all_parity_errors.append(
                                    f"{role}: question ID {item['id']} missing from extracted PDF text"
                                )
                        if role == "student":
                            for pattern in LEAK_PATTERNS:
                                if pattern in extracted:
                                    all_parity_errors.append(f"student: possible answer leakage pattern {pattern!r}")
                except Exception as exc:
                    all_layout_errors.append(f"{role}: {exc}")
            report["documents"][role] = document

        if all_toolchain_errors:
            report["errors"].extend(all_toolchain_errors)
            report["errors"].extend(all_parity_errors)
            report["errors"].extend(all_layout_errors)
            report["status"] = "TOOLCHAIN_FAIL"
        elif all_parity_errors:
            report["errors"].extend(all_parity_errors)
            report["errors"].extend(all_layout_errors)
            report["status"] = "PARITY_FAIL"
        elif all_layout_errors:
            report["errors"].extend(all_layout_errors)
            report["status"] = "LAYOUT_FAIL"
        else:
            report["status"] = "AUTOMATED_PASSED_NEEDS_VISUAL"
            report["visual_qa"] = {
                "status": "required",
                "instructions": "Inspect every full-resolution student and teacher page plus both contact sheets.",
            }

        checksums_path = build_dir / "checksums.json"
        checksums = json.loads(checksums_path.read_text(encoding="utf-8")) if checksums_path.exists() else {}
        for name in ("student.pdf", "teacher.pdf"):
            path = build_dir / name
            if path.exists():
                checksums[name] = file_hash(path)
        checksums["rendered_page_sha256"] = {
            role: report["documents"].get(role, {}).get("rendered_page_sha256", {})
            for role in ("student", "teacher")
        }
        checksums["contact_sheet_sha256"] = {
            role: report["documents"].get(role, {}).get("contact_sheet_sha256", {})
            for role in ("student", "teacher")
        }
        checksums["toolchain"] = report.get("toolchain")
        checksums_path.write_text(json.dumps(checksums, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        if not report["errors"]:
            report["errors"].append(str(exc))
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "AUTOMATED_PASSED_NEEDS_VISUAL" else 1


if __name__ == "__main__":
    sys.exit(main())
