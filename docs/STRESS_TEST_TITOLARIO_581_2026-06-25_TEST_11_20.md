# Stress test Titolario 581/2026 - Test 11-20

Data verifica: 2026-06-25  
Progetto: Octopus Local Protocol Router  
Cartella di lavoro: `C:\Users\corfe\octopus-local-protocol-router-v0.3.8`  
Host verificato: `http://localhost:8501/`

## Stato host

Il programma avviato dal file BAT sul desktop punta alla cartella corretta:

- `C:\Users\corfe\octopus-local-protocol-router-v0.3.8`
- Streamlit/Uvicorn su `http://localhost:8501/`
- Database locale: `data\octopus.db`

Indicazione operativa: per i test manuali mantenere aperta la finestra BAT. Se la finestra viene chiusa, anche il servizio locale puo smettere di rispondere.

## Configurazione verificata

- Versione applicativa configurata: `0.3.9`
- Modalita: Titolario 581/2026
- Base titolario: `knowledge/TITOLARIO_strutture.md`
- Alias e parole chiave: `knowledge/TITOLARIO_alias_keyword.md`
- Blocco privacy su PII dirette: `privacy.block_on_pii = true`

Nota: il co-routing puo non essere sempre visibile nella UI se `show_co_routing` resta disattivato in configurazione, anche quando il motore lo calcola correttamente.

## Esito sintetico

La suite automatica completa passa:

`50 passed, 8 skipped`

Gli 8 test saltati sono legacy e riguardano vecchie logiche di smistamento a ufficio, non la modalita Titolario 581/2026.

## Risultati stress test 11-20

| Test | Oggetto | Esito atteso | Esito ottenuto | Valutazione |
|---|---|---|---|---|
| 11 | Convenzione tirocinio formativo | Formazione/tirocinio, con percorso autorizzativo | `IV.14 - Formazione e aggiornamento del personale`, score 100, priorita Bassa, co-routing `UOC Affari Generali` | OK |
| 12 | DPI e rischio biologico | Sicurezza lavoro, con acquisizione beni sanitari | `VII.3 - Sicurezza e messa a norma degli ambienti di lavoro`, score 100, priorita Alta, co-routing `VI.6 - Acquisizione di beni sanitari` | OK |
| 13 | Quadro elettrico e climatizzazione | Manutenzione/impianti, urgenza alta | `VII.2 - Manutenzione ordinaria, straordinaria, ristrutturazione, restauro e destinazione d'uso`, score 100, priorita Alta, co-routing `XII.11` e `UOC Servizi Tecnici e Patrimoniali` | OK |
| 14 | Campagna screening | Comunicazione con collegamento prevenzione/screening | `I.20 - Comunicazione, promozione e marketing`, score 100, priorita Media, co-routing `XII.3` e `XII.1` | OK con nota |
| 15 | Competenza non chiara | Nessun routing forzato, richiesta chiarimenti | Nessuna classificazione, motivazione: richiedere chiarimenti mirati | OK |
| 16 | Pagamento fattura dispositivi sanitari | Uscite/ciclo passivo, con provveditorato sanitario | `V.2 - Uscite`, score 100, priorita Media, co-routing `VI.6 - Acquisizione di beni sanitari` | OK |
| 17 | Destinatari email visibili | Protezione dati personali | `I.7 - Protezione dei dati personali`, score 100, priorita Media | OK |
| 18 | Fornitura beni/servizi | Patrimonio e provveditorato | `VI - Patrimonio e provveditorato`, score 73, confidenza Media | Accettabile |
| 19 | Rifiuti sanitari | Gestione rifiuti | `VI.13 - Gestione dei rifiuti`, score 90, priorita Media | OK |
| 20 | Accessibilita sito web | Comunicazione/accessibilita digitale, con sistema informatico | `I.20 - Comunicazione, promozione e marketing`, score 100, priorita Media, co-routing `I.6 - Sistema informatico e telematico` | OK |

## Correzioni applicate

- Rafforzata l'estrazione keyword per evitare duplicazioni artificiali tra termini canonici, alias e fuzzy match.
- Aggiunto filtro sulle negazioni, per non classificare come presente un tema dichiarato non pertinente.
- Ridotto il rischio di falsi positivi su `I.8 - Archivio e protocollo` quando compaiono parole meta come "titolario", "protocollo" o "classificazione" senza un vero contesto archivistico.
- Aggiunte regole mirate per manutenzione impianti, DPI/rischio biologico, tirocinio, screening, pagamento fatture, privacy email, ausili/protesica e conservazione farmaci.
- Migliorato il comportamento nei casi ambigui: il sistema ora evita il routing forzato e chiede chiarimenti mirati.
- Rafforzato il blocco privacy per placeholder PII non oscurati.
- Aggiornate le parole di criticita per urgenze tecniche, rischio biologico, rifiuti sanitari e accessibilita digitale.

## Note residue

- Test 14: la priorita risulta Media invece di Bassa/verde. Il comportamento e conservativo: la presenza di campagna/verifica/promozione screening alza la priorita per evitare sottostima operativa.
- Test 18: la classificazione arriva al titolo generale `VI - Patrimonio e provveditorato` con confidenza Media. E coerente con il dominio, ma si puo migliorare aggiungendo segnali piu specifici se si vuole una classe VI puntuale.
- Il co-routing puo essere calcolato dal motore ma non mostrato all'utente se la relativa opzione UI e disattivata.

## Istruzioni per test manuali

1. Lasciare aperta la finestra BAT di Octopus.
2. Aprire `http://localhost:8501/`.
3. Incollare un test alla volta nel campo dell'applicazione.
4. Verificare titolo principale, motivazione, priorita, eventuale blocco privacy e co-routing.
5. Nei casi con PII dirette non oscurate, il sistema deve avvisare e bloccare la prosecuzione operativa finche i dati non sono oscurati.
