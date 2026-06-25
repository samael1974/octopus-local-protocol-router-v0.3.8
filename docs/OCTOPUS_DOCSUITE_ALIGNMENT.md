# Octopus e DocSuite - Allineamento operativo

## Scopo

Octopus resta uno strumento locale di supporto pre-protocollo. Produce una proposta ragionata per l'operatore, ma non registra protocolli, non apre fascicoli, non invia smistamenti e non chiama API DocSuite.

DocSuite rimane il sistema ufficiale per:

- protocollazione;
- fascicolazione;
- smistamento formale;
- conservazione digitale tramite BiblosDS/conservatore;
- gestione ufficiale di mittenti, destinatari, settori e contenitori.

## Confini tra classificazione e routing

Octopus separa quattro piani decisionali:

- classificazione archivistica: codice e voce del titolario 581/2026;
- routing funzionale: ufficio competente o uffici in conoscenza;
- priorita operativa: Bassa, Media, Alta, Non assegnare;
- validazione: PASS, DA_VERIFICARE, FAIL, NON_ASSEGNARE.

La classificazione archivistica non equivale automaticamente all'ufficio competente. In DocSuite va verificata l'eventuale tabella titolo->settore o ogni mappatura locale equivalente.

## Modello `OctopusProtocolSuggestion`

Il modello dry-run contiene:

- `source_id`: identificativo locale della sorgente;
- `input_type`: tipo di input, ad esempio email, pdf, testo;
- `original_subject`: oggetto originale, se disponibile;
- `suggested_docsuite_subject`: oggetto sintetico proposto;
- `classification`: codice, descrizione, livello, confidenza e stato;
- `functional_routing`: ufficio principale, eventuali uffici secondari e tipo di routing;
- `priority`: livello e motivazione;
- `docsuite_preview`: suggerimenti non vincolanti per protocollo, smistamento, fascicolo e conservazione;
- `gdpr`: esito blocco privacy e dati personali rilevati;
- `operator_action`: azione consigliata per l'operatore.

## Payload preview

La funzione `build_docsuite_payload_preview()` genera un payload locale con `dry_run: true`. Il payload non contiene endpoint, credenziali o URL reali. Serve per mostrare come Octopus organizzerebbe le informazioni prima dell'inserimento manuale in DocSuite.

## Export

Gli export sono salvati in:

`data/docsuite_exports/`

Per ogni preview esportata vengono generati:

- un JSON puntuale;
- un CSV puntuale in UTF-8 con BOM;
- un JSON cumulativo di sessione;
- un CSV cumulativo di sessione in UTF-8 con BOM.

Se il blocco GDPR e attivo, l'export non viene prodotto.

## Configurazione esempio

Il file:

`config/docsuite_integration.example.yaml`

documenta una futura integrazione, ma mantiene:

- `enabled: false`;
- `mode: "dry_run"`;
- `allow_real_submit: false`;
- endpoint vuoti;
- autenticazione `none`.

Questo file non contiene segreti e non abilita alcuna chiamata reale.

## Warning implementati

Octopus segnala all'operatore quando:

- la classificazione e DA_VERIFICARE;
- il routing funzionale non e determinato;
- la voce di titolario e troppo generica;
- classificazione e routing divergono;
- manca una tabella titolo->settore;
- sono presenti dati personali non oscurati;
- un messaggio PEC/interoperabilita ha XML incompleto o da verificare.

## Compatibilita DocSuite

I test `docsuite_stress_tests.py` coprono:

- oggetto breve e utile;
- titolo padre o voce non specifica;
- routing funzionale diverso dal titolo archivistico;
- accesso FOIA/documentale;
- PEC con XML incompleto;
- blocco GDPR senza export;
- distinzione competenza/conoscenza;
- fascicolazione solo come hint.

## Limiti intenzionali

Octopus non:

- valida anagrafiche reali di DocSuite;
- verifica contenitori, settori o fascicoli reali;
- scrive in DocSuite;
- decide la conservazione;
- sostituisce la conferma dell'operatore.
