# Changelog

## v0.4.0 - 11 luglio 2026 - Regole reclutamento/cessazioni/smart working/contenzioso (stress test Albo Pretorio)

Stress test su 156 atti reali dell'Albo Pretorio ULSS 9 (delibere+determine). Accuratezza
oggettiva sulle categorie a titolo inequivocabile passata dal 48% al 64% senza regressioni.

### Aggiunto (`classifier.py`)
- `personale_reclutamento_rule`: atti di reclutamento/incarico (avviso pubblico/interno,
  concorso, assunzione, copertura posti, incarico dirigenziale, struttura semplice/complessa)
  -> Titolo IV (IV.1/IV.2/IV.8.1); penalita' su falso amico `VI.12`.
- `cessazione_rapporto_rule`: risoluzione rapporto/recesso/dimissioni volontarie/quiescenza -> IV.11.
- `smartworking_rule`: lavoro agile / smart working -> IV.5; penalita' su `I.22`.
- `contenzioso_rule` / `sinistri_rule`: sinistro/GSRC/Cassazione/transattiva/ricorso/penale -> III.1/III.2.
- I nuovi force valgono come segnale lessicale (esenzione dal guard "no lexical"), necessario
  perche' i termini di contenzioso non sono keyword del titolario.

### Verifica
- Suite regressione titolario 581: 18/19 pass, identico al baseline (l'unico rosso e' preesistente).
- Report completo: `STRESS_TEST_ALBO_PRETORIO_2026-07-11.md`. Riproducibilita': `tests/stress_albo_pretorio/`.

### Aperto
- Acquisti farmaci/informatica: titolo ambiguo (X vs VI, I.6 vs VII), non toccato.
- Incarichi dirigenziali con nome di struttura forte: talvolta ancora fuori IV.
- Ambiguita' di asse "atto vs materia" da decidere e codificare.

## v0.3.9 - 24 giugno 2026 - Modalita' titolario: classificazione al titolo (smistamento per denominazione)

Octopus passa dallo smistamento all'ufficio alla CLASSIFICAZIONE al titolo del
nuovo titolario 581/2026, coerente con DocSuite Next (titolo = contenitore).
Il classificatore NON e' stato riscritto: il motore e' agnostico al bersaglio,
si e' sostituita la knowledge base.

### Modificato
- `config/app_settings.json`: `atto_aziendale_file` e `alias_keyword_file` ora
  puntano ai file titolario (`knowledge/TITOLARIO_strutture.md`,
  `knowledge/TITOLARIO_alias_keyword.md`). Istruzioni di ripristino nel _comment.
- Nuovo flag `matching.dedup_structures` (default true). Impostato a `false` in
  modalita' titolario: il dedup, pensato per uffici simili, fonderebbe titoli
  distinti (es. VI.7/VI.8/VI.9). `knowledge_loader.py` ora rispetta il flag.

