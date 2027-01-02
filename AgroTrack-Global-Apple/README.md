# AgroTrack Global | Apple

**Harvest-to-market quality and cold-chain traceability.** The first vertical is Starking apple, with a Türkiye pilot as the initial validation market and an architecture designed to expand to additional cultivars, crops and countries.

> This repository is a pilot foundation, not a finished global commercial service. It does not provide food-safety certification, legal expiry dates or a universal shelf-life guarantee.

## Current capabilities
- Create and trace apple batches.
- Record temperature and relative humidity by stage (cold store, packing, transport, market).
- Record firmness, sample weight, color score, decay percentage and visual quality.
- Export batch, environmental and quality records as CSV.
- Experimental batch-aware shelf-life research model with grouped cross-validation.
- UTC timestamp storage; operator-entered local timestamps default to `Europe/Istanbul`.
- Local persistence of trained model and model metadata; new data invalidates the old model.
- Input validation for measurement ranges, harvest chronology and future timestamps.
- Automated tests and GitHub Actions CI.

## Run locally (Windows PowerShell)
```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

Activation is not required. This avoids PowerShell execution-policy problems. On macOS/Linux:
```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

## Verify
```bash
python -m unittest discover -s tests -v
python -m compileall -q .
```

## Model limitations
The experimental endpoint is the first recorded quality check at or above the user-defined decay threshold. It is not the biological onset time and is not a food-safety criterion. Batches that have not crossed the endpoint are right-censored and are not used as completed training labels in this baseline. The minimum of eight independent batches is only a software guard, not proof of scientific sufficiency. Before commercial use, validate across independent facilities, harvest seasons and protocols; evaluate censor-aware survival methods and prediction intervals; document sensor calibration and measurement methods.

## Global product direction
See [ARCHITECTURE.md](ARCHITECTURE.md) for the target architecture, tenant/security requirements, localization and release gates. The present Streamlit + SQLite build is for a controlled pilot. Before onboarding multiple paying organizations, migrate to a versioned API, PostgreSQL, managed identity, tenant isolation, audit logging, backups, monitoring and a mobile/offline workflow.

## Security and data handling
- Do not commit `.env`, database files, customer records or model artifacts.
- Do not treat a locally stored joblib artifact as safe to load if an untrusted party can replace it.
- Production secrets must be held in a managed secret store; production data requires access controls, retention rules and backup/restore testing.

## Deployment note
For a Streamlit pilot deployment, set the app entry point to `app.py` in this folder and ensure `requirements.txt` is deployed alongside it. A public demo must not contain real customer or farm data.
