#!/usr/bin/env python3
"""Record a completed full-page visual review and mark a build PASSED."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path


def page_files(build_dir: Path, role: str) -> list[Path]:
    return sorted((build_dir / "render" / role).glob("page-*.png"))


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def integrity_errors(build_dir: Path, report: dict) -> list[str]:
    errors: list[str] = []
    checksums_path = build_dir / "checksums.json"
    if not checksums_path.exists():
        return ["checksums.json is missing"]
    checksums = json.loads(checksums_path.read_text(encoding="utf-8"))
    for name in (
        "lesson.manifest.json", "student.tex", "teacher.tex", "stemhandout.sty",
        "toolchain-lock.json", "evidence.json", "student.pdf", "teacher.pdf",
    ):
        path = build_dir / name
        expected = checksums.get(name)
        if not path.exists() or not isinstance(expected, str) or file_hash(path) != expected:
            errors.append(f"artifact changed or missing after automated QA: {name}")
    for role in ("student", "teacher"):
        document = report.get("documents", {}).get(role, {})
        pages = page_files(build_dir, role)
        expected_pages = document.get("pages")
        expected_hashes = document.get("rendered_page_sha256", {})
        if len(pages) != expected_pages or set(path.name for path in pages) != set(expected_hashes):
            errors.append(f"{role}: rendered page set no longer matches automated QA")
        else:
            for path in pages:
                if file_hash(path) != expected_hashes[path.name]:
                    errors.append(f"{role}: rendered page changed: {path.name}")
        contact_hashes = document.get("contact_sheet_sha256", {})
        for kind, suffix in (("color", "contact.png"), ("grayscale", "contact-gray.png")):
            path = build_dir / "render" / "contact-sheets" / f"{role}-{suffix}"
            if not path.exists() or file_hash(path) != contact_hashes.get(kind):
                errors.append(f"{role}: {kind} contact sheet changed or missing")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_dir", type=Path)
    parser.add_argument("--student", required=True, help="Use 'all' only after inspecting every student page")
    parser.add_argument("--teacher", required=True, help="Use 'all' only after inspecting every teacher page")
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--notes", default="All pages inspected at full resolution; no visible defects found.")
    parser.add_argument("--fail", action="store_true", help="Record visible defects and set LAYOUT_FAIL")
    args = parser.parse_args()
    build_dir = args.build_dir.resolve()
    report_path = build_dir / "qa-report.json"
    if not report_path.exists():
        print("qa-report.json not found", file=sys.stderr)
        return 1
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("status") != "AUTOMATED_PASSED_NEEDS_VISUAL":
        print(f"Cannot mark visual QA from status {report.get('status')!r}", file=sys.stderr)
        return 1
    stale_errors = integrity_errors(build_dir, report)
    if stale_errors:
        report["status"] = "QA_BLOCKED"
        report["errors"] = report.get("errors", []) + stale_errors
        report["visual_qa"] = {
            "status": "stale-artifacts",
            "notes": "Rebuild and inspect all pages again; artifacts changed after automated QA.",
        }
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n".join(stale_errors), file=sys.stderr)
        return 1
    student_pages = page_files(build_dir, "student")
    teacher_pages = page_files(build_dir, "teacher")
    if not student_pages or not teacher_pages:
        print("Rendered pages are missing", file=sys.stderr)
        return 1
    if args.fail:
        report["status"] = "LAYOUT_FAIL"
        report["visual_qa"] = {
            "status": "failed",
            "reviewer": args.reviewer,
            "reviewed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "student_pages": len(student_pages),
            "teacher_pages": len(teacher_pages),
            "notes": args.notes,
        }
        report["errors"] = report.get("errors", []) + [f"Visual review failed: {args.notes}"]
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Visual defects recorded; status set to LAYOUT_FAIL", file=sys.stderr)
        return 1
    if args.student.lower() != "all" or args.teacher.lower() != "all":
        report["status"] = "QA_BLOCKED"
        report["visual_qa"] = {"status": "incomplete", "notes": args.notes}
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Every page must be reviewed; status set to QA_BLOCKED", file=sys.stderr)
        return 1
    report["status"] = "PASSED"
    report["visual_qa"] = {
        "status": "passed",
        "reviewer": args.reviewer,
        "reviewed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "student_pages": len(student_pages),
        "teacher_pages": len(teacher_pages),
        "notes": args.notes,
        "verified_artifact_sha256": {
            "student_pdf": file_hash(build_dir / "student.pdf"),
            "teacher_pdf": file_hash(build_dir / "teacher.pdf"),
            "student_tex": file_hash(build_dir / "student.tex"),
            "teacher_tex": file_hash(build_dir / "teacher.tex"),
        },
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["visual_qa"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
