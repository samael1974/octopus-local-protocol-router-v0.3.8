# Octopus Local Protocol Router

Applicazione locale Streamlit per supportare lo smistamento di email, PEC,
documenti e pratiche verso classificazione archivistica, ufficio competente,
priorita operativa e anteprima DocSuite.

Octopus gira sul PC dell'operatore e si apre nel browser su:

```text
http://localhost:8501
```

Se la porta 8501 e' occupata puo' usare anche 8502 o porte successive.

Octopus non sostituisce l'operatore: propone, motiva e lascia sempre la
conferma o la correzione a una persona.

## Per chi deve solo installare e usare

Leggere prima:

```text
LEGGIMI_ISTRUZIONI.txt
```

La procedura breve e':

1. Sul PC dove Octopus funziona gia', eseguire `PREPARA_USB.bat`.
2. Verificare che lo script termini senza errori e che `PACKAGING_AUDIT.txt` dica `ESITO: OK`.
3. Copiare la cartella `Octopus_USB` sulla chiavetta.
4. Sul nuovo PC, copiare `Octopus_USB` sul disco locale, non in `Program Files`.
5. Eseguire `VERIFICA_PC.bat`.
6. Eseguire `INSTALLA_OCTOPUS.bat`.
7. Avviare con `AVVIA_OCTOPUS.bat` o con l'icona sul Desktop.

Posizioni consigliate:

```text
C:\Users\<utente>\Octopus
C:\Users\<utente>\Desktop\Octopus
C:\Octopus
```

Posizioni da evitare:

```text
C:\Program Files
C:\Programmi
C:\Program Files (x86)
```

## Requisiti

Obbligatorio:

- Windows;
- Python 3.10 o superiore;
- cartella scrivibile dall'utente.

Opzionale:

- Tesseract OCR per documenti scansionati;
- connessione internet solo se non e' presente la cartella `wheelhouse`.

Se la cartella `wheelhouse` e' stata preparata con `PREPARA_USB.bat`,
`INSTALLA_OCTOPUS.bat` prova a installare le dipendenze offline.

## Script principali

| File | Uso |
| --- | --- |
| `AVVIA_OCTOPUS.bat` | Avvia Octopus |
| `INSTALLA_OCTOPUS.bat` | Crea `.venv`, installa dipendenze, carica knowledge, crea collegamento |
| `PREPARA_USB.bat` | Prepara una copia pulita per chiavetta USB |
| `VERIFICA_PC.bat` | Controlla se il PC puo' eseguire Octopus |
| `RIPARA_OCTOPUS.bat` | Ripara collegamento e avvio dopo spostamenti |
| `CREA_EXE.bat` | Avanzato: crea una build eseguibile |

## Cosa fa Octopus

- acquisisce testo, PDF, DOCX, immagini, EML e testo incollato;
- applica keyword, alias, sinonimi e scoring;
- propone una voce di titolario;
- propone routing funzionale verso uffici o unita operative;
- assegna una priorita operativa;
- evidenzia motivazioni, fonti e keyword;
- blocca o segnala casi privacy/GDPR;
- salva risultati locali;
- esporta CSV, Excel e JSON;
- genera una sezione `DocSuite Preview` con oggetto suggerito.

## Separazione dei piani decisionali

Octopus distingue:

- classificazione archivistica/titolario;
- routing funzionale/ufficio competente;
- priorita operativa;
- validazione `PASS`, `DA_VERIFICARE`, `FAIL`, `NON_ASSEGNARE`;
- oggetto suggerito per DocSuite;
- export locale.

La classificazione archivistica non equivale automaticamente all'ufficio
competente. Il routing va sempre verificato dall'operatore.

## DocSuite Preview

Octopus non protocolla in DocSuite e non chiama API DocSuite.

La sezione `DocSuite Preview` produce solo:

- oggetto suggerito;
- titolo archivistico proposto;
- routing suggerito;
- priorita;
- warning;
- payload dry-run locale;
- export JSON/CSV locale.

La conservazione digitale resta gestita da DocSuite/BiblosDS/conservatore.

Per dettagli:

