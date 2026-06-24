"""Test del motore priorita/criticita."""

from priority_engine import compute_priority


def test_diffida_e_alta():
    r = compute_priority("Diffida ad adempiere entro termini perentori, contenzioso in corso.")
    assert r.priorita == "Alta"
    assert r.criticita == "Alta"
    assert any("diffida" in w.lower() for w in r.parole_trovate)


def test_richiesta_informazioni_e_bassa():
    r = compute_priority("Richiesta informazioni sui servizi territoriali offerti.")
    assert r.priorita == "Bassa"


def test_accesso_agli_atti_e_media():
    r = compute_priority("Istanza di accesso agli atti per documenti deliberativi.")
    assert r.priorita == "Media"


def test_deadline_imminente_alza_priorita():
    r = compute_priority("Risposta richiesta entro 3 giorni.")
    assert r.priorita in ("Media", "Alta")


def test_priorita_base_alta_eleva():
    r = compute_priority("Nota di servizio interna.", ufficio_priorita_base="Alta - per scadenze legali")
    assert r.priorita == "Alta"


def test_priorita_base_non_abbassa():
    r = compute_priority("Diffida urgente per inadempimento.", ufficio_priorita_base="Bassa - profilo informativo")
    assert r.priorita == "Alta"
