# AeroMind

AeroMind is an AI-powered flight assistant. It has a React dashboard and a FastAPI backend. Users can search flights, see delay risk, book a test flight with email OTP and a PDF ticket, and chat with an AI agent that uses flight tools and airline policy retrieval (RAG).

## Target Uses

- **Travelers**: search flights, compare options, check low-to-high delay risk, and book with an email-confirmed test ticket.
- **Airline / travel support**: answer baggage, refund, check-in, and travel FAQ questions from airline policy documents with citations.
- **Developers / students**: use AeroMind as a reference for a full-stack AI app with a LangGraph agent, multi-tool reasoning, RAG (ChromaDB), an ML delay model, and a booking flow.

## Main Features

- **Flight search** with an airport directory, dates strip, passengers, cabin class, and flight status view.
- **Delay risk**: XGBoost model (historical estimate), batch prediction, risk tiers normalized inside each result batch, and flight cards sorted from low to high risk.
- **AI chat assistant**: LangGraph agent with Gemini and Groq fallback, streaming replies, shared session memory, and Markdown display.
- **Agent tools**: `search_flights`, `predict_delay`, `book_flight`, `verify_price`, `retrieve_travel_information`.
- **RAG policy assistant**: 1,493 chunks from 8 Indian airlines, local hashing embeddings (768 dims) in ChromaDB, filtered retrieval, and source citations.
- **Booking flow**: mock fare verification, 6-digit email OTP, booking creation, PDF ticket generation, email delivery (Resend / SMTP / console mode), and Supabase mirror with local JSON fallback.
- **Tickets and confirmations**: My Tickets page with QR code, download, and delete.

## Tech Stack

| Layer | Tools |
|---|---|
| Frontend | React 18, TypeScript, Vite 6, Tailwind CSS 3, Lucide icons, qrcode.react |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Agent | LangGraph, LangChain Core, Gemini (`langchain-google-genai`), Groq HTTP API fallback |
| RAG | ChromaDB, scikit-learn (`HashingVectorizer`), optional Gemini embeddings (`gemini-embedding-001`) |
| ML | XGBoost, scikit-learn, pandas, numpy, joblib |
| Storage | ChromaDB (local), JSON files (`backend/data`), Supabase REST (optional) |
| Email / PDF | Resend or SMTP, fpdf2 |

## Project Structure

