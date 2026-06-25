# Stress test reale — Motore Octopus v0.3.8 su delibere Albo ULSS 9

**Data:** 24/06/2026
**Motore:** Octopus Local Protocol Router v0.3.8 (50 strutture, 791 alias, KB 2026-06-11)
**Fonte documenti:** Albo Online ULSS 9 (https://alboonline-aulss9.cegekaservices.com/) — 10 delibere DG più recenti (nn. 749–758/2026)
**Oggetto della prova:** efficienza del motore (lessicale + semantico BM25) nell'assegnare l'ufficio competente.

## Metodologia

1. Estratti i 10 oggetti reali dall'albo (delibere DG 23/06/2026).
2. Ogni oggetto dato in input a Octopus nel formato `Oggetto: <testo>`.
3. **Parità verificata:** il test n.758 eseguito sull'app live (localhost:8501) e in modalità headless dà lo stesso risultato identico (SPISAL, score 63, conf. media, 0 keyword). I 10 test sono quindi eseguiti in batch headless sullo stesso motore v0.3.8, riproducibili.
4. **Ground truth** = ufficio competente atteso, dedotto dall'oggetto con conoscenza dell'organizzazione ULSS 9.

> **Limite dichiarato:** il proponente UOC nei PDF non è stato verificato uno a uno (il portale serve i PDF come download, non estraibili lato strumento). Per i casi FAIL si raccomanda conferma sul proponente reale dell'atto. La maggior parte degli oggetti, però, ha competenza chiara a prescindere dal proponente (es. concorsi → Risorse Umane, ricorsi → Legale).

## Risultati

| # | Delibera | Oggetto (sintesi) | Ufficio atteso | Octopus suggerisce | Score | Conf. | Esito |
|---|----------|-------------------|----------------|--------------------|-------|-------|-------|
| 1 | n.758 | Piano prevenzione patologie da elevate temperature | UOC SISP (igiene e sanità pubblica) | UOC **SPISAL** | 63 | media | ❌ FAIL |
| 2 | n.757 | Smart working dipendente | UOC Gestione Risorse Umane | UOC **Gestione Risorse Umane** | 66 | media | ✅ PASS |
| 3 | n.756 | Tavolo prevenzione violenza contro operatori | UOS SPP / Direzione | UOSD **Integrazione Percorsi Ospedalieri** | 70 | media | ❌ FAIL |
| 4 | n.755 | Smart working dipendente | UOC Gestione Risorse Umane | UOC **Gestione Risorse Umane** | 66 | media | ✅ PASS |
| 5 | n.753 | Pediatria libera scelta — ambiti carenti | UOC Cure Primarie | UOC **Cure Primarie (Distretti 1-4)** | 62 | media | ✅ PASS |
| 6 | n.754 | Convenzione VIP Verona ODV — assist. integrativa | UOC Sociale / associazioni | UOC **DAT** (Dir. Amm. Territoriale) | 59 | media | ⚠️ AMBIG |
| 7 | n.752 | Ricorso Tribunale — costituzione in giudizio | Ufficio Legale | **Ufficio Legale** | 83 | alta | ✅ PASS |
| 8 | n.751 | Avviso incarico Dirigente Medico ORL — commissione | UOC Gestione Risorse Umane | UOSD **Integrazione Percorsi Ospedalieri** | 56 | media | ❌ FAIL |
| 9 | n.750 | Avviso incarico Dirigente Medico cure primarie | UOC Gestione Risorse Umane | UOS **Professioni Sanitarie Territoriali** | 78 | alta | ❌ FAIL |
| 10 | n.749 | DSM — avviso elenco fornitori ETS per CTRP | UOC Salute Mentale (+ Provveditorato) | UOC **Sociale** | 62 | media | ❌ FAIL |

**Sintesi:** 4 PASS · 1 AMBIG · 5 FAIL → **accuratezza 40%** (50% contando l'ambiguo come accettabile).

## Analisi delle cause (FATTI → INFERENZE)

**FATTO:** in 7 casi su 10 le keyword esatte riconosciute sono 0 o 1. Gli oggetti dell'albo usano linguaggio amministrativo che NON coincide col dizionario keyword. → Domina il recupero semantico BM25, che aggancia il *profilo funzionale più simile*, spesso solo tematicamente vicino.

**INFERENZA — pattern di errore ricorrenti:**

1. **Concorsi/avvisi di incarico → non vanno a Risorse Umane** (casi 8, 9). Il motore legge la *disciplina clinica* ("dirigente medico ORL", "servizi sanitari di base") e instrada verso strutture cliniche/ospedaliere/territoriali, ignorando la natura *concorsuale* dell'atto. Nel caso 8 la GRU non compare nemmeno tra le alternative. È il difetto più grave perché i concorsi sono un flusso ad alto volume.
2. **Caso 9 = errore "sicuro"** (score 78, confidenza *alta*, ma sbagliato): è il rischio peggiore, perché l'operatore tende a fidarsi.
3. **Confusione tra UOC dello stesso dipartimento** (caso 1): SPISAL (sicurezza *lavoro*) scelto al posto di SISP (igiene *popolazione*) per un piano caldo rivolto ai cittadini.
4. **Strutture tematiche deboli o assenti nella KB**: Salute Mentale/DSM (caso 10) e gestione "tavolo violenza operatori" (caso 3) non hanno un ancoraggio forte → il semantico ripiega su strutture socio-sanitarie generiche.

**FATTO (punti di forza):**
- Caso 7 (ricorso → Ufficio Legale, score 83, priorità Alta): eccellente, segnale lessicale forte.
- Smart working → GRU corretto entrambe le volte.
- Pediatria libera scelta → Cure Primarie corretto.
- **Calibrazione onesta della confidenza:** quasi tutti gli errori sono marcati "media + verificare", non "alta". Il sistema è pensato come *supporto decisionale* con alternative e correzione manuale, quindi un errore a confidenza media è meno dannoso di un instradamento silenzioso. Unica eccezione critica: il caso 9 (alta+sbagliato).

## Raccomandazioni operative (patch KB, nessuna modifica al motore)

Priorità alta — aggiungere in `ALIAS_KEYWORD_SEMANTICO.md`:

1. **→ UOC Gestione Risorse Umane** (il buco più grosso): "avviso pubblico conferimento incarico", "incarico dirigente medico", "ammissione candidati", "nomina commissione", "bando", "selezione", "graduatoria", "concorso". Valutare una **regola di co-occorrenza** in `cooccurrence_rules.json`: la presenza di "avviso/concorso/selezione/incarico" deve spingere su GRU anche quando è citata una disciplina clinica.
2. **→ UOC SISP**: "ondate di calore", "elevate temperature", "piano caldo", "emergenza caldo".
3. **→ UOS SPP / Direzione**: "violenza contro gli operatori", "aggressioni operatori", "sicurezza degli operatori".
4. **→ UOC/struttura Salute Mentale (DSM)**: "CTRP", "SRP", "REMS", "comunità terapeutica", "patologia psichiatrica". Prima **verificare che la struttura Salute Mentale esista e sia ben mappata** nella KB (l'Atto la segnalava come da verificare).
5. **Co-routing Provveditorato** per "manifestazione di interesse", "elenco fornitori", "ETS / RUNTS" quando l'atto è di natura procedurale-acquisitiva.

Dopo le patch: ricaricare la KB e ri-eseguire questi 10 casi come regressione (atteso ≥ 7/10 PASS).

## Nota di metodo

Questo stress test mostra che il motore funziona bene quando l'oggetto contiene termini-segnale forti (legale, RU) e fatica sugli atti il cui linguaggio amministrativo non è ancora a dizionario. Il miglioramento è **incrementale e a basso rischio** (arricchimento KB), non richiede toccare il codice del classificatore.
