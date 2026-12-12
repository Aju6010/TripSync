"""Local static security & code-quality scanner for TripSync."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCAN_DIRS = ["backend/app", "frontend", "mobile/src"]
SKIP_SUFFIXES = {".pyc", ".db", ".sqlite3", ".png", ".jpg", ".pptx"}

RULES = [
    ("SEC-001", "HIGH", "Hardcoded OpenAI/Anthropic/AWS secret pattern", re.compile(r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})")),
    ("SEC-002", "HIGH", "Dangerous dynamic code execution (eval/exec)", re.compile(r"\b(eval|exec)\s*\(")),
    ("SEC-003", "HIGH", "Shell=True subprocess execution", re.compile(r"shell\s*=\s*True")),
    ("SEC-004", "MEDIUM", "Unsafe HTML injection sink", re.compile(r"dangerouslySetInnerHTML")),
    ("SEC-005", "MEDIUM", "Insecure pickle deserialization", re.compile(r"\bpickle\.loads?\s*\(")),
]


def scan() -> dict:
    findings = []
    files_scanned = 0
    for rel_dir in SCAN_DIRS:
        base = ROOT / rel_dir
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or path.suffix.lower() in SKIP_SUFFIXES:
                continue
            files_scanned += 1
            try:
                text = path.read_text(encoding="utf-8")
            except Exception:
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                for rule_id, severity, desc, pattern in RULES:
                    if pattern.search(line):
                        findings.append(
                            {
                                "rule_id": rule_id,
                                "severity": severity,
                                "description": desc,
                                "file": path.relative_to(ROOT).as_posix(),
                                "line": idx,
                            }
                        )
    return {
        "scanner": "tripsync-local-sast",
        "files_scanned": files_scanned,
        "findings_count": len(findings),
        "high_severity_count": sum(1 for f in findings if f["severity"] == "HIGH"),
        "findings": findings,
        "status": "PASS" if not any(f["severity"] == "HIGH" for f in findings) else "FAIL",
    }


if __name__ == "__main__":
    report = scan()
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["status"] == "PASS" else 1)
