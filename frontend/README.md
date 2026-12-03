# AeroMind Frontend

Lightweight React + TypeScript + Tailwind CSS (Vite) travel dashboard designed for rapid iteration over a 10-day sprint.

## Quick Start

```bash
npm install
npm run dev
```

## Wiring Up FastAPI

Set `VITE_API_BASE_URL` in `.env` (see `.env.example`), for example:

```env
VITE_API_BASE_URL=http://localhost:8000
```

All API calls live in [`src/services/api.ts`](src/services/api.ts):
- `GET /api/flights/search` — flight search
- `POST /api/delay/predict` — historical delay risk estimate
- `GET /api/flights/status` — flight status lookup
- `POST /api/bookings` — test booking creation
- `POST /api/chat` — AeroMind AI chat (`session_id`, markdown reply, RAG sources)

When `VITE_API_BASE_URL` is empty, built-in mock data is used so the UI works immediately out of the box.