```
AeroMind/
├── README.md
├── requirements.txt              # Root Python dependency list
├── LICENSE
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI app, CORS, flight, chat, booking, prediction, RAG routers
│   │   ├── agent/
│   │   │   ├── graph.py          # LangGraph workflow (agent → validate → tools → agent)
│   │   │   ├── tools.py          # search_flights, predict_delay, book_flight, verify_price
│   │   │   ├── rag_tools.py      # retrieve_travel_information (local RAG tool)
│   │   │   ├── groq_client.py    # Groq fallback with tool calling and streaming
│   │   │   ├── gemini_client.py  # Gemini client helpers
│   │   │   ├── location_normalizer.py  # City names to IATA codes, date normalization
│   │   │   ├── memory_store.py   # Shared chat memory persistence
│   │   │   ├── state.py          # Conversation state definition
│   │   │   ├── validation.py     # Tool request validation helpers
│   │   │   ├── tool_contracts.py # Tool contracts
│   │   │   └── agent.py          # Agent package entry
│   │   ├── flight_services/
│   │   │   ├── travelport/
│   │   │   │   ├── auth.py       # Travelport OAuth 2.0
│   │   │   │   └── client.py     # Flight search, status, booking, price verify
│   │   │   ├── aviationstack.py  # Flight status transform (AviationStack)
│   │   │   └── booking.py        # Legacy booking stub
│   │   ├── prediction/
│   │   │   ├── api.py            # /api/prediction/delay, /delay/batch, /model-info
│   │   │   ├── delay_predictor.py  # Model loader, features, risk tiers, factors
│   │   │   ├── predict_delay_tool.py  # Agent tool + batch enrichment
│   │   │   ├── predictor.py      # Early predictor stub
│   │   │   ├── test_service.py   # Prediction service tests
│   │   │   ├── README.md         # Model details and limitations
│   │   │   ├── Dockerfile
│   │   │   ├── requirements.txt
│   │   │   └── artifacts/        # delay_model.joblib, model_metadata.json, CSVs
│   │   ├── rag/
│   │   │   ├── config.py         # Paths, airlines, categories, chunk settings
│   │   │   ├── extract_text.py, html_cleaner.py, pdf_cleaner.py  # Document extraction
│   │   │   ├── chunking.py, prepare_chunks.py, prepare_final_chunks.py  # Chunking
│   │   │   ├── bulk_ingestion.py, upload_documents.py  # Document ingestion
│   │   │   ├── combine_verified_policies.py, duplicate_review.py  # Policy cleanup
│   │   │   ├── *_extractor.py    # Airline-specific tariff/fee extractors
│   │   │   ├── policy_verification/  # Per-airline validators
│   │   │   ├── embeddings.py     # Local hash embedder + Gemini embedder
│   │   │   ├── indexer.py        # Build/ensure ChromaDB index
│   │   │   ├── vector_store.py   # ChromaDB persistent store (cosine)
│   │   │   ├── retriever.py      # Similarity search with airline/category filters
│   │   │   ├── pipeline.py       # RAG pipeline with citations and context
│   │   │   ├── router.py         # /api/rag/status, /airlines, /categories, /retrieve
│   │   │   └── test_retrieval.py, test_pdf_tables.py
│   │   ├── routes/
│   │   │   ├── chat.py           # /api/chat, /api/chat/stream (SSE)
│   │   │   └── booking.py        # OTP, booking create/get, fare verify
│   │   ├── schemas/
│   │   │   ├── base.py, chat.py, booking.py, document.py
│   │   ├── services/
│   │   │   ├── email_service.py  # Resend / SMTP / console email
│   │   │   ├── otp_service.py    # OTP hashing, expiry, attempts, Supabase/local store
│   │   │   ├── ticket_pdf.py     # PDF ticket generator
│   │   │   └── flight_client.py  # Flight client helper
│   │   ├── api/
│   │   │   ├── .env              # API keys (local only, not committed)
│   │   │   └── check script.py   # API key status check
│   │   └── __init__.py
│   ├── data/
│   │   ├── chunks/final_chunks.json     # 1,493 policy chunks
│   │   ├── chroma_db/                   # Built ChromaDB index
│   │   ├── tickets/                     # Generated PDF tickets
│   │   ├── bookings.json, chat_memory.json, email_verifications.json
│   ├── supabase_schema.sql       # Tables for bookings and email verifications
│   ├── .env                      # Supabase / email / OTP settings (local only)
│   └── __init__.py
├── frontend/
│   ├── src/
│   │   ├── App.tsx               # Layout, state, flight search, delay risk sorting
│   │   ├── main.tsx, index.css, vite-env.d.ts
│   │   ├── pages/
│   │   │   ├── BookingsPage.tsx  # Search + flight list + compare
│   │   │   ├── FlightStatusPage.tsx
│   │   │   └── MyTicketsPage.tsx
│   │   ├── components/
│   │   │   ├── Sidebar.tsx, SearchCard.tsx, DateStrip.tsx
│   │   │   ├── FlightCard.tsx, FlightDetailsPanel.tsx, ComparePanel.tsx
│   │   │   ├── BookingModal.tsx, FlightStatusView.tsx
│   │   │   ├── ToastContainer.tsx, ErrorBoundary.tsx, utils.ts
│   │   ├── chatbot/
│   │   │   ├── AssistantPanel.tsx  # Chat UI, tools used, sources
│   │   │   └── MarkdownRenderer.tsx
│   │   ├── services/api.ts       # All API calls + offline mock fallback
│   │   └── types/index.ts        # Shared TypeScript types
│   ├── package.json, vite.config.ts, tailwind.config.js, postcss.config.js
│   ├── tsconfig*.json, index.html, README.md
│   └── .env                      # VITE_API_BASE_URL
├── datasets/
│   └── india_flight_delay_model_input (1).csv
├── notebooks/
│   ├── AeroMind_Member4_Delay_Prediction.ipynb
│   ├── AeroMind_Member4_Delay_Prediction_final.ipynb
│   └── AeroMind_RAG.ipynb
├── scripts/travelport/           # Travelport probe and patch scripts
├── tests/                        # Agent, chat, API, memory, RAG tool tests
├── documents/                    # Airline policy documents (input for RAG)
└── docs/
```

## Module Overview (by File Header)

