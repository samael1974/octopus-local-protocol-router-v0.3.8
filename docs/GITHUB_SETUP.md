# GITHUB_SETUP — Pubblicazione del progetto

## 1. Pre-requisiti

- `git` installato (`git --version`).
- Account GitHub.
- Decidi se vuoi pubblicare il repo **pubblico** o **privato**.
  - Pubblico → escludi i file knowledge reali (scommenta le righe in `.gitignore`).
  - Privato → puoi tenere knowledge dentro al repo, ma valuta comunque la sensibilità.

## 2. Inizializzazione

```powershell
cd octopus-local-router

git init
git branch -M main
```

## 3. Primo commit

```powershell
# verifica cosa stai per committare (sono esclusi data/, logs/, *.db ecc.)
git status

git add .
git commit -m "Octopus Local Protocol Router — MVP 0.1"
```

> ⚠️ **Prima di committare**: ricontrolla che `git status` non mostri
> `data/octopus.db`, `data/uploads/*`, `logs/*`. Se appaiono, vuol dire che
> il `.gitignore` non si è applicato (forse erano già tracciati): `git rm
> --cached <file>` e committa di nuovo.

## 4. Crea il repo su GitHub e collega

```powershell
git remote add origin https://github.com/<utente>/octopus-local-router.git
git push -u origin main
```

## 5. Tag di release

Quando MVP 0.1 è stabile:

```powershell
git tag -a v0.1.0 -m "MVP 0.1 — pipeline completa, salvataggio, export"
git push origin v0.1.0
```

## 6. Branching consigliato

- `main` — sempre installabile.
- `develop` (opzionale) — integrazione di feature in corso.
- `feature/<nome>` — ogni nuova funzionalità.
- `fix/<nome>` — bugfix.

Per i fix urgenti partire da `main`, per le feature partire da `develop`.

## 7. Note sull'uso del repo da più postazioni

Se Federico lavora su più PC ULSS:

1. Clona il repo (con i file knowledge se privato, senza se pubblico).
2. Crea cartelle `data/` e `logs/` (vuote) — non vengono incluse nel repo.
3. Esegui `python knowledge_loader.py` per popolare il DB locale.
4. Configura `config/app_settings.json` per il Tesseract locale se serve.

## 8. CI (opzionale)

In `.github/workflows/test.yml`:

```yaml
name: tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r requirements.txt
      - run: python -m pytest tests
```

I file knowledge devono essere presenti perché i test li parsano. Se sono
esclusi dal repo, aggiungi step di download da un secret URL (S3 privato,
Drive, ecc.) o committa solo **demo fittizi** in `tests/fixtures/` e adatta
i path nei test.

## 9. Privacy / responsabilità

- I file knowledge reali (`AttoAziendale_*.md`, `ALIAS_KEYWORD_*.md`) sono
  documenti istituzionali. Verifica le policy ULSS prima di pubblicarli.
- I dati operativi (`data/octopus.db`, `data/uploads/`, log) **non devono mai
  finire** sul repo. Il `.gitignore` li esclude per default.
