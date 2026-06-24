"""Test del knowledge loader: parsing + caricamento DB."""

from knowledge_loader import knowledge_status, parse_alias_keyword, parse_atto_aziendale
from utils import project_path


def test_parse_atto_estrae_strutture():
    path = project_path("knowledge/AttoAziendale_ULSS9_database_grezzo_V3_4.md")
    strutture = parse_atto_aziendale(path)
    assert len(strutture) >= 50, "Atto Aziendale deve contenere almeno 50 strutture"
    denominazioni = {s.denominazione for s in strutture}
    assert any("Affari Generali" in d for d in denominazioni)
    assert any("COT" in d or "Centrale Operativa Territoriale" in d for d in denominazioni)


def test_parse_alias_estrae_keyword():
    path = project_path("knowledge/ALIAS_KEYWORD_SEMANTICO.md")
    aliases = parse_alias_keyword(path)
    assert len(aliases) >= 500, "Alias keyword devono essere >= 500"
    # 'accesso agli atti' deve essere presente almeno una volta
    keywords = {a.keyword for a in aliases}
    assert "accesso agli atti" in keywords
    # 'dimissione protetta' deve essere associata a COT
    cot = [a for a in aliases if "COT" in a.struttura_nome or "Centrale Operativa" in a.struttura_nome]
    assert any("dimissione protetta" in a.keyword for a in cot)


def test_knowledge_caricata_in_db():
    status = knowledge_status()
    # 56 record nell'Atto V3.4, 49 univoci dopo dedup (7 doppioni unificati)
    assert status["strutture"] >= 45
    assert status["aliases"] >= 500
