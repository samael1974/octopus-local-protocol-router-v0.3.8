"""Audit prudenziale del pacchetto distribuibile Octopus.

Uso:
    python tools/audit_distribution_package.py C:\\Percorso\\Octopus_USB

Il comando fallisce se nella cartella di destinazione sono presenti contenuti
operativi o locali che non devono essere distribuiti su chiavetta.
"""

from __future__ import annotations

import sys
from pathlib import Path


FORBIDDEN_DIR_NAMES = {
    ".git",
    ".venv",
    ".agents",
    ".codex",
    ".pytest_cache",
    ".pytest_tmp",
    "__pycache__",
    "data",
    "logs",
    "uploads",
    "dist",
    "build",
}

FORBIDDEN_FILE_SUFFIXES = {
    ".db",
    ".sqlite",
    ".sqlite3",
    ".log",
    ".zip",
}

FORBIDDEN_FILE_NAMES = {
    "octopus.db",
    "_wtest.tmp",
}

FORBIDDEN_NAME_FRAGMENTS = (
    ".bak_",
)


def _is_forbidden(path: Path, root: Path) -> str | None:
    rel_parts = path.relative_to(root).parts
    for part in rel_parts[:-1] if path.is_file() else rel_parts:
        if part.lower() in FORBIDDEN_DIR_NAMES:
            return f"cartella vietata: {part}"

    if path.is_file():
        name = path.name.lower()
        if name in FORBIDDEN_FILE_NAMES:
            return f"file operativo vietato: {path.name}"
        if path.suffix.lower() in FORBIDDEN_FILE_SUFFIXES:
            return f"estensione vietata: {path.suffix}"
        if any(fragment in name for fragment in FORBIDDEN_NAME_FRAGMENTS):
            return "backup locale non distribuibile"

    return None


def audit(target: Path) -> tuple[list[str], Path]:
    target = target.resolve()
    report_path = target / "PACKAGING_AUDIT.txt"
    findings: list[str] = []

    if not target.exists() or not target.is_dir():
        findings.append(f"Destinazione non valida: {target}")
    else:
        for path in sorted(target.rglob("*")):
            reason = _is_forbidden(path, target)
            if reason:
                findings.append(f"{path.relative_to(target)} :: {reason}")

    if findings:
        content = "ESITO: NON DISTRIBUIRE\n\n" + "\n".join(findings) + "\n"
    else:
        content = "ESITO: OK\nNessun file operativo vietato rilevato.\n"

    report_path.write_text(content, encoding="utf-8")
    return findings, report_path


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Uso: python tools/audit_distribution_package.py <cartella_pacchetto>")
        return 2

    findings, report_path = audit(Path(argv[1]))
    print(f"Audit scritto in: {report_path}")
    if findings:
        print("Pacchetto NON distribuibile: contenuti vietati rilevati.")
        return 1
    print("Pacchetto distribuibile: audit OK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
