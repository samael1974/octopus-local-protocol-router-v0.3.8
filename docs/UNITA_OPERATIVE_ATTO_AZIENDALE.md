# Unita operative da Atto Aziendale

Data aggiornamento: 2026-06-25

## Scopo

Octopus ora produce due livelli distinti:

- Titolo di classificazione: ricavato dal Titolario 581/2026.
- Unita operativa / ufficio di pertinenza: ricavato dall'Atto Aziendale disponibile in `knowledge`.

Questa separazione evita di mescolare la classificazione documentale con lo smistamento operativo. Quando sara pubblicato il nuovo Atto Aziendale, sara sufficiente aggiornare i file configurati per il routing organizzativo.

## File usati

Configurazione in `config/app_settings.json`, sezione `organizational_routing`:

- `knowledge/AttoAziendale_ULSS9_database_grezzo_V3_4.md`
- `knowledge/ALIAS_KEYWORD_SEMANTICO.md`

Nota: questi file rappresentano l'Atto Aziendale attualmente disponibile nel progetto e sono da rivedere al rilascio del nuovo Atto.

## Output applicativo

Nella pagina risultato appare:

- `Titolo suggerito`: voce del Titolario 581/2026.
- `Unita operativa / ufficio di pertinenza`: UOC/UOS/ufficio suggerito dall'Atto Aziendale.
- Eventuali altre unita operative possibili, se presenti.

## Persistenza

Le unita operative suggerite vengono salvate nella tabella `classifications`, colonna:

`unita_operative_json`

## Esempi verificati

| Caso | Titolo Titolario | U.O./ufficio suggerito |
|---|---|---|
| Malfunzionamento postazione informatica / accettazione ambulatoriale | `I.5 - Sistema informativo e sicurezza dell'informazione` | `UOC Sistemi Informativi` |
| Tirocinio formativo universitario | `IV.14 - Formazione e aggiornamento del personale` | `UOS Formazione` |
| Campagna informativa / canali istituzionali | `I.20 - Comunicazione, promozione e marketing` | `UOS URP Comunicazione e Marketing` |
| Pagamento fattura / liquidazione / ciclo passivo | `V.2 - Uscite` | `UOC Contabilità e Bilancio` |

## Verifica

Suite automatica:

`57 passed, 8 skipped`

Gli 8 test saltati sono legacy e non riguardano la modalita Titolario 581/2026.