### Aggiunto
- `knowledge/TITOLARIO_alias_keyword.md` e `knowledge/TITOLARIO_strutture.md`:
  177 voci del titolario, 1157 keyword (compilate e corrette dall'operatore).

### Verifica (headless)
- KB carica 177 voci (non piu' 173: dedup disattivato).
- Campioni: stupefacenti->X.12, accesso atti->I.9, privacy->I.7,
  vaccinazioni->XII.2, manutenzione->VII, piano caldo->XII.1 (prima sbagliava).
- Da tarare: oggetti con termini al singolare vs keyword al plurale
  (es. "concorso" vs "concorsi") -> match debole, segnalato a confidenza bassa.

### UI semplificata - 25 giugno 2026
- Nascoste "Co-routing suggerito" e "Alternative escluse" dal risultato
  (flag config `ui.show_co_routing` / `ui.show_alternatives`, default false).
  Scelta operatore: priorita' alla coerenza della classificazione PRIMARIA a
  titolario; il co-routing restava inaffidabile (falsi positivi territoriali/
  amministrativi). Reversibile: rimettere i flag a true. Il motore continua a
  calcolarli internamente, non vengono solo mostrati.

### Fase 2 fix qualita' classificazione - 25 giugno 2026
- #3 Tie-break sul punteggio GREZZO (non saturato) + n. keyword distinte:
  quando piu' voci saturano a 100, vince il tema dominante. Caso "data breach"
  con la parola incidentale "assistiti" ora classifica I.7 (prima andava
  erroneamente a IX.7 Anagrafe assistiti).
- #2 Co-routing per macro-aree DIVERSE dal titolo principale: nei documenti
  multidisciplinari emergono ambiti complementari (es. III Contenzioso/Legale
  accanto a VII Tecnici), non piu' duplicati dello stesso titolo.
- Validato headless: data breach->I.7 (IX.7 in co-routing); ricorso+manutenzione
  ->VII con III.1 in co-routing; nessuna regressione (stupefacenti->X.12,
  manutenzione->VII).
- Resta Fase 3 (#5 distinguere keyword esatte da alias semantici).

### Fase 1 fix UX/parsing - 25 giugno 2026
- Estrazione oggetto: un testo incollato su riga unica (oggetto+corpo) non genera
  piu' un "oggetto" lunghissimo (tiene la prima frase, max 200 char).
- Etichette modalita' titolo configurabili: `ui.target_label` ("Titolo suggerito"),
  `ui.kb_unit_label` ("Voci titolario"); motivazione "Riferimento" (neutra);
  expander "Fonti"; sottotitolo Home aggiornato a Titolario + Atto.
- Frasi su priorita'/tempistiche rese piu' prudenti (nessuna scadenza asserita).
- Validato headless: oggetto pulito, email privacy -> I.7, nessun errore.
- NOTA: la fragilita' ai distrattori e la saturazione score 100 (es. "assistiti"
  -> IX.7) restano da affrontare in Fase 2 (#2 co-routing + #3 scoring).

## v0.3.8 - 24 giugno 2026 - Titolario di classificazione (delibera DG 581/2026)

Recepimento del nuovo Titolario di classificazione aziendale come dato di
riferimento. NESSUNA modifica al motore di classificazione/instradamento.

### Aggiunto
- `knowledge/TITOLARIO_581_2026.md` e `knowledge/TITOLARIO_581_2026.xlsx`:
  titolario adottato con delibera DG n. 581 del 13/05/2026 (in vigore dalla
  pubblicazione, sostituisce il titolario allegato alla delib. 1160/2017).
  13 Titoli, 144 Classi, 20 Sottoclassi (177 voci, 0 duplicati).
- Refusi dell'allegato normalizzati e tracciati (es. `IV.18.6` riportato come
  "IV. 18,6"; "Indipendenete" -> "Indipendente"). Vedi colonna Note nell'xlsx.

### Note
- I file sono presenti come riferimento per la classificazione manuale; il
  classificatore NON li usa ancora (aggancio funzionale rinviato: dipende dalla
  tabella di corrispondenza titolo<->ufficio, in attesa da UOC Affari Generali).
- Asse classificazione (titolo) e asse smistamento (ufficio) tenuti distinti,
  per resistere al prossimo aggiornamento dell'Atto Aziendale.

### Verifica
- Motore invariato: nessun file `.py` modificato. Test/eval attesi invariati.

## v0.3.7 - 12 giugno 2026 - Hardening sicurezza + pacchetto USB offline

Preparazione a pubblicazione GitHub, distribuzione USB e verifica della
sezione Sicurezza Informatica. NESSUNA modifica al motore di classificazione.

### Sicurezza
- Nuovo `.streamlit/config.toml`: app raggiungibile solo da `127.0.0.1`
  (prima Streamlit poteva esporsi sulla rete locale) e telemetria Streamlit
  disattivata (`gatherUsageStats = false`), coerente con "nessun dato esce dal PC".
- Nuovo `requirements.lock.txt`: 62 dipendenze con versioni esatte estratte
  dal .venv di riferimento (per controlli CVE e installazioni riproducibili).

### Distribuzione
- `INSTALLA_OCTOPUS.bat`: se esiste la cartella `wheelhouse/` installa le
  dipendenze OFFLINE (senza internet); altrimenti comportamento invariato.
- Nuovo `PREPARA_USB.bat`: crea sul Desktop il pacchetto portatile completo
  (programma pulito senza .venv/archivio/log + wheelhouse offline +
  SHA256SUMS.txt per i controlli di integrita').

### Pubblicazione
- Nuovo `.gitignore`: esclude .venv, data/ e logs/ (privacy: possibili oggetti
  PEC reali), config locale e i documenti di lavoro interni che citano persone
  e percorsi personali. Verificato: nessun riferimento personale residuo nei
  file pubblicabili ne' nel codice.

### Verifica
- Motore invariato: eval 29/29, pytest 42/42.

## v0.3.6 - 12 giugno 2026 - Performance 13x + scadenze a data (pre-demo)

Origine: audit del motore (AUDIT_MOTORE_2026-06-12.md). Applicati SOLO i fix
a basso rischio in vista della presentazione; le criticita' che cambiano il
comportamento dei punteggi (C5-C9) restano in attesa di approvazione.

### Performance (C1 audit)
- `keyword_engine._kw_pattern`: cache regex da 4096 a illimitata. I needle
  (keyword+sinonimi) sono ~5.600: la cache andava in thrashing permanente con
  ~4.700 ricompilazioni regex a ogni classificazione (96% del tempo).
  Classificazione: da ~165 ms a ~12 ms (13x). Nessun cambio di comportamento.

### Priorita' (C12+C13 audit)
- `priority_engine._detect_deadline`: le scadenze espresse come DATA
  ("entro il 14/06/2026", "termine del 01/06/2026") ora producono segnale con
  le stesse finestre alta/media di "entro N giorni"; un termine gia' decorso
  (fino a -60 gg) -> Alta. La data scatta SOLO se ancorata a un contesto di
  termine (entro/scadenza/termine): le date di protocollo ("nota prot. n. X
  del 28/05/2026") e i periodi contrattuali NON attivano la priorita'.
- Default `deadline_days_high` allineato a scoring_rules.json (3, era 7 nel codice).

### Robustezza (C14 audit)
- Output deterministico: le keyword nei motivi di co-routing e nella
  motivazione sono ora ordinate (prima: ordine casuale del set Python).

### Verifica
- Eval set: 29/29 top-1. pytest 42/42 (in 0.6s, era 2.5s). Stress 21/21 e 16/16.
- Nuovi casi priorita': "entro il <data vicina>" -> Alta; "<data media>" -> Media;
  date di protocollo/periodi -> nessun falso positivo.

## v0.3.5 - 12 giugno 2026 - Regole di co-occorrenza + eval set etichettato

Chiude la lacuna storica R1/N13 (software via MEPA -> Provveditorato senza
Sistemi Informativi) e implementa HANDOFF 8.3 e 8.4.

### Motore
- Nuovo `config/cooccurrence_rules.json` (letto a runtime da `classifier.py`
  via `utils.load_cooccurrence_rules`): regole con termini "all"/"any",
  "bonus" al punteggio del target e "force_co_routing" (il target compare in
  co-routing anche senza corroborazione lessicale). 3 regole iniziali:
  1. manutenzione+sviluppo -> Sistemi Informativi (bonus 12, co-routing)
  2. software/applicativo -> Sistemi Informativi (bonus 8, co-routing)
  3. farmaco/farmaci + contrarre -> Provveditorato in co-routing
     (via di mezzo prudente sulla policy farmaci: primario invariato
     Farmaceutica, Provveditorato sempre visibile).
- Le regole sono no-op se il target non ha alcun segnale lessicale/semantico.

### Eval set (HANDOFF 8.4 - anti-overfit)
- `eval/atti_etichettati.csv`: 29 oggetti reali etichettati (16 batteria 12/06,
  7 batteria 11/06 con testo verbatim, 6 probe di classe PNRR). Attesi multipli
  con "|" per le competenze condivise.
- `eval/run_eval.py`: misura top-1 / top-1+co / top-3 ad ogni modifica.

### Verifica
- Eval set: top-1 29/29 (100%). N13: SI in co-routing a 67 (prima assente);
  R1 WINWASTE: SI in co-routing a 48 (prima assente); N10/N11: Provveditorato
  in co-routing. Nessun falso positivo su "manutenzione impianti" (R4 invariato).
- Non-regressione: pytest 42/42, stress 21/21 e 16/16.

## v0.3.4 - 12 giugno 2026 - Precisione keyword: scrub codici/boilerplate PNRR

Origine: nuova batteria di 16 atti reali (albo 05-11/06/2026, nessun riuso).
La v0.3.3 ne sbagliava 4 (N2, N5, N12 + lacuna storica N13/R1).

### Motore (utils.normalize_text)
- Scrub codici amministrativi: "CIG/CUP + codice" rimossi prima del matching.
  Causa radice sistemica: l'alias "CUP" (Centro Unico Prenotazioni) matchava i
  codici CUP di progetto presenti in tutti gli atti PNRR -> falso positivo
  ricorrente verso UOS Attivita Specialistica. Il "CUP" standalone resta attivo.
- Scrub titoli-programma PNRR (boilerplate non instradante, cfr. HANDOFF 8.1):
  "case della comunita e presa in carico della persona", "rafforzamento
  dell'assistenza sanitaria intermedia...", "digitalizzazione, innovazione e
  sicurezza della PA". I riferimenti specifici (es. "casa della comunita di
  Nogara") continuano a instradare.

### Knowledge (KB 786 -> 791 alias)
- Servizi Tecnici: 3 gruppi nuovi per la fase esecutiva lavori (perizie e
  varianti; stato avanzamento lavori; cantieri e opere edili). -> N2 corretto.
- Affari Generali: donazioni e liberalita (donazione, lascito, comodato). -> N5.
- Sistemi Informativi: servizi cloud e digitalizzazione PA (cloud, Polo
  Strategico Nazionale). -> N12 corretto.

### Verifica
- Batteria nuova (16 atti reali): 15/16 (94%), era 12/16 (75%).
- Classe PNRR differenziata correttamente: lavori->Tecnico, attivazione
  servizi->Cure Primarie, arredi->Provveditorato.
- Fix storici v0.3.3 invariati (antincendio, citazione 🔴, HR).
- Non-regressione: pytest 42/42, stress 21/21 e 16/16. ~191 ms/classificazione.
- Dettaglio: STRESS_TEST_REALE_albo_2026-06-12.md.

### Lacune residue
- N13/R1: software via MEPA senza la parola "software" -> Provveditorato
  (serve co-occorrenza o embeddings).
- Policy farmaci "a contrarre" da decidere (oggi vince Farmaceutica).

## v0.3.3 - 11 giugno 2026 - Fix da stress test reale (albo ULSS 9)

Origine: 10 atti veri protocollati dall'albo online. La v0.3.2 sbagliava 3 casi.

### Routing e priorita
- Alias HR a UOC Gestione Risorse Umane: congedo/permessi (L.104, L.151),
  aspettativa, progressione economica, differenziali, selezione interna,
  graduatorie, assunzione/cessazione/mobilita, smart working. -> R7 e R8 corretti
  (prima Controllo di Gestione / Disabilita).
- Alias antincendio/prevenzione incendi (CPI, certificato conformita) a UOC
  Servizi Tecnici e Patrimoniali. -> R5 ora va al Tecnico (prima Provveditorato),
  SPP resta in co-routing.
- De-bias Provveditorato: rimosse le frasi act-type ("delibera/determina a
  contrarre", "aggiudicazione", "procedura di affidamento"): sono tipo-di-atto,
  non competenza. Restano i termini propri (CONSIP, MEPA, fornitura, economato).
- criticita.json: spie ad alta criticita per atti giudiziari (citazione, atto di
  citazione, sentenza, tribunale, corte d appello, ricorso in appello,
  comparizione, pignoramento). -> R9 ora rosso (prima verde).

### Verifica
- Batteria reale (10 atti albo): routing primario corretto ~9/10 (era 6-7/10).
- 6 sintetici invariati. Non-regressione: pytest 42/42, stress 21/21 e 16/16.
  KB 781 -> 785 alias.

## v0.3.2 — 11 giugno 2026 · Recupero semantico, GDPR riattivato, fix routing

Origine: stress test 11/06/2026 (6 casi su formato delibere/determine). In
v0.3.1 il routing falliva su tutti i casi con termini di dominio non a
dizionario (0/6 ufficio atteso) e il co-routing non scattava mai.

### 🔵 Motore di recupero semantico (nuovo)
- Nuovo modulo `semantic_engine.py`: **BM25 pure-Python** sul corpus di ogni
  struttura (denominazione + funzioni + parole chiave + tutti gli alias).
  Nessuna dipendenza, 100% offline, ~190 ms/classificazione. Recupera la
  struttura corretta anche quando il testo non contiene le keyword esatte.
- Backend **embeddings** opzionale (`semantic.backend = "embeddings"`,
  sentence-transformers): più potente sui sinonimi impliciti ma scarica un
  modello; in assenza della libreria degrada automaticamente a BM25.
- Il segnale semantico è una componente di score pesata (`semantic_similarity`,
  max 35) e un fallback quando il lessicale non trova nulla. L'Atto Aziendale
  resta la componente prevalente quando presente.
- Co-routing: la soglia scende 55→**45** e il co-routing automatico richiede
  ora una **corroborazione lessicale** (no proposte solo "tematicamente vicine").

### 🔒 GDPR riattivato (configurabile)
- `privacy.gdpr_warning_enabled = true` (default): avviso **non bloccante** con
  elenco PII da oscurare e pulsante "Elabora versione anonimizzata".
- `privacy.block_on_pii = true` (opzionale): tripwire piena, l'elaborazione si
  ferma finché l'operatore non sceglie anonimizza/autorizza.
- `scan_pii()` esteso con rilevazione **dati sanitari** (art. 9 GDPR: ricovero,
  cartella clinica, radioterapia, day hospital, percorso oncologico…).
- Wiring in `app.py` (gate + banner); `scan_pii`/`anonymize_text` non sono più
  libreria dormiente. NB: rovescia la scelta di v0.3.1 (rimozione del blocco).

### 🎯 Routing e priorità
- Arricchito `ALIAS_KEYWORD_SEMANTICO.md` sui domini falliti: ECM/formazione,
  software/cartelle cliniche/CONSIP, impianti elevatori/ascensori, sicurezza
  D.Lgs 81/SPP, esposto/reclamo/tutela utente/URP (771→781 alias).
- `priority_engine.py`: finestra scadenza **media** (oltre la soglia "alta" e
  fino a `deadline_days_medium`, default 15 gg) — prima una scadenza a 15 gg
  finiva erroneamente in Bassa.
- `criticita.json`: aggiunte spie "esposto/denuncia/querela" (alta) e
  "disservizio/tempi di attesa/misure correttive" (media).
- La penalità "singolo acronimo corto" non si applica più se c'è un forte
  segnale semantico corroborante.

### ✅ Verifica
- Batteria 6 casi: **routing 6/6 corretto** (era 0/6), priorità coerenti,
  co-routing attivo (T2 = Provveditorato + Sistemi Informativi).
- Non-regressione: `pytest` 34/34, `stress_test_classifier` 21/21,
  `stress_test_v03` 16/16.

## v0.3.1 — 11 giugno 2026 · Rimozione controlli GDPR a runtime

### Modificato
- **Rimossi blocco e avvisi GDPR dall'app** (decisione progettuale):
  l'elaborazione avviene interamente in locale e l'operatore di protocollo è
  già autorizzato al trattamento dei documenti in ingresso; il blocco
  introduceva solo attrito operativo. `privacy.block_on_pii` e
  `privacy.gdpr_warning_enabled` ora `false` di default.
- Le utility `scan_pii()` e `anonymize_text()` restano in `utils.py` come
  **libreria dormiente** (non invocata a runtime, coperta da test):
  riattivabile in poche righe in caso di future richieste del Responsabile
  Privacy o estensioni del perimetro d'uso.


## v0.3.0 — 11 giugno 2026 · Revisione completa (code review + GDPR-first)

### 🔴 Bug critici corretti
- **Knowledge reale assente dalla repo**: la v0.2 distribuiva solo i file demo
  (5 strutture / 17 keyword) mentre README e test presupponevano la V3.4.
  Ora `knowledge/` include Atto Aziendale V3.4 (md + xlsx sorgente) e
  ALIAS_KEYWORD_SEMANTICO completo; `app_settings.json` punta ai file reali.
- **21 alias orfani per trattini tipografici**: l'en-dash `–` ("Distretti 1–4")
  normalizzava diversamente dal trattino `-` e il linking alias→struttura
  falliva. Fix in `utils.normalize_text`: tutti i trattini e `/` → spazio
  (bonus: "medico-legale" ora matcha anche "medico legale"). Orfani: 21 → 0.
- **Strutture duplicate nell'Atto**: il file V3.4 (anche l'Excel sorgente)
  contiene 6 doppioni con nomi varianti (SISP, SIAN, SPISAL, SPP,
  Epidemiologia, UOSD Dir. Amm. Prevenzione ×2 identica). Il segnale keyword
  si spezzava su due record. Nuova dedup token-signature nel loader
  (56 → 50 univoche) con merge dei campi e vincolo sul prefisso di tipologia
  per evitare falsi positivi (UOC Affari Generali ≠ Ufficio Protocollo).
- **Linking alias robusto a permutazioni**: "UOC SIAN – Servizio Igiene…" ora
  si aggancia a "UOC Servizio Igiene… (SIAN)" tramite confronto per firma-token.
- **Pipeline GDPR-first attiva** (spec OCTOPUS v3.4): il flag `block_on_pii`
  era definito in config ma mai letto dal codice. Ora con PII non oscurate
  (CF, **nomi di persona**, telefoni, email personali) l'elaborazione si
  BLOCCA con elenco degli elementi da oscurare; l'operatore sceglie tra
  **"Elabora versione anonimizzata"** (mascheramento automatico, l'originale
  non viene salvato) e autorizzazione esplicita tracciata nel log.
  Nuova rilevazione nomi trigger-based (Sig./Dott./paziente/firme) con zero
  falsi positivi su denominazioni istituzionali (verificato da test).
  Default: `block_on_pii: true`.

### 🟡 Bug minori corretti
- `priority_engine`: parole-spia ora con word-boundary ("nas" non matcha più
  dentro "nascita").
- `installer.iss` e batch citavano uno spec inesistente
  (`octopus_pyinstaller_fixed.spec` → `pyinstaller.spec`).
- `tests/test_knowledge_loader.py`: path file con punti invece di underscore.
- Versioni allineate (config 0.1.0 / README 0.2 → **0.3.0**).

### ⚡ Performance
- Cache in memoria dell'indice alias (~770 righe non più rilette da SQLite a
  ogni classificazione; invalidazione automatica al ricaricamento KB).
  Benchmark: ~300 ms/classificazione su testo realistico.

### 📚 Knowledge arricchita (753 → 771 keyword)
Nuovi blocchi: **Provveditorato** (noleggio operativo, distributori
automatici/vending, macchinette caffè, cancelleria, ordini/fornitori/DDT),
**Ufficio Legale** (atto di citazione, costituzione in giudizio, ricorso TAR,
decreto ingiuntivo, risarcimento danni/sinistri, recupero crediti),
**Sistemi Informativi** (utenze/Active Directory/VPN, reset password,
guasti informatici/helpdesk, firma digitale/smart card),
**Qualità e Accreditamento** (accreditamento LR 22/2002, ISO 9001,
non conformità — prima la struttura era SENZA alias),
**Cure Primarie** (MMG/PLS, ambiti carenti, scelta/revoca medico,
continuità assistenziale).

### 🖱️ Installazione one-click
- `INSTALLA_OCTOPUS.bat`: doppio click → venv + dipendenze + knowledge +
  icona sul Desktop. Nessun prompt dei comandi.
- `AVVIA_OCTOPUS.bat`: usa l'exe se compilato, altrimenti il venv.
- `CREA_EXE.bat`: doppio click → genera l'exe con PyInstaller.

### ✅ Test
- pytest **34/34** (inclusa nuova suite `test_gdpr_pipeline.py`: 10 test su
  rilevazione PII, nomi, anonimizzazione e assenza di falsi positivi).
- Stress test originale: **21/21** (era 13/21 sulla v0.2 con knowledge demo).
- Nuovo `tests/stress_test_v03.py`: **16/16** — nuove keyword, casi
  multi-perimetro con co-routing, robustezza a refusi/maiuscole/en-dash,
  pipeline GDPR end-to-end (PII → anonimizzazione → routing corretto),
  benchmark di efficienza.


Tutti i cambiamenti rilevanti rispetto alla repo upstream
[`samael1974/octopus-local-protocol-router`](https://github.com/samael1974/octopus-local-protocol-router).

Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il
versioning segue [SemVer](https://semver.org/lang/it/).

---

## [0.2.0] – 2026-06-09

### Aggiunto

- **Generatore knowledge da Excel ufficiale** (`tools/build_knowledge_md.py`):
  converte il sorgente `AttoAziendale_ULSS9_database_grezzo.V3.4.xlsx` (56
  strutture, 12 colonne) e `ALIAS_KEYWORD.xlsx` (753 keyword) nei due file
  markdown attesi dal parser. Nessun dato reale viene committato: i file
  generati restano locali grazie a `.gitignore`.
- **Riconciliazione automatica dei nomi struttura** alias ↔ Atto V3.4: la
  vecchia knowledge orfanava 5 strutture per differenze tipografiche (en-dash
  vs trattino, `(…)` vs `– …`). Ora il match è esatto: 770/770 alias legati.
- **Strutture mancanti integrate** (prima assenti dagli alias originali):
  - `UOC Cure Primarie (Distretti 1-4)` – MMG, PLS, AFT, distretti
  - `UOC SIAN (Igiene degli Alimenti e Nutrizione)` – HACCP, sicurezza alimentare
  - `UOC SISP (Servizio Igiene e Sanità Pubblica)` – vaccinazioni, malattie infettive
  - `UOC SPISAL` – D.Lgs. 81/08, infortuni sul lavoro
  - `UOC Sociale (in staff ai Servizi Socio Sanitari)` – integrazione sociosanitaria
  - `UOS Qualità e Accreditamento` – ISO 9001, audit interno
  - `UOS Servizio Prevenzione e Protezione (SPP)` – RSPP aziendale, antincendio
- **Keyword semantiche per logistica quotidiana ed economato** sotto
  `UOC Provveditorato, Economato e Gestione della Logistica`:
  - `distributori automatici` – vending, macchinette caffè, erogatori snack/bevande
  - `noleggio attrezzature` – fotocopiatrici, multifunzione, automezzi,
    defibrillatori, leasing operativo
  - `servizi esternalizzati` – pulizie, lavanderia/lavanolo, ristorazione
    collettiva, vigilanza, smaltimento rifiuti
  - `economato e cassa` – fondo cassa, cancelleria, toner, DPI economali
  - `concessione spazi` – bar interno, edicola, bancomat, colonnine ricarica
- **Sinonimi atomici** per `Ufficio Legale` (citazione, risarcimento,
  costituzione in giudizio, errore sanitario) e `UOC Sistemi Informativi`
  (Active Directory, VPN, password, help desk, ticket informatico, PC,
  multifunzione) – risolvono i falsi negativi sul word-boundary match.
- **Stress test suite** (`tests/stress_test_classifier.py`): 21 casi reali
  copertura UOC/UOS + edge case + priorità. Risultato 21/21 (100%).
- **Launcher robusto** (`launcher.py`):
  - Trova automaticamente la prima porta libera nel range 8501–8520 (prima
    crashava se 8501 era occupata da un altro processo).
  - Quando frozen sotto PyInstaller, separa cartella risorse (`_MEIPASS`) da
    cartella di lavoro (accanto all'eseguibile): DB, log, upload sopravvivono
    al riavvio dell'exe (prima venivano scritti nella temp PyInstaller e
    persi a ogni chiusura).
  - Banner di diagnosi in console con porta effettiva e path.
  - Apertura browser solo dopo che la porta risulta effettivamente in uso
    (evita la pagina "ERR_CONNECTION_REFUSED").
- **`pyinstaller.spec`**: `console=True` per esporre log Streamlit e banner
  launcher (utile a diagnosticare guasti d'avvio in produzione).

### Cambiato

- **`classifier._empty_result()`** ora calcola comunque la priorità dal testo
  quando non c'è un ufficio suggerito: parole-spia come "diffida",
  "messa in mora", "ricorso", "ispezione NAS" accendono il semaforo 🔴 anche
  se nessuna struttura specifica viene identificata. L'operatore non
  sottovaluta più documenti urgenti senza routing automatico.

### Sicurezza & privacy

- I file `knowledge/AttoAziendale_ULSS9_*.md`, `knowledge/ALIAS_KEYWORD_SEMANTICO.md`
  e `config/app_settings.local.json` restano esclusi da git tramite
  `.gitignore`. La repo continua a versionare solo i file `*_demo.md`
  dimostrativi.
- Nessuna nuova dipendenza esterna: pipeline 100% offline confermata.

### Performance

- Stress test di volume: 100 classificazioni consecutive in **14,2 s
  (≈ 142 ms/req)** su PC Windows con knowledge da 770 alias. 0 errori.

---

## [0.1.0] – 2026-06-08 (upstream)

Versione di partenza:
[`samael1974/octopus-local-protocol-router`](https://github.com/samael1974/octopus-local-protocol-router).

- MVP pipeline completa: acquisizione → estrazione → classifier → archivio.
- Knowledge base demo (5 strutture, ~17 keyword).
- OCR opzionale (Tesseract), FTS5 SQLite, export CSV/Excel/JSON.
- 6 schermate Streamlit (Home, Nuova pratica, Risultato, Archivio,
  Configurazione, Validazione UX).
