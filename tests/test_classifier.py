"""Test end-to-end del classificatore: casi della spec sez. 14."""

from classifier import classify


def test_accesso_atti_va_a_i9():
    r = classify("Si trasmette richiesta di accesso agli atti relativa a documentazione protocollata.")
    assert r["ufficio_suggerito"] and r["ufficio_suggerito"].startswith("I.9 -")
    assert r["score"] >= 50


def test_dimissione_protetta_va_a_viii6():
    r = classify("Richiesta attivazione assistenza domiciliare dopo dimissione protetta.")
    assert r["ufficio_suggerito"] and r["ufficio_suggerito"].startswith("VIII.6 -")


def test_farmaci_piano_terapeutico_va_a_ii10():
    r = classify("Richiesta farmaci con piano terapeutico per paziente cronico.")
    assert r["ufficio_suggerito"] and r["ufficio_suggerito"].startswith("II.10 -")


def test_output_completo():
    r = classify("Richiesta di accesso agli atti.")
    for key in ("ufficio_suggerito", "score", "priorita", "criticita",
                "motivazione", "fonti", "keyword_rilevanti", "alternative", "co_routing"):
        assert key in r, f"Chiave mancante: {key}"


def test_testo_vuoto_non_crasha():
    r = classify("")
    assert r["score"] == 0
    assert r["ufficio_suggerito"] is None or r["ufficio_suggerito"] == ""