```text
docs/OCTOPUS_DOCSUITE_ALIGNMENT.md
docs/GUIDA_OPERATORE_DOCSUITE_PREVIEW.md
```

## Privacy

Octopus lavora in locale.

Non invia automaticamente dati all'esterno.

I file caricati vengono estratti in area temporanea e salvati in `uploads`
solo dopo il controllo privacy. Se si sceglie l'elaborazione anonimizzata,
l'originale non viene archiviato.

Attenzione pero' a non copiare su USB o condividere cartelle che contengono
dati reali:

```text
data\
logs\
data\exports\
data\docsuite_exports\
```

Per preparare una chiavetta pulita usare:

```text
PREPARA_USB.bat
```

Lo script crea anche `PACKAGING_AUDIT.txt`: se l'esito non e' `OK`, il
pacchetto non deve essere distribuito perche' contiene ancora materiale locale
o operativo.

Per anonimizzare stress test derivati da email:

```powershell
python tools\anonymize_mail_stress_tests.py
```

## Struttura del progetto

```text
app.py                         interfaccia Streamlit
launcher.py                    avvio applicazione
classifier.py                  classificazione titolario e scoring
organizational_router.py       routing funzionale verso uffici
priority_engine.py             priorita operativa
docsuite_preview.py            modello e preview DocSuite dry-run
document_parser.py             estrazione da documenti
email_parser.py                parsing email/testo
knowledge_loader.py            caricamento knowledge
database.py                    SQLite locale
export.py                      export CSV/Excel/JSON
utils.py                       utilita, privacy, path, log
config\                        configurazioni
knowledge\                     titolario, alias, strutture
data\                          database, risultati, export locali
docs\                          documentazione
tests\                         test automatici
tools\                         strumenti di manutenzione
```

## Installazione manuale per sviluppatori

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -c "from knowledge_loader import load_knowledge_into_db; load_knowledge_into_db(reset=True)"
python launcher.py
```

## Test principali

Stress test protocollo:

```powershell
python stress_tests.py
```

Stress test DocSuite compatibility:

```powershell
python docsuite_stress_tests.py
```

Stress test email in arrivo batch 02:

```powershell
python incoming_mail_stress_tests.py
```

Stress test derivati da inbox reale, anonimizzati:

```powershell
python real_inbox_stress_tests.py
```

Test Python mirati:

```powershell
python -m pytest tests
```

## Risultati stress test correnti

Alla data del 25/06/2026:

- protocollo storico: 11 PASS, 0 FAIL;
- DocSuite compatibility: 8 PASS, 0 FAIL;
- email in arrivo batch 02: 17 PASS, 3 DA_VERIFICARE, 0 FAIL;
- inbox reale anonimizzata: dataset separato per analisi progressiva.

I risultati vengono salvati in:

```text
data\stress_tests\
data\stress_tests\results\
```

## Aggiornare la knowledge

La knowledge sta in:

```text
knowledge\
```

Dopo modifiche a titolario, alias o strutture:

```powershell
python knowledge_loader.py
```

oppure usare la pagina `Configurazione` dentro Streamlit, se disponibile.

## Backup

Backup minimo:

```text
data\
config\
```

Backup completo:

```text
tutta la cartella Octopus
```

La cartella `.venv` puo' essere ricreata con `INSTALLA_OCTOPUS.bat`.

## Problemi frequenti

`Python non trovato`

Installare Python 3.10+ o chiedere all'IT.

`PermissionError` su `logs` o `data`

Spostare Octopus in una cartella scrivibile, per esempio
`C:\Users\<utente>\Octopus`.

`La porta 8501 e' occupata`

Provare `http://localhost:8502`.

`OCR non disponibile`

Octopus funziona comunque su documenti testuali. Per scansioni serve Tesseract.

`Installazione offline fallita`

La `wheelhouse` potrebbe essere stata creata con una versione Python diversa.
Rigenerare il pacchetto USB con `PREPARA_USB.bat` oppure installare con internet.

## Stato del progetto

Octopus e' un supporto decisionale locale per pre-protocollo e smistamento.
Non e' un sistema ufficiale di protocollo e non sostituisce DocSuite.

Licenza: vedere `LICENSE`.
