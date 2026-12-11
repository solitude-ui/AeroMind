# AeroMind Delay Prediction Service

FastAPI microservice for flight delay prediction (`POST /api/prediction/delay`, `GET /health`).

## Setup & Run

Install dependencies:
```bash
pip install -r requirements.txt
```

Start the API server:
```bash
uvicorn api:app --host 0.0.0.0 --port 8001
```

## Model Artifacts

Model files live in `./artifacts` by default (override with `DELAY_MODEL_DIR`):
```bash
DELAY_MODEL_DIR=/path/to/artifacts uvicorn api:app --host 0.0.0.0 --port 8001
```
