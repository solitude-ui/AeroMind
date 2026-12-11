# AeroMind delay prediction service
pip install -r requirements.txt
uvicorn api:app --host 0.0.0.0 --port 8001      # POST /api/prediction/delay, GET /health
Model files live in ./artifacts (override with DELAY_MODEL_DIR).
