# Stress test Titolario 581/2026 - Test 21

Data verifica: 2026-06-25  
Host verificato: `http://localhost:8501/`  
Cartella di lavoro: `C:\Users\corfe\octopus-local-protocol-router-v0.3.8`

## Caso

Oggetto: segnalazione urgente su interruzione temporanea del servizio di accettazione ambulatoriale.

Il testo segnala ripetute interruzioni del servizio di accettazione ambulatoriale dovute a malfunzionamento della postazione informatica usata per registrare gli accessi degli utenti. Sono presenti rallentamenti operativi, accumulo di persone in sala d'attesa e richiesta di coinvolgimento dei sistemi informativi. Il testo dichiara esplicitamente assenza di eventi clinici avversi e assenza di dati personali allegati.

## Esito atteso

- Titolo principale: area sistemi informativi.
- Priorita: Alta, per interruzione/rallentamento di servizio operativo.
- Nessun blocco privacy, per assenza di dati personali diretti nel testo.
- Nessun routing su eventi/patrocini o rischio clinico, perche gli eventi clinici avversi sono dichiarati assenti.

## Esito ottenuto

- Titolo principale: `I.5 - Sistema informativo e sicurezza dell'informazione`
- Score: `90/100`
- Confidenza: Alta
- Priorita: Alta
- Parola-spia priorita: `urgente`
- Co-routing: `UOC Servizi Tecnici e Patrimoniali`, score `72`
- Privacy: nessuna PII rilevata

## Valutazione

Esito OK.

Il motore classifica correttamente il caso come problema informatico/continuita operativa, non come pratica sanitaria ambulatoriale principale. Il riferimento all'accettazione ambulatoriale rimane solo come contesto operativo.

## Correzione applicata

Durante il test e stato rilevato un falso positivo residuo: la frase "Non risultano eventi clinici avversi" produceva alternative su `I.18 - Attività di rappresentanza, eventi e patrocini` e su `VIII.14 - Rischio clinico e sicurezza del paziente`.

Sono state aggiunte formule di negazione piu ampie:

- `non risultano`
- `non sono presenti`
- `non emergono`
- `non si rilevano`

Inoltre e stato aggiunto un filtro specifico per impedire che eventi clinici avversi dichiarati assenti attivino `I.18` o `VIII.14`.

## Verifica automatica

Test dedicato:

`3 passed`

Suite completa:

`53 passed, 8 skipped`

Gli 8 test saltati sono legacy e non riguardano la modalita Titolario 581/2026.
