"""build_knowledge_md.py

Genera i due file knowledge in formato markdown attesi dai parser di Octopus:
  - knowledge/AttoAziendale_ULSS9_V3.4.md   (tabella unica a 12 colonne)
  - knowledge/ALIAS_KEYWORD_SEMANTICO.md    (sezioni STRUTTURA / Keyword)

Sorgenti (locali, non versionati):
  - AttoAziendale_ULSS9_database_grezzo.V3.4.xlsx  (56 strutture)
  - ALIAS_KEYWORD.xlsx                              (753 keyword)

Trasformazioni applicate:
  1. Normalizzazione denominazioni: i nomi delle strutture nel file alias
     vengono riconciliati con quelli dell'Atto V3.4 (es. en-dash -> parentesi)
     per garantire il match esatto nel knowledge_loader.
  2. Aggiunta keyword mancanti per le 7 strutture dell'Atto non coperte da
     alias (Cure Primarie, SIAN, SISP, SPISAL, Sociale, Qualita,
     Servizio Prevenzione e Protezione duplicato).
  3. Aggiunta blocco "logistica quotidiana e servizi economali" alla UOC
     Provveditorato, Economato e Gestione della Logistica con keyword per
     noleggio attrezzature, distributori automatici, macchinette del caffe,
     vending, fotocopiatrici a noleggio, automezzi, lavanderia, pulizie,
     ristorazione esternalizzata e sinonimi.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Sorgenti
# ---------------------------------------------------------------------------

ATTO_XLSX_DEFAULT = (
    r"D:\0 FEDERICO\MEGA\MEGA SINC\USSL 9 SCALIGERA\UFFICIO PROTOCOLLO"
    r"\GPT OCTOPUS\AttoAziendale_ULSS9_database_grezzo.V3.4.xlsx"
)
ALIAS_XLSX_DEFAULT = (
    r"D:\0 FEDERICO\MEGA\MEGA SINC\USSL 9 SCALIGERA\UFFICIO PROTOCOLLO"
    r"\GPT OCTOPUS\ALIAS_KEYWORD.xlsx"
)
KNOWLEDGE_DIR_DEFAULT = Path(__file__).resolve().parent.parent / "knowledge"


# ---------------------------------------------------------------------------
# Riconciliazione nomi alias -> denominazioni Atto
# ---------------------------------------------------------------------------

ALIAS_NAME_MAP: dict[str, str] = {
    # En-dash -> dash normale
    "UOC Cure Primarie (Distretti 1–4)": "UOC Cure Primarie (Distretti 1-4)",
    # Forma estesa con en-dash -> forma abbreviata con parentesi dell'Atto
    "UOC SIAN – Servizio Igiene degli Alimenti e della Nutrizione":
        "UOC SIAN (Igiene degli Alimenti e Nutrizione)",
    "UOC SISP – Servizio Igiene e Sanità Pubblica":
        "UOC SISP (Servizio Igiene e Sanità Pubblica)",
    "UOC SPISAL – Servizio Prevenzione, Igiene e Sicurezza negli Ambienti di Lavoro":
        "UOC SPISAL",
    "UOC Sociale": "UOC Sociale (in staff ai Servizi Socio Sanitari)",
}


# ---------------------------------------------------------------------------
# Keyword aggiuntive (strutture mancanti + Provveditorato logistica/economato)
# ---------------------------------------------------------------------------

ADDITIONAL_ALIASES: list[dict] = [
    # -------------------------------------------------------------------
    # UOC Provveditorato — logistica quotidiana, economato, vending
    # -------------------------------------------------------------------
    {
        "struttura": "UOC Provveditorato, Economato e Gestione della Logistica",
        "keyword": "distributori automatici",
        "sinonimi": (
            "distributore automatico; macchinette caffe; macchinette del caffe; "
            "vending; vending machine; vending machines; erogatori bevande; "
            "erogatori snack; distributore snack; distributore bevande; "
            "macchina caffe in comodato; coffee machine; macchine bevande calde"
        ),
        "contesto": (
            "Affidamento/concessione spazi e servizi di vending: bevande calde, "
            "fredde, snack, acqua; contratti con concessionario; canoni concessori. "
            "(rif. cap. 9 - Servizi tecnico-amministrativi; verificare quote "
            "concessorie con UOC Contabilita e Bilancio)"
        ),
    },
    {
        "struttura": "UOC Provveditorato, Economato e Gestione della Logistica",
        "keyword": "noleggio attrezzature",
        "sinonimi": (
            "noleggio; noleggio operativo; noleggio strumentale; "
            "noleggio fotocopiatrici; noleggio multifunzione; noleggio stampanti; "
            "noleggio attrezzature ufficio; leasing operativo; leasing attrezzature; "
            "service contract; canone noleggio; rinnovo noleggio; rental; "
            "noleggio automezzi; noleggio veicoli; noleggio auto aziendali; "
            "noleggio carrelli; noleggio frigoriferi; noleggio defibrillatori"
        ),
        "contesto": (
            "Contratti di noleggio operativo per beni strumentali (stampanti, "
            "multifunzione, automezzi, attrezzature). Coordinamento con UOC "
            "Sistemi Informativi per ICT e Ingegneria Clinica per dispositivi "
            "medici. (rif. cap. 9)"
        ),
    },
    {
        "struttura": "UOC Provveditorato, Economato e Gestione della Logistica",
        "keyword": "servizi esternalizzati",
        "sinonimi": (
            "appalto pulizie; servizio pulizie; ditta pulizie; impresa di pulizia; "
            "lavanderia; servizio lavanderia; lavanolo; ristorazione collettiva; "
            "ristorazione esternalizzata; mensa; vitto degenti; servizio mensa; "
            "servizio bar; portierato; vigilanza; servizio vigilanza; "
            "sorveglianza armata; smaltimento rifiuti speciali; raccolta rifiuti; "
            "trasporto pazienti; servizio trasporti"
        ),
        "contesto": (
            "Gare e contratti per servizi alberghieri/non clinici esternalizzati. "
            "Tie-breaker: per rifiuti sanitari coinvolgere SISP/SPISAL; per "
            "trasporto pazienti raccordo con Direzione Sanitaria. (rif. cap. 9)"
        ),
    },
    {
        "struttura": "UOC Provveditorato, Economato e Gestione della Logistica",
        "keyword": "economato e cassa",
        "sinonimi": (
            "economato; cassa economale; fondo economale; piccole spese; "
            "anticipazioni; rimborso spese; cancelleria; materiale di consumo; "
            "toner; carta; modulistica; timbri; chiavi; targhe; abbigliamento "
            "da lavoro; DPI economali; armadi e arredi"
        ),
        "contesto": (
            "Forniture economali e gestione del fondo cassa. (rif. cap. 9)"
        ),
    },
    {
        "struttura": "UOC Provveditorato, Economato e Gestione della Logistica",
        "keyword": "concessione spazi",
        "sinonimi": (
            "concessione locali; comodato d'uso; affidamento spazi; spazi commerciali "
            "interni; edicola; bar interno; tabaccheria; sportello bancomat; "
            "ATM; bancomat interno; postazione ricarica; colonnina ricarica"
        ),
        "contesto": (
            "Concessione di spazi a terzi per servizi accessori interni alle sedi "
            "aziendali. Co-routing tipico con UOC Servizi Tecnici per allacci. "
            "(rif. cap. 9)"
        ),
    },
    # -------------------------------------------------------------------
    # UOC Cure Primarie (Distretti 1-4) — non coperta dagli alias
    # -------------------------------------------------------------------
    {
        "struttura": "UOC Cure Primarie (Distretti 1-4)",
        "keyword": "medicina generale",
        "sinonimi": (
            "MMG; medico di medicina generale; medico di base; medico di famiglia; "
            "PLS; pediatra di libera scelta; medicina di gruppo; AFT; UCCP; "
            "case della comunita; casa di comunita; medico di assistenza primaria"
        ),
        "contesto": (
            "Coordinamento dei medici convenzionati di assistenza primaria. "
            "(rif. cap. 7 - Distretti e Cure Primarie)"
        ),
    },
    {
        "struttura": "UOC Cure Primarie (Distretti 1-4)",
        "keyword": "assistenza distrettuale",
        "sinonimi": (
            "distretto sanitario; distretto sociosanitario; "
            "distretto 1; distretto 2; distretto 3; distretto 4; "
            "punto sanita; punto prelievi; ambulatorio territoriale; "
            "specialistica ambulatoriale; ADP; assistenza domiciliare programmata; "
            "assistenza territoriale"
        ),
        "contesto": (
            "Programmazione e governo dell'offerta territoriale nei quattro "
            "distretti. (rif. cap. 7)"
        ),
    },
    # -------------------------------------------------------------------
    # UOC SIAN (Igiene Alimenti e Nutrizione)
    # -------------------------------------------------------------------
    {
        "struttura": "UOC SIAN (Igiene degli Alimenti e Nutrizione)",
        "keyword": "igiene degli alimenti",
        "sinonimi": (
            "SIAN; sicurezza alimentare; HACCP; controllo alimenti; "
            "etichettatura alimenti; tossinfezione alimentare; allerta alimentare; "
            "ispezione esercizi alimentari; SCIA alimentare; OSA; "
            "operatore settore alimentare; campionamento alimenti"
        ),
        "contesto": (
            "Vigilanza igienico-sanitaria sugli alimenti destinati al consumo "
            "umano. (rif. cap. 6 - Dipartimento di Prevenzione)"
        ),
    },
    {
        "struttura": "UOC SIAN (Igiene degli Alimenti e Nutrizione)",
        "keyword": "nutrizione",
        "sinonimi": (
            "consulenza nutrizionale; menu mense scolastiche; tabelle dietetiche; "
            "diete speciali; allergeni; intolleranze alimentari; "
            "sorveglianza nutrizionale; educazione alimentare; obesita infantile"
        ),
        "contesto": (
            "Promozione di sani stili alimentari e validazione tabelle dietetiche "
            "delle mense collettive. (rif. cap. 6)"
        ),
    },
    # -------------------------------------------------------------------
    # UOC SISP (Servizio Igiene e Sanita Pubblica)
    # -------------------------------------------------------------------
    {
        "struttura": "UOC SISP (Servizio Igiene e Sanità Pubblica)",
        "keyword": "vaccinazioni",
        "sinonimi": (
            "vaccinazione; vaccino; campagna vaccinale; calendario vaccinale; "
            "anagrafe vaccinale; obbligo vaccinale; certificato vaccinale; "
            "vaccinazione antinfluenzale; vaccinazione COVID; profilassi"
        ),
        "contesto": (
            "Pianificazione e gestione delle campagne vaccinali. "
            "(rif. cap. 6 - Dipartimento di Prevenzione)"
        ),
    },
    {
        "struttura": "UOC SISP (Servizio Igiene e Sanità Pubblica)",
        "keyword": "malattie infettive",
        "sinonimi": (
            "notifica malattia infettiva; sorveglianza epidemiologica; "
            "contact tracing; tubercolosi; legionella; meningite; "
            "isolamento contumaciale; quarantena; profilassi internazionale; "
            "ambulatorio viaggiatori"
        ),
        "contesto": (
            "Sorveglianza e controllo delle malattie infettive a notifica "
            "obbligatoria. (rif. cap. 6)"
        ),
    },
    {
        "struttura": "UOC SISP (Servizio Igiene e Sanità Pubblica)",
        "keyword": "igiene ambientale",
        "sinonimi": (
            "pareri igienico-sanitari; pareri edilizi; agibilita; "
            "piscine pubbliche; balneazione; acque potabili; pozzi privati; "
            "amianto in matrice friabile; insediamenti produttivi"
        ),
        "contesto": (
            "Pareri igienico-sanitari su insediamenti, acque, strutture aperte al "
            "pubblico. (rif. cap. 6)"
        ),
    },
    # -------------------------------------------------------------------
    # UOC SPISAL
    # -------------------------------------------------------------------
    {
        "struttura": "UOC SPISAL",
        "keyword": "sicurezza sul lavoro",
        "sinonimi": (
            "SPISAL; D.Lgs. 81/08; testo unico sicurezza; salute e sicurezza "
            "luoghi di lavoro; valutazione rischi; DVR; medico competente "
            "aziendale; RSPP; RLS; DUVRI; sorveglianza sanitaria lavoratori"
        ),
        "contesto": (
            "Vigilanza sulla salute e sicurezza nei luoghi di lavoro del "
            "territorio. (rif. cap. 6)"
        ),
    },
    {
        "struttura": "UOC SPISAL",
        "keyword": "infortuni e malattie professionali",
        "sinonimi": (
            "infortunio sul lavoro; denuncia infortunio; INAIL; "
            "malattia professionale; tecnopatia; inchiesta infortunio; "
            "polveri sottili; rumore; vibrazioni; agenti chimici; movimentazione "
            "manuale carichi"
        ),
        "contesto": (
            "Indagini su infortuni gravi e malattie professionali. (rif. cap. 6)"
        ),
    },
    # -------------------------------------------------------------------
    # UOC Sociale (in staff ai Servizi Socio Sanitari)
    # -------------------------------------------------------------------
    {
        "struttura": "UOC Sociale (in staff ai Servizi Socio Sanitari)",
        "keyword": "integrazione sociosanitaria",
        "sinonimi": (
            "servizi sociali; assistente sociale; segretariato sociale; "
            "UVMD; unita valutativa multidimensionale; impegnativa di cura "
            "domiciliare; ICD; piano assistenziale individuale; PAI; "
            "delega comuni; conferenza dei sindaci"
        ),
        "contesto": (
            "Raccordo tra servizi sanitari e funzioni sociali delegate dai comuni. "
            "(rif. cap. 8)"
        ),
    },
    # -------------------------------------------------------------------
    # UOS Qualita e Accreditamento
    # -------------------------------------------------------------------
    {
        "struttura": "UOS Qualità e Accreditamento",
        "keyword": "qualita e accreditamento",
        "sinonimi": (
            "accreditamento istituzionale; autorizzazione esercizio; "
            "ISO 9001; certificazione qualita; audit interno; non conformita; "
            "azioni correttive; manuale qualita; indicatori qualita; "
            "Joint Commission; accreditamento Veneto; LR 22/2002"
        ),
        "contesto": (
            "Gestione del sistema qualita e dei processi di accreditamento. "
            "(rif. cap. 5)"
        ),
    },
    # -------------------------------------------------------------------
    # UOS Servizio Prevenzione e Protezione (SPP) — duplicato nell'Atto come
    # "UOS Servizio di Prevenzione e Protezione (SPP)" (con "di"). Aggiungiamo
    # alias per la denominazione senza "di" cosi entrambe matchano.
    # -------------------------------------------------------------------
    {
        "struttura": "UOS Servizio Prevenzione e Protezione (SPP)",
        "keyword": "prevenzione e protezione aziendale",
        "sinonimi": (
            "SPP; servizio prevenzione protezione; RSPP aziendale; "
            "valutazione rischi interni; piano emergenze; antincendio; "
            "evacuazione; addetti emergenza; squadre emergenza; primo soccorso "
            "aziendale; sopralluogo sicurezza interno"
        ),
        "contesto": (
            "Servizio aziendale per la prevenzione e protezione dei lavoratori "
            "dell'ULSS 9. (rif. D.Lgs. 81/08, art. 31-33)"
        ),
    },
    # -------------------------------------------------------------------
    # Ufficio Legale - sinonimi ATOMICI (le keyword esistenti sono frasi
    # lunghe che non matchano via word-boundary)
    # -------------------------------------------------------------------
    {
        "struttura": "Ufficio Legale",
        "keyword": "atto giudiziario",
        "sinonimi": (
            "citazione; atto di citazione; notifica giudiziaria; "
            "comparsa di costituzione; costituzione in giudizio; "
            "ricorso TAR; ricorso giurisdizionale; ricorso amministrativo; "
            "decreto ingiuntivo; precetto; pignoramento; sentenza; "
            "ordinanza; provvedimento giudiziale; udienza"
        ),
        "contesto": (
            "Tutti gli atti notificati dall'Autorita giudiziaria che richiedono "
            "valutazione legale e/o costituzione in giudizio. (rif. cap. 5)"
        ),
    },
    {
        "struttura": "Ufficio Legale",
        "keyword": "risarcimento danni",
        "sinonimi": (
            "risarcimento; danni; richiesta danni; danno emergente; "
            "lucro cessante; danno biologico; danno morale; sinistro; "
            "responsabilita professionale; malpractice; errore medico; "
            "errore sanitario; presunto errore; danni a paziente"
        ),
        "contesto": (
            "Richieste di risarcimento per presunta responsabilita "
            "professionale o civile dell'azienda. (rif. cap. 5)"
        ),
    },
    # -------------------------------------------------------------------
    # UOC Sistemi Informativi - sinonimi tecnologici comuni
    # -------------------------------------------------------------------
    {
        "struttura": "UOC Sistemi Informativi",
        "keyword": "credenziali e accessi",
        "sinonimi": (
            "Active Directory; AD aziendale; utenza Windows; account; "
            "password; cambio password; reset password; SPID; CIE; "
            "VPN; accesso remoto; smartworking; lavoro agile; "
            "abilitazione applicativo; dismissione utenza; nuovo account"
        ),
        "contesto": (
            "Gestione utenze, credenziali e accessi remoti ai sistemi "
            "aziendali. (rif. cap. 9 - ICT)"
        ),
    },
    {
        "struttura": "UOC Sistemi Informativi",
        "keyword": "dotazione informatica",
        "sinonimi": (
            "PC; computer; portatile; notebook; monitor; tastiera; mouse; "
            "stampante di rete; scanner; webcam; cuffia VoIP; telefono IP; "
            "richiesta hardware; configurazione PC; assistenza PC; "
            "ticket informatico; help desk; trouble ticket"
        ),
        "contesto": (
            "Richieste di dotazione hardware e configurazione postazioni di "
            "lavoro. (rif. cap. 9 - ICT)"
        ),
    },
]


# ---------------------------------------------------------------------------
# Generazione MD Atto Aziendale
# ---------------------------------------------------------------------------

ATTO_HEADERS = [
    "Denominazione struttura",
    "Descrizione/Tipologia",
    "Linea organizzativa",
    "Funzioni/Competenze (sintesi)",
    "Sede/Area",
    "E-mail o recapiti",
    "Parole-chiave probabili (matching semantico)",
    "Note instradamento (escalation / tie-breaker interni)",
    "Priorita",
    "Motivazione del match",
    "Analisi strategica",
    "Fonte (cap./pag.)",
]


def _md_cell(value) -> str:
    """Normalizza una cella per il markdown (pipe, newline)."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    s = str(value)
    # Escape pipe per non spezzare la tabella
    s = s.replace("|", "\\|")
    # Manteniamo newline come "; " per non rompere la tabella ma preservare info
    s = re.sub(r"\s*\n+\s*", " // ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_atto_md(xlsx_path: str | Path) -> str:
    df = pd.read_excel(xlsx_path)
    lines: list[str] = []
    lines.append("# Atto Aziendale ULSS 9 Scaligera - Database Grezzo V3.4")
    lines.append("")
    lines.append(f"> File knowledge reale. Totale strutture: {len(df)}.")
    lines.append(
        "> Generato automaticamente da tools/build_knowledge_md.py "
        "(sorgente Excel V3.4)."
    )
    lines.append("")
    # Header
    lines.append("| " + " | ".join(ATTO_HEADERS) + " |")
    lines.append("|" + "|".join([":---"] * len(ATTO_HEADERS)) + "|")
    # Mappa colonne Excel -> ordine atteso
    col_map = list(df.columns)  # 12 colonne in ordine
    for _, row in df.iterrows():
        cells = [_md_cell(row[c]) for c in col_map]
        # Pad/truncate a 12 colonne
        cells = (cells + [""] * 12)[:12]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Generazione MD Alias Keyword Semantico
# ---------------------------------------------------------------------------

def _normalize_alias_struttura(name: str) -> str:
    name = (name or "").strip()
    return ALIAS_NAME_MAP.get(name, name)


def build_alias_md(xlsx_path: str | Path) -> str:
    df = pd.read_excel(xlsx_path)
    # Ricodifica nomi strutture
    df["Struttura_Associata"] = df["Struttura_Associata"].astype(str).map(
        _normalize_alias_struttura
    )
    # Raggruppa
    grouped: dict[str, list[dict]] = {}
    for _, row in df.iterrows():
        struttura = (row["Struttura_Associata"] or "").strip()
        if not struttura:
            continue
        grouped.setdefault(struttura, []).append({
            "keyword": str(row["Keyword_Principale"] or "").strip(),
            "sinonimi": str(row.iloc[2] or "").strip(),  # col sinonimi
            "contesto": str(row["Note"] or "").strip(),
        })

    # Aggiungi le keyword extra
    for extra in ADDITIONAL_ALIASES:
        grouped.setdefault(extra["struttura"], []).append({
            "keyword": extra["keyword"],
            "sinonimi": extra["sinonimi"],
            "contesto": extra["contesto"],
        })

    lines: list[str] = []
    lines.append("# ALIAS KEYWORD - Versione Semantica (V3.4 + estensioni)")
    lines.append("")
    lines.append("> File knowledge reale. Generato automaticamente.")
    lines.append(
        "> Include 753 keyword originali + integrazioni: distributori automatici, "
        "macchinette del caffe, noleggio, servizi esternalizzati, concessione "
        "spazi, e 7 strutture mancanti negli alias originali."
    )
    lines.append("")

    total_kw = 0
    for struttura in sorted(grouped.keys()):
        lines.append("")
        lines.append(f"# STRUTTURA: {struttura}")
        lines.append("")
        for kw in grouped[struttura]:
            if not kw["keyword"]:
                continue
            lines.append(f"## Keyword: {kw['keyword']}")
            sin = kw["sinonimi"] or ""
            ctx = kw["contesto"] or ""
            # I sinonimi nel CSV sono separati da "; ". Manteniamo formato originale.
            lines.append(f"- Sinonimi e varianti: {sin}")
            lines.append(f"- Contesto operativo: {ctx}")
            lines.append("")
            total_kw += 1

    lines.append("")
    lines.append(f"<!-- Totale keyword: {total_kw} - Strutture: {len(grouped)} -->")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--atto", default=ATTO_XLSX_DEFAULT,
                    help="Path al file Excel dell'Atto Aziendale V3.4")
    ap.add_argument("--alias", default=ALIAS_XLSX_DEFAULT,
                    help="Path al file Excel ALIAS_KEYWORD")
    ap.add_argument("--out-dir", default=str(KNOWLEDGE_DIR_DEFAULT),
                    help="Cartella di output per i file MD")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    atto_md = build_atto_md(args.atto)
    alias_md = build_alias_md(args.alias)

    atto_path = out_dir / "AttoAziendale_ULSS9_V3.4.md"
    alias_path = out_dir / "ALIAS_KEYWORD_SEMANTICO.md"
    atto_path.write_text(atto_md, encoding="utf-8")
    alias_path.write_text(alias_md, encoding="utf-8")

    print(f"OK | Atto Aziendale  -> {atto_path}  ({len(atto_md):,} char)")
    print(f"OK | Alias Keyword   -> {alias_path}  ({len(alias_md):,} char)")


if __name__ == "__main__":
    main()
