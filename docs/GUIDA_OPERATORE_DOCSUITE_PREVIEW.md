# Guida operatore - DocSuite Preview

## A cosa serve

La sezione "DocSuite Preview" aiuta a preparare una pratica prima dell'inserimento in DocSuite. Non protocolla nulla e non invia dati a sistemi esterni.

## Cosa controllare

Prima di usare la proposta in DocSuite, verificare:

- oggetto suggerito;
- codice e descrizione del titolario;
- ufficio principale proposto;
- eventuali uffici in conoscenza;
- priorita;
- warning visualizzati;
- presenza di dati personali non necessari.

## Oggetto suggerito

L'oggetto e pensato per essere breve, leggibile e utile in archivio. Deve indicare il tema principale e l'azione richiesta, evitando dati personali non necessari.

Esempi:

- `Dismissione automezzo aziendale e aggiornamento parco mezzi`
- `Richiesta ripristino ascensore fuori servizio presso sede sanitaria`
- `Chiarimenti su procedura di gara e documentazione amministrativa`
- `Sollecito pagamento fattura fornitore senza aggravanti formali`
- `Segnalazione sospetta tossinfezione in mensa scolastica e attivazione SIAN`
- `Istanza di accesso documentale protocollata in attesa di riscontro`

## Stati da leggere

- `PASS`: proposta coerente, comunque da confermare.
- `DA_VERIFICARE`: proposta plausibile ma richiede controllo.
- `FAIL`: proposta non affidabile per quel caso.
- `NON_ASSEGNARE`: non procedere, di solito per blocco privacy.

## Routing

Il routing funzionale indica l'ufficio che dovrebbe trattare la pratica. Non va confuso con il titolo archivistico.

Se appare un ufficio secondario come "conoscenza" o "co-routing-condizionale", inserirlo solo se l'istruttoria lo giustifica.

## Fascicolazione

La preview puo mostrare un hint di fascicolo o procedimento. E solo un promemoria: l'apertura o il collegamento al fascicolo deve essere deciso e fatto in DocSuite secondo il piano locale.

## Export

I pulsanti di export salvano file locali in:

`data/docsuite_exports/`

Il CSV e scritto in UTF-8 con BOM per evitare caratteri corrotti in Excel. Gli emoji restano nell'interfaccia, non nei campi CSV.

## Privacy

Se Octopus rileva dati personali non oscurati, blocca l'export. In quel caso:

1. rimuovere o oscurare i dati non necessari;
2. rieseguire l'analisi;
3. procedere solo se il warning privacy scompare.

## Quando fermarsi

Fermarsi e verificare manualmente quando:

- la voce del titolario e solo un titolo padre;
- manca una voce figlia specifica;
- l'ufficio proposto non sembra coerente;
- la PEC ha XML incompleto;
- sono presenti dati sanitari o identificativi non oscurati;
- la priorita proposta non e coerente con il contenuto.
