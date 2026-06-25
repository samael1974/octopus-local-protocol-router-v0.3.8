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
    # Segnale archivistico forte: le parole meta da sole non bastano, ma
    # "conservazione digitale" deve restare prova valida per I.8.
    hits = extract_keywords("Richiesta di conservazione digitale e scarto d archivio.")
    nomi = {h.struttura_nome for h in hits}
    assert any("I.8 - Archivio" in n for n in nomi)


def test_testo_vuoto():
    assert extract_keywords("") == []
    assert extract_keywords("   ") == []