- **`backend/app/main.py`**: FastAPI app, CORS for localhost, includes chat, booking, prediction, and RAG routers. Adds `/api/flights/search` and `/api/flights/status`.
- **`backend/app/agent/graph.py`**: LangGraph workflow. Gemini plans, `validate` checks/normalizes flight search arguments (locations to IATA, dates to ISO), `ToolNode` runs tools, and `MemorySaver` keeps session state.
- **`backend/app/agent/tools.py`**: LangChain tools for flight search (with delay enrichment), delay prediction, booking, and price verification. Registers the RAG tool.
- **`backend/app/agent/rag_tools.py`**: `retrieve_travel_information` tool. Uses the local RAG pipeline by default, with optional remote URL fallback. Returns policy chunks and citations.
- **`backend/app/agent/groq_client.py`**: Groq fallback when Gemini fails, times out, or returns no tokens. Supports streaming and the same tool set.
- **`backend/app/routes/chat.py`**: `/api/chat` and `/api/chat/stream` (SSE). Handles Gemini streaming, Groq fallback, offline fallback, tool/source metadata, and memory saving.
- **`backend/app/routes/booking.py`**: OTP send/verify, booking create/get, fare verification, PDF ticket, email send, Supabase mirror, local JSON fallback.
- **`backend/app/services/`**: Email providers, OTP security rules, and PDF ticket rendering.
- **`backend/app/prediction/`**: XGBoost delay model loader and FastAPI router. `delay_predictor.py` serves predictions, risk tiers, and top factors. `predict_delay_tool.py` runs the model in-process for the agent.
- **`backend/app/rag/`**: Document extraction, cleaning, policy verification, chunking, embeddings, indexing, retrieval, and API router. `embeddings.py` defaults to a local hashing embedder; set `RAG_EMBEDDER=gemini` to use Gemini embeddings.
- **`backend/app/flight_services/travelport/`**: Travelport OAuth and flight search/status/booking client with sample-data fallback.
- **`frontend/src/`**: Dashboard with flight search, risk-sorted flight cards, details panel, compare panel, booking modal, AI assistant panel, flight status page, and tickets page.
- **`frontend/src/services/api.ts`**: API wrappers for search, delay batch, booking, OTP, RAG, chat streaming, and chat fallback. Uses mock data when the API is unreachable.

## How to Run

### Prerequisites

- Python 3.11 or newer
- Node.js 18 or newer and npm
- API keys (Gemini, optional Groq and Travelport) in `backend/app/api/.env`
- Optional: Supabase project and Resend/SMTP email settings

### 1. Backend

```bash
# From the project root
pip install -r requirements.txt

cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API root: `http://127.0.0.1:8000`
- Swagger docs: `http://127.0.0.1:8000/docs`
- Health of RAG index: `http://127.0.0.1:8000/api/rag/status`

The ChromaDB index is already built in `backend/data/chroma_db`. To rebuild it (for example after changing chunks or the embedder):

