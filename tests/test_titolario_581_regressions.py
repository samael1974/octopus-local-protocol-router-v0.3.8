"""Regressioni titolario 581/2026: meta-keyword, negazioni e VI.4."""

from classifier import classify


ALIENAZIONE_IMMOBILE = """Oggetto: Alienazione bene immobile aziendale - procedura di vendita patrimoniale

Buongiorno,
si trasmette una richiesta relativa alla possibile alienazione di un bene
immobile di proprieta aziendale.

La pratica riguarda la valutazione patrimoniale del bene, la predisposizione
della perizia di stima, la verifica della disponibilita alla vendita e
l'eventuale avvio di una procedura di evidenza pubblica finalizzata alla
cessione dell'immobile.

La richiesta riguarda la dismissione patrimoniale e la gestione degli
adempimenti amministrativi e tecnici connessi alla vendita del bene.
"""


def _surfaced_names(result):
    names = [result.get("ufficio_suggerito") or ""]
    names.extend(c.get("ufficio", "") for c in result.get("co_routing", []))
    names.extend(a.get("ufficio", "") for a in result.get("alternative", []))
    return " | ".join(names)


def test_alienazione_immobile_va_a_vi4():
    result = classify(ALIENAZIONE_IMMOBILE)

    assert (result["ufficio_suggerito"] or "").startswith("VI.4 - Alienazione")
    assert "alienazione_immobile_rule" in result["score_breakdown"]
    assert "I.8 - Archivio" not in _surfaced_names(result)
    assert "VII.2 - Manutenzione" not in _surfaced_names(result)


def test_meta_keyword_titolario_non_portano_a_archivio():
    result = classify(
        "Si chiede corretta classificazione nel Titolario e protocollazione "
        "della pratica relativa ad alienazione, vendita, cessione e "
        "dismissione patrimoniale di un bene immobile aziendale, con perizia "
        "di stima e procedura di evidenza pubblica."
    )

    assert (result["ufficio_suggerito"] or "").startswith("VI.4 - Alienazione")
    assert "I.8 - Archivio" not in _surfaced_names(result)


def test_negazione_manutenzione_non_attiva_vii2():
    result = classify(
        "La pratica riguarda alienazione e vendita di immobile aziendale. "
        "Non riguarda manutenzione ordinaria o straordinaria, "
        "ristrutturazione, restauro o cambio di destinazione d'uso."
    )

    assert (result["ufficio_suggerito"] or "").startswith("VI.4 - Alienazione")
    assert "VII.2 - Manutenzione" not in _surfaced_names(result)


def test_multidisciplinare_emerge_co_routing_legale_e_tecnico():
    result = classify(
        "Oggetto: Reclamo, accesso agli atti e richiesta risarcitoria per "
        "guasto tecnico. Si trasmette reclamo con richiesta di accesso agli "
        "atti e richiesta risarcitoria per danni subiti a causa del "
        "malfunzionamento dell'impianto di climatizzazione presso area aperta "
        "al pubblico. Si chiede verifica tecnica presso la sede aziendale."
    )

    co_names = {c["ufficio"] for c in result.get("co_routing", [])}
    assert "Ufficio Legale" in co_names
    assert "UOC Servizi Tecnici e Patrimoniali" in co_names

