"""Stress test v0.3 — verifica efficacia (accuratezza routing) ed efficienza
(tempi) della versione revisionata.

Copre:
- le NUOVE keyword v0.3 (Provveditorato vending/noleggio, Ufficio Legale
  contenzioso, Sistemi Informativi utenze, Qualità accreditamento, Cure
  Primarie MMG/PLS);
- la libreria PII dormiente (utils): rilevazione, anonimizzazione e classificabilità
  del testo anonimizzato;
- scenari complessi multi-perimetro (co-routing);
- benchmark: tempo medio di classificazione su testi realistici.

Lancio:
    python tests/stress_test_v03.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from classifier import classify
from utils import anonymize_text, scan_pii

CASES: list[dict] = [
    # ---------- Nuove keyword v0.3 ----------
    {
        "name": "Legale - decreto ingiuntivo",
        "text": ("Notifica di decreto ingiuntivo per mancato pagamento fattura "
                 "fornitore. Termine per opposizione 40 giorni."),
        "expect_contains": "Legale",
    },
    {
        "name": "Legale - ricorso TAR",
        "text": ("Si trasmette ricorso al TAR Veneto avverso aggiudicazione "
                 "gara. Richiesta costituzione in giudizio urgente."),
        "expect_contains": "Legale",
    },
    {
        "name": "Sistemi Informativi - reset password",
        "text": ("Richiesta reset password e riattivazione credenziali di "
                 "accesso al gestionale per operatore del distretto."),
        "expect_contains": "Sistemi Informativi",
    },
    {
        "name": "Sistemi Informativi - firma digitale",
        "text": ("Rinnovo firma digitale e smart card in scadenza per i "
                 "dirigenti della direzione medica."),
        "expect_contains": "Sistemi Informativi",
    },
    {
        "name": "Qualita - certificazione ISO",
        "text": ("Pianificazione audit interno per il mantenimento della "
                 "certificazione ISO 9001 del laboratorio analisi. Gestione "
                 "non conformita rilevate."),
        "expect_contains": "Qualit",
    },
    {
        "name": "Cure Primarie - zona carente",
        "text": ("Pubblicazione ambito carente per incarico provvisorio MMG "
                 "nel distretto 3. Aggiornamento elenco medici convenzionati."),
        "expect_contains": "Cure Primarie",
    },
    {
        "name": "Cure Primarie - cambio medico",
        "text": ("Istanza di scelta e revoca del medico di famiglia per "
                 "trasferimento di residenza nel distretto 1."),
        "expect_contains": "Cure Primarie",
    },
    {
        "name": "Provveditorato - cancelleria",
        "text": ("Richiesta urgente di toner e carta per stampanti per "
                 "l'ufficio: fabbisogno cancelleria primo semestre."),
        "expect_contains": "Provveditorato",
    },
    {
        "name": "Provveditorato - sollecito fornitore",
        "text": ("Sollecito al fornitore per mancata consegna ordine di "
                 "acquisto n. 4512: il DDT risulta emesso ma la merce non "
                 "è arrivata al magazzino."),
        "expect_contains": "Provveditorato",
    },
    # ---------- Casi multi-perimetro (co-routing atteso) ----------
    {
        "name": "Multi: risarcimento + risk management",
        "text": ("Richiesta risarcimento danni per presunto errore sanitario "
                 "in sala operatoria. Si chiede apertura sinistro e "
                 "valutazione dell'evento avverso."),
        "expect_contains": "Legale",
        "expect_co_routing": True,
    },
    {
        "name": "Multi: accesso atti + trasparenza",
        "text": ("Istanza di accesso civico generalizzato FOIA su atti di "
                 "gara e richiesta di accesso agli atti del fascicolo."),
        "expect_contains": None,  # accettiamo Protocollo/AAGG o Trasparenza top-1
        "expect_co_routing": True,
    },
    # ---------- Robustezza ----------
    {
        "name": "Refuso: 'acceso agli ati' (fuzzy)",
        "text": "Richiesta di acceso agli ati relativa a delibera 2024.",
        "expect_contains": None,
    },
    {
        "name": "Maiuscole/accenti misti",
        "text": "RICHIESTA ATTIVAZIONE ASSISTENZA DOMICILIARE DOPO DIMISSIONE PROTETTA",
        "expect_contains": "Centrale Operativa",
    },
    {
        "name": "Trattini tipografici (en-dash)",
        "text": "Certificazione medico–legale per idoneità alla guida.",
        "expect_contains": "Medicina Legale",
    },
]

GDPR_CASES: list[dict] = [
    {
        "name": "GDPR: CF + nome → PII rilevate, anonimizzato resta classificabile",
        "text": ("Il Sig. Mario Rossi, CF RSSMRA80A01H501U, chiede accesso agli "
                 "atti del protocollo aziendale. Tel 3331234567."),
        "expect_routing_after_anon": "Affari Generali",
    },
    {
        "name": "GDPR: testo istituzionale pulito → nessun falso positivo",
        "text": ("La Direzione Generale trasmette alla UOC Affari Generali la "
                 "delibera del Dipartimento di Prevenzione."),
        "expect_clean": True,
    },
]


def run_case(case: dict) -> dict:
    res = classify(case["text"])
    ufficio = res.get("ufficio_suggerito")
    score = res.get("score", 0)
    priorita = res.get("priorita", "?")
    ok = True
    expected = case.get("expect_contains")

    if expected:
        if expected.lower() in (ufficio or "").lower():
            detail = "TOP-1 OK"
        else:
            alts = res.get("co_routing", []) + res.get("alternative", [])
            found = any(expected.lower() in (a.get("ufficio") or "").lower() for a in alts)
            if found:
                detail = "trovato in co-routing/alternative"
            else:
                detail = f"ATTESO contenente '{expected}'"
                ok = False
    else:
        detail = "smistato" if ufficio else "no-suggest (conservativo)"

    if case.get("expect_co_routing"):
        n_co = len(res.get("co_routing", [])) + len(res.get("alternative", []))
        if n_co == 0:
            ok = False
            detail += " | ATTESO co-routing/alternative, GOT 0"
        else:
            detail += f" | co-routing/alt: {n_co}"

    return {"name": case["name"], "ufficio": ufficio or "—", "score": score,
            "priorita": priorita, "ok": ok, "detail": detail}


def run_gdpr_case(case: dict) -> dict:
    pii = scan_pii(case["text"])
    ok = True
    if case.get("expect_clean"):
        ok = not pii.has_pii
        detail = "nessuna PII (corretto)" if ok else f"FALSO POSITIVO: {pii.dettagli}"
        return {"name": case["name"], "ufficio": "—", "score": 0,
                "priorita": "—", "ok": ok, "detail": detail}

    if not pii.has_pii:
        return {"name": case["name"], "ufficio": "—", "score": 0, "priorita": "—",
                "ok": False, "detail": "PII NON rilevate (atteso blocco)"}

    anon = anonymize_text(case["text"])
    leaked = any(tok in anon for tok in ("RSSMRA80A01H501U", "Mario Rossi", "3331234567"))
    res = classify(anon)
    ufficio = res.get("ufficio_suggerito") or ""
    expected = case.get("expect_routing_after_anon", "")
    routed = expected.lower() in ufficio.lower()
    ok = (not leaked) and routed
    detail = f"PII rilevate e mascherate; routing post-anon: {ufficio[:40]}"
    if leaked:
        detail += " | LEAK PII NELL'ANONIMIZZATO"
    if not routed:
        detail += f" | ATTESO '{expected}'"
    return {"name": case["name"], "ufficio": ufficio or "—",
            "score": res.get("score", 0), "priorita": res.get("priorita", "?"),
            "ok": ok, "detail": detail}


def benchmark(n_iter: int = 30) -> dict:
    """Tempo medio di classificazione su un testo realistico (~600 char)."""
    sample = ("Oggetto: segnalazione guasto impianto elettrico padiglione B con "
              "interruzione del servizio ambulatoriale. Si richiede intervento "
              "di manutenzione urgente e verifica della sicurezza dei locali. "
              "In copia per conoscenza la direzione medica ospedaliera per le "
              "ricadute organizzative sull'attivita di reparto e il servizio "
              "prevenzione e protezione per i profili di sicurezza sul lavoro. "
              "Si segnala inoltre la necessita di aggiornare il registro delle "
              "manutenzioni e di informare il responsabile della struttura.")
    classify(sample)  # warm-up (popola cache alias)
    t0 = time.perf_counter()
    for _ in range(n_iter):
        classify(sample)
    dt = (time.perf_counter() - t0) / n_iter
    return {"avg_ms": dt * 1000, "n_iter": n_iter}


def main() -> int:
    print(f"Stress test v0.3 - {len(CASES)} casi routing + {len(GDPR_CASES)} casi libreria PII\n")
    results = [run_case(c) for c in CASES] + [run_gdpr_case(c) for c in GDPR_CASES]
    n_ok = 0
    for r in results:
        flag = "[OK ]" if r["ok"] else "[FAIL]"
        n_ok += r["ok"]
        print(f"{flag} {r['name']:<55} -> {r['ufficio'][:45]:<45} "
              f"score={r['score']:>3} prio={r['priorita']:<6} ({r['detail']})")

    bench = benchmark()
    print(f"\nBenchmark: {bench['avg_ms']:.1f} ms/classificazione "
          f"(media su {bench['n_iter']} iterazioni, KB ~770 alias)")

    tot = len(results)
    print(f"\nRisultato: {n_ok}/{tot} OK  ({100*n_ok/tot:.1f}%)")
    return 0 if n_ok == tot else 1


if __name__ == "__main__":
    raise SystemExit(main())
