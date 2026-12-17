# AeroMind delay prediction service (v2.0.0)

Estimates the delay risk of a scheduled flight from airline, route and scheduled date/time.

Run:    pip install -r requirements.txt  then  uvicorn api:app --host 0.0.0.0 --port 8001
Docs:   http://127.0.0.1:8001/docs   (model files in ./artifacts, or set DELAY_MODEL_DIR)
Tests:  pip install pytest httpx  then  pytest -q test_service.py

Endpoints: POST /api/prediction/delay, POST /api/prediction/delay/batch (max 50),
GET /api/prediction/model-info, GET /health. Invalid input gives 422; missing model files give 503.
Agent tool: predict_delay_tool.py (set DELAY_API_URL if the API is not on http://127.0.0.1:8001).

Model: XGB depth=4 n_est=200 mcw=20 lr=0.05, trained on 2023-01-01 to 2025-12-30 (149234 flights).
Test (random 15 % hold-out): ROC-AUC 0.8398, PR-AUC 0.9564, log loss 0.2558.
Limitations: (1) Dataset appears simulated; most flights are labelled delayed, so probabilities describe this dataset, not real-world rates. (2) Uses only booking-time information (airline, route, scheduled time, calendar); no live weather, congestion or aircraft rotation. (3) Model uses little beyond hub status, peak hour and route history; differences between airlines and months are small. (4) Trained on dates up to the end of the training range; later dates are extrapolation.
