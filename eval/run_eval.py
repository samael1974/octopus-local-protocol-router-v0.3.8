# -*- coding: utf-8 -*-
"""Eval set etichettato (HANDOFF 8.4): top-1 / top-3 accuracy.

Uso: python3 eval/run_eval.py   (dalla root del progetto)
- 'atteso' puo' contenere piu' uffici accettabili separati da '|'
  (competenze condivise / policy aperte).
- top-1: l'ufficio primario e' tra gli attesi.
- top-1+co: primario O un co-routing e' tra gli attesi (copre le competenze condivise).
- top-3: atteso tra primario, co-routing e alternative.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from classifier import classify  # noqa: E402


def norm(s: str) -> str:
    return " ".join(s.lower().replace("–", "-").split())


def main() -> int:
    path = Path(__file__).with_name("atti_etichettati.csv")
    rows = list(csv.DictReader(path.open(encoding="utf-8"), delimiter=";"))
    top1 = top1co = top3 = 0
    errors = []
    for row in rows:
        attesi = {norm(a) for a in row["atteso"].split("|")}
        r = classify(row["oggetto"])
        primary = norm(r.get("ufficio_suggerito") or "")
        co = [norm(c.get("ufficio", "")) for c in (r.get("co_routing") or [])]
        alts = [norm(a.get("ufficio", "")) for a in (r.get("alternative") or [])]
        ok1 = primary in attesi
        ok1co = ok1 or any(c in attesi for c in co)
        ok3 = ok1co or any(a in attesi for a in alts[:2])
        top1 += ok1; top1co += ok1co; top3 += ok3
        if not ok1co:
            errors.append((row["id"], r.get("ufficio_suggerito"), row["atteso"][:60]))
        print(f"{row['id']:4} {'OK ' if ok1 else ('co ' if ok1co else ('t3 ' if ok3 else 'KO '))}"
              f"{r.get('ufficio_suggerito')!s:48.48} s={r.get('score')}")
    n = len(rows)
    print(f"\ntop-1: {top1}/{n} ({100*top1/n:.0f}%) | top-1+co: {top1co}/{n} "
          f"({100*top1co/n:.0f}%) | top-3: {top3}/{n} ({100*top3/n:.0f}%)")
    if errors:
        print("Errori (ne' primario ne' co-routing):")
        for e in errors:
            print("  ", e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