```bash
cd backend
python -m app.rag.indexer
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

`frontend/.env` must contain:

```env
VITE_API_BASE_URL=http://localhost:8000
```

If the backend is down or the URL is empty, the frontend uses local mock data where possible.

Build for production:

```bash
cd frontend
npm run build
```

### 3. Environment Variables

Put keys in `backend/app/api/.env` and backend settings in `backend/.env`.

| Variable | Use |
|---|---|
| `GEMINI_API_KEY` | Gemini chat and optional embeddings |
| `GEMINI_MODEL` | Gemini model override |
| `GOOGLE_API_KEY` | Alternate key for Gemini embeddings |
| `GROQ_API_KEY` / `GROQ_API` | Groq fallback |
| `GROQ_MODEL` | Groq model (default `openai/gpt-oss-120b`) |
| `RAG_EMBEDDER` | `local` (default) or `gemini` |
| `RAG_API_URL` | Optional external RAG endpoint (placeholder is ignored) |
| `TRAVELPORT_USERNAME`, `TRAVELPORT_PASSWORD`, `TRAVELPORT_CLIENT_ID`, `TRAVELPORT_CLIENT_SECRET`, `TRAVELPORT_BASE_URL`, `TRAVELPORT_AUTH_URL`, `TRAVELPORT_PCC` | Travelport flight API |
| `AVIATIONSTACK_API_KEY` | Flight status API |
| `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_BOOKINGS_TABLE`, `SUPABASE_VERIFICATIONS_TABLE` | Supabase storage (optional) |
| `RESEND_API_KEY`, `EMAIL_FROM` | Resend email (optional) |
| `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_HOST`, `SMTP_PORT` | SMTP email (optional) |
| `OTP_TTL_SECONDS`, `OTP_MAX_ATTEMPTS`, `OTP_MAX_RESENDS`, `OTP_RESEND_COOLDOWN_SECONDS`, `OTP_HASH_SECRET` | OTP rules |
| `CHAT_TIMEOUT_SECONDS`, `GEMINI_TIMEOUT_SECONDS`, `GROQ_TIMEOUT_SECONDS` | Agent timeout limits |
| `DELAY_MODEL_DIR`, `DELAY_API_URL` | Delay model directory and optional external delay API |

If Supabase is used, run `backend/supabase_schema.sql` in the Supabase SQL editor. Without email providers, OTP and ticket emails use console mode (dev mode) and the OTP is returned to the caller for testing.

### 4. Main API Endpoints

| Method | Path | Use |
|---|---|---|
| GET | `/api/flights/search` | Search flights |
| GET | `/api/flights/status` | Flight status lookup |
| POST | `/api/flights/verify` | Mock fare verification |
| POST | `/api/booking/otp/send` | Send booking OTP |
| POST | `/api/booking/otp/verify` | Verify booking OTP |
| POST | `/api/booking/create` | Create booking and send PDF ticket |
| GET | `/api/booking/{reference}` | Get booking by reference |
| POST | `/api/chat` | Non-streaming chat |
| POST | `/api/chat/stream` | Streaming chat (SSE) |
| POST | `/api/prediction/delay` | Predict delay risk for one flight |
| POST | `/api/prediction/delay/batch` | Predict delay risk for up to 50 flights |
| GET | `/api/prediction/model-info` | Model metadata and limitations |
| GET | `/api/rag/status` | RAG index status |
| GET | `/api/rag/airlines` | Supported airlines |
| GET | `/api/rag/categories` | Supported policy categories |
| POST | `/api/rag/retrieve` | Retrieve policy evidence and citations |

## Team Members and Roles

Roles are based on the repository commit history.

### Adil Niham — Team Lead, Backend and Agent Integration

- Set up the FastAPI app, Pydantic schemas, and project folder layout.
- Built the LangGraph agent: state, nodes, validation, guardrails, multi-tool reasoning, and session memory.
- Added Travelport flight API integration, IATA/location and date normalization, and flight tools.
- Built the chat API with streaming, Groq fallback, shared memory, and offline fallback.
- Built the booking flow: email OTP verification, booking creation, PDF ticket, email service, and Supabase mirror.
- Integrated the delay model and delay tool into the agent and frontend.
- Wired the local RAG pipeline and embeddings into the agent RAG tool.
- Fixed frontend bugs (currency display, error handling, API fallback, UI issues) and merged team work.

### Alvin Manoj — Frontend UI Developer

- Built the React + TypeScript + Tailwind dashboard.
- Built the flight search card, airport dropdown, passenger categories, date strip, and calendar fixes.
- Built flight cards, details panel, compare panel, and booking modal.
- Built the AI assistant panel with sessions and Markdown rendering.
- Built the sidebar, flight status view, tickets page, error boundary, and toast alerts.
- Added the input-to-IATA conversion helper (`location_normalizer.py`) with the agent graph.

### Arya Sunil — RAG and Knowledge Base Developer

- Set up the initial FastAPI app and Pydantic document schemas.
- Built airline document ingestion, text extraction, HTML/PDF cleaning, and table extraction scripts.
- Built per-airline policy verification and policy combination scripts.
- Built the chunking pipeline and produced `backend/data/chunks/final_chunks.json` (1,493 chunks, 8 airlines, 4 categories).
- Built the embeddings module, ChromaDB vector store, filtered retriever, RAG pipeline with citations, and RAG API router.
- Added retrieval tests and RAG notebook experiments.

### Hajara Fathima (`Hajara03`) — ML Delay Prediction Developer

- Added the flight delay dataset (`datasets/india_flight_delay_model_input (1).csv`).
- Built the delay prediction notebooks and trained the XGBoost model.
- Added the trained model artifacts (`delay_model.joblib`, metadata, comparison CSVs, tuning grids).
- Built the delay prediction FastAPI service and `delay_predictor.py` with risk tiers and top factors.
- Built the `predict_delay` agent tool and batch enrichment helper.
- Wrote the prediction service README with model metrics and limitations.

## Known Limitations

- Delay predictions are historical estimates. The training data is dominated by delayed flights, so compare flights within a batch instead of treating the percent as a real-world probability.
- Gemini embedding free-tier quota is too small for the full index, so local hashing embeddings are the default. Set `RAG_EMBEDDER=gemini` and rebuild the index on a paid or higher-quota tier for semantic search quality.
- Travelport may return sample flight data when live credentials are missing or fail. The agent tells the user when data is sample data.
- Supabase tables must be created with `backend/supabase_schema.sql`; otherwise booking and OTP storage fall back to local JSON files.
- Real email delivery needs `RESEND_API_KEY` with a verified sender, or SMTP credentials. Dev mode uses the console and returns `dev_otp`.
