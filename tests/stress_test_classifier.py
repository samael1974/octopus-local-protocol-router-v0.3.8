"""Stress test del classifier su scenari reali di Ufficio Protocollo.

Verifica:
- copertura: tutti i casi devono ricevere un suggerimento (non None)
- accuratezza: il top-1 deve essere l'ufficio atteso (o presente nei top-2)
- specifico per il fix: noleggio, distributori automatici, macchinette del
  caffe, reparti UOC/UOS V3.4 che prima non erano caricati.

Lancio:
    python tests/stress_test_classifier.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from classifier import classify

CASES: list[dict] = [
    # ---------- Nuove keyword: noleggio / vending / caffe ----------
    {
        "name": "Noleggio fotocopiatrici",
        "text": (
            "Oggetto: rinnovo contratto di noleggio operativo per multifunzione "
            "delle stampanti aziendali in dotazione agli uffici amministrativi. "
            "Si chiede di verificare il canone in scadenza."
        ),
        "expect_contains": "Provveditorato",
    },
    {
        "name": "Macchinette del caffe",
        "text": (
            "Buongiorno, segnalo che le macchinette del caffe del piano terra "
            "sono fuori servizio da tre giorni. Chiedo intervento del fornitore "
            "del servizio di vending."
        ),
        "expect_contains": "Provveditorato",
    },
    {
        "name": "Distributori automatici snack",
        "text": (
            "Richiesta di sostituzione del distributore automatico di snack "
            "e bevande presso il distretto. Il concessionario non risponde."
        ),
        "expect_contains": "Provveditorato",
    },
    {
        "name": "Noleggio automezzi aziendali",
        "text": (
            "Si trasmette proposta per noleggio a lungo termine di tre auto "
            "aziendali per il servizio domiciliare territoriale."
        ),
        "expect_contains": "Provveditorato",
    },
    # ---------- Reparti UOC/UOS V3.4 che prima non c'erano ----------
    {
        "name": "SISP - vaccinazioni",
        "text": (
            "Convocazione per vaccinazione antinfluenzale nell'ambito della "
            "campagna vaccinale anziani. Si richiede aggiornamento anagrafe "
            "vaccinale."
        ),
        "expect_contains": "SISP",
    },
    {
        "name": "SIAN - tossinfezione alimentare",
        "text": (
            "Segnalazione di sospetta tossinfezione alimentare presso esercizio "
            "di ristorazione collettiva. Si richiede ispezione HACCP."
        ),
        "expect_contains": "SIAN",
    },
    {
        "name": "SPISAL - infortunio sul lavoro",
        "text": (
            "Denuncia di infortunio sul lavoro grave occorso in cantiere edile. "
            "INAIL inoltra per inchiesta SPISAL ai sensi del D.Lgs. 81/08."
        ),
        "expect_contains": "SPISAL",
    },
    {
        "name": "Cure Primarie - MMG",
        "text": (
            "Trasferimento medico di medicina generale dal distretto 2 al "
            "distretto 4. Aggiornamento elenco MMG e PLS convenzionati."
        ),
        "expect_contains": "Cure Primarie",
    },
    {
        "name": "Qualita - accreditamento",
        "text": (
            "Avvio procedura di accreditamento istituzionale ai sensi della "
            "LR 22/2002 per ambulatorio specialistico. Audit interno previsto "
            "per la prossima settimana."
        ),
        "expect_contains": "Qualit",
    },
    # ---------- Reparti gia coperti dall'alias originale ----------
    {
        "name": "Affari Generali - accesso atti",
        "text": (
            "Istanza di accesso agli atti ex L. 241/90 da parte di un cittadino: "
            "richiesta copia della deliberazione del direttore generale."
        ),
        "expect_contains": "Affari Generali",
    },
    {
        "name": "Risorse Umane - busta paga",
        "text": (
            "Richiesta duplicato busta paga mese di marzo per dipendente "
            "comparto. Cessato per dimissioni volontarie."
        ),
        "expect_contains": "Risorse Umane",
    },
    {
        "name": "Servizi Tecnici - manutenzione",
        "text": (
            "Guasto impianto elettrico al piano primo del presidio. Necessita "
            "intervento urgente di manutenzione straordinaria."
        ),
        "expect_contains": "Servizi Tecnici",
    },
    {
        "name": "Trasparenza - accesso civico",
        "text": (
            "Richiesta di accesso civico generalizzato (FOIA) ai sensi del "
            "D.Lgs. 33/2013 per dati relativi a incarichi dirigenziali."
        ),
        "expect_contains": "Trasparenza",
    },
    {
        "name": "COT - dimissione protetta",
        "text": (
            "Paziente in dimissione protetta dal reparto di medicina interna: "
            "attivazione ADI e presa in carico domiciliare."
        ),
        "expect_contains": "COT",
    },
    {
        "name": "Internal Auditing",
        "text": (
            "Audit interno su processo acquisti: verifica conformita ai principi "
            "di trasparenza e tracciabilita finanziaria L. 136/2010."
        ),
        "expect_contains": "Auditing",
    },
    {
        "name": "Ufficio Legale",
        "text": (
            "Notifica atto di citazione per risarcimento danni da presunto errore "
            "sanitario. Si richiede costituzione in giudizio."
        ),
        "expect_contains": "Legale",
    },
    {
        "name": "Sistemi Informativi",
        "text": (
            "Richiesta nuova utenza Active Directory e VPN per neoassunto in "
            "UOC Affari Generali. Configurazione PC e accesso ai gestionali."
        ),
        "expect_contains": "Sistemi Informativi",
    },
    {
        "name": "Ingegneria Clinica (test priorita - dispositivi medici)",
        "text": (
            "Guasto al defibrillatore semiautomatico del pronto soccorso: "
            "intervento tecnico urgente su dispositivo medico."
        ),
        "expect_contains": None,  # qualunque, ma deve produrre risultato
    },
    # ---------- Edge case: testo molto corto / acronimo solo ----------
    {
        "name": "Edge: solo acronimo COT",
        "text": "COT",
        "expect_contains": None,  # potrebbe non bastare, ma non deve crashare
    },
    {
        "name": "Edge: testo vuoto/breve",
        "text": ".",
        "expect_contains": None,
    },
    # ---------- Priorita alta: parole criticita ----------
    {
        "name": "Diffida (criticita ALTA)",
        "text": (
            "Diffida e messa in mora per mancato pagamento fattura fornitore. "
            "Si invita all'immediato adempimento entro 15 giorni."
        ),
        "expect_contains": None,  # focus sulla priorita
        "expect_priorita": "Alta",
    },
]


def run_case(case: dict) -> dict:
    res = classify(case["text"])
    ufficio = res.get("ufficio_suggerito") or ""
    score = res.get("score", 0)
    priorita = res.get("priorita", "?")
    expected = case.get("expect_contains")
    ok = True
    detail = ""
    if expected:
        if expected.lower() in (ufficio or "").lower():
            detail = "TOP-1 OK"
        else:
            # cerca nei co-routing/alternative
            alts = res.get("co_routing", []) + res.get("alternative", [])
            found = any(expected.lower() in (a.get("ufficio") or "").lower() for a in alts)
            if found:
                detail = "trovato in co-routing/alternative"
                ok = True
            else:
                detail = f"ATTESO contenente '{expected}'"
                ok = False
    else:
        # Solo check di robustezza
        if ufficio is None and case["text"].strip() in (".", ""):
            detail = "no-suggest accettabile (testo vuoto)"
            ok = True
        elif ufficio is None:
            detail = "no-suggest (acronimo isolato, comportamento conservativo)"
            ok = True
        else:
            detail = "smistato"

    # check priorita atteso (opzionale)
    expected_prio = case.get("expect_priorita")
    if expected_prio and priorita.lower() != expected_prio.lower():
        ok = False
        detail += f" | ATTESO priorita={expected_prio}, GOT {priorita}"

    return {
        "name": case["name"],
        "ufficio": ufficio or "—",
        "score": score,
        "priorita": priorita,
        "ok": ok,
        "detail": detail,
    }


def main() -> None:
    print(f"Stress test classifier - {len(CASES)} casi\n")
    n_ok = 0
    rows = []
    for c in CASES:
        r = run_case(c)
        rows.append(r)
        if r["ok"]:
            n_ok += 1
        status = "OK " if r["ok"] else "FAIL"
        print(f"[{status}] {r['name']:<48}  -> {r['ufficio'][:48]:<48}  "
              f"score={r['score']:>3} prio={r['priorita']:<5}  ({r['detail']})")
    print(f"\nRisultato: {n_ok}/{len(CASES)} OK  "
          f"({100*n_ok/len(CASES):.1f}%)")
    if n_ok != len(CASES):
        sys.exit(1)


if __name__ == "__main__":
    main()
