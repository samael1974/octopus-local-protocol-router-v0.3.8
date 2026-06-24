"""Test del motore di estrazione keyword."""

from keyword_engine import extract_keywords


def test_estrae_accesso_agli_atti():
    hits = extract_keywords("Si trasmette richiesta di accesso agli atti.")
    assert hits, "Almeno un hit atteso per 'accesso agli atti'"
    keywords = {h.keyword for h in hits}
    assert "accesso agli atti" in keywords


def test_estrae_dimissione_protetta():
    hits = extract_keywords("Comunicazione di dimissione protetta per paziente in carico.")
    keywords = {h.keyword for h in hits}
    assert "dimissione protetta" in keywords


def test_alias_sinonimo_riconosciuto():
    # 'protocollazione atti' e' sinonimo di 'protocollo aziendale'
    hits = extract_keywords("Effettuata la protocollazione atti del 5 giugno.")
    # almeno un hit relativo ad Affari Generali (anche via sinonimo)
    nomi = {h.struttura_nome for h in hits}
    assert any("Affari Generali" in n for n in nomi)


def test_testo_vuoto():
    assert extract_keywords("") == []
    assert extract_keywords("   ") == []
