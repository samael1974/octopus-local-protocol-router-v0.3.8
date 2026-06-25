"""Anonimizza dataset stress test derivati da email.

Lo script e' prudente: crea sempre una copia .bak prima di modificare un JSON
e salva un report di audit. Non prova a conservare dati personali reali.

Uso:
    python tools/anonymize_mail_stress_tests.py
    python tools/anonymize_mail_stress_tests.py path/to/file.json
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGETS = [
    ROOT / "data/stress_tests/octopus_incoming_mail_stress_tests_batch02_2026.json",
    ROOT / "data/stress_tests/octopus_real_inbox_derived_anonymized_2026.json",
    ROOT / "data/stress_tests/results/octopus_incoming_mail_stress_tests_batch02_2026_results.json",
    ROOT / "data/stress_tests/results/octopus_real_inbox_derived_anonymized_2026_results.json",
]

REDACTIONS: list[tuple[str, re.Pattern[str], str]] = [
    ("email", re.compile(r"\b[\w.\-+]+@[\w.\-]+\.[A-Za-z]{2,}\b"), "[EMAIL_OSCURATA]"),
    ("codice_fiscale", re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b"), "[CF_OSCURATO]"),
    ("telefono", re.compile(r"(?<!\d)(?:\+39\s*)?(?:0\d{1,3}|3\d{2})[\s./-]?\d{5,8}(?!\d)"), "[TELEFONO_OSCURATO]"),
    ("matricola", re.compile(r"\bmatr(?:icola)?\.?\s*\d{3,8}\b", re.IGNORECASE), "matricola [MATRICOLA_OSCURATA]"),
    ("protocollo_numero", re.compile(r"\b(?:prot\.?|protocollo)\s*(?:n\.?|num\.?)?\s*\d{3,12}\b", re.IGNORECASE), "protocollo [NUMERO_OSCURATO]"),
    ("data_nascita", re.compile(r"\b(?:nato|nata|nascita)\s+(?:il\s+)?\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b", re.IGNORECASE), "nascita [DATA_OSCURATA]"),
    ("data_generica", re.compile(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b"), "[DATA_OSCURATA]"),
]

STRING_FIELDS_TO_REDACT = {
    "oggetto",
    "corpo",
    "input_text",
    "actual_docsuite_subject",
    "suggested_docsuite_subject",
    "original_subject",
    "expected_note",
    "reason",
}


def _redact_text(value: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    out = value
    for label, pattern, repl in REDACTIONS:
        out, n = pattern.subn(repl, out)
        if n:
            counts[label] = counts.get(label, 0) + n
    return out, counts


def _merge_counts(target: dict[str, int], source: dict[str, int]) -> None:
    for key, value in source.items():
        target[key] = target.get(key, 0) + value


def _redact_obj(obj: Any, *, key: str | None = None) -> tuple[Any, dict[str, int]]:
    counts: dict[str, int] = {}
    if isinstance(obj, dict):
        new = {}
        for child_key, child_value in obj.items():
            redacted, child_counts = _redact_obj(child_value, key=child_key)
            new[child_key] = redacted
            _merge_counts(counts, child_counts)
        return new, counts
    if isinstance(obj, list):
        new_items = []
        for item in obj:
            redacted, child_counts = _redact_obj(item, key=key)
            new_items.append(redacted)
            _merge_counts(counts, child_counts)
        return new_items, counts
    if isinstance(obj, str) and (key in STRING_FIELDS_TO_REDACT or "@" in obj or re.search(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}", obj)):
        return _redact_text(obj)
    return obj, counts


def anonymize_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    redacted, counts = _redact_obj(data)
    changed = redacted != data
    backup = None
    if changed:
        backup = path.with_suffix(path.suffix + f".bak_{datetime.now():%Y%m%d_%H%M%S}")
        shutil.copy2(path, backup)
        path.write_text(json.dumps(redacted, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "path": str(path),
        "changed": changed,
        "backup": str(backup) if backup else None,
        "redactions": counts,
    }


def main(argv: list[str] | None = None) -> dict[str, Any]:
    import sys

    args = argv if argv is not None else sys.argv[1:]
    targets = [Path(arg).resolve() for arg in args] if args else DEFAULT_TARGETS
    report = {
        "executed_at": datetime.now().isoformat(timespec="seconds"),
        "targets": [],
    }
    for path in targets:
        if path.exists() and path.suffix.lower() == ".json":
            report["targets"].append(anonymize_json(path))
    audit_dir = ROOT / "data/stress_tests/privacy_audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    audit_path = audit_dir / f"mail_stress_anonymization_{datetime.now():%Y%m%d_%H%M%S}.json"
    audit_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    report["audit_path"] = str(audit_path)
    return report


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
