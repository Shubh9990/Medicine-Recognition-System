# Medicine Recognition System

Upload a photo of a medicine (or another medical image) and get an AI-generated medical description, shown as clean tables. Uses Google Gemini through the `google-genai` SDK.

## Tech Stack

| Part | Technology |
|---|---|
| Frontend | React 19 + Vite, `react-markdown` + `remark-gfm` for tables |
| Backend | FastAPI + Uvicorn |
| AI | Google Gemini (`google-genai`) with automatic fallback between models |

## Project Structure

```
Medicine-Recognition-System/
├── backend/
│   ├── main.py            # FastAPI app (/api/health, /api/analyze)
│   ├── requirements.txt
│   ├── .env.example       # copy to .env and add your API key
│   └── venv/              # Python virtual environment (not uploaded to GitHub)
├── frontend/
│   ├── src/
│   │   ├── App.jsx        # upload UI + results
│   │   ├── App.css
│   │   ├── api.js         # calls the backend
│   │   └── main.jsx
│   ├── index.html
│   ├── vite.config.js     # proxies /api to the backend in development
│   └── package.json
```

## Requirements

- Python 3.10+
- Node.js 20+
- A Google Gemini API key: https://aistudio.google.com/apikey

## Running Locally

You need **two terminals**: one for the backend and one for the frontend.

### 1. Backend (FastAPI): terminal 1

```bash
cd backend
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then put your GOOGLE_API_KEY in .env
python -m uvicorn main:app --reload --port 8000
```

API docs: http://127.0.0.1:8000/docs

### 2. Frontend (React): terminal 2

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## API

| Method | Endpoint | Body | Response |
|---|---|---|---|
| GET | `/api/health` | – | `{"status": "ok", "models": [...]}` |
| POST | `/api/analyze` | multipart form, field `file` (JPG/PNG/WEBP, max 10 MB) | `{"result": "<markdown>", "model": "<model used>"}` |

Error responses return `{"detail": "<message>"}` with status 400 (bad file), 413 (too large), 422 (not a medical image), 502 (Gemini error) or 503 (all models busy).

## Configuration (`backend/.env`)

| Variable | Required | Default |
|---|---|---|
| `GOOGLE_API_KEY` | yes | – |
| `GEMINI_MODELS` | no | `gemini-3.5-flash,gemini-2.5-flash,gemini-3.5-flash-lite,gemini-2.5-flash-lite` |
| `ALLOWED_ORIGINS` | no | `http://localhost:5173,http://127.0.0.1:5173` |

For a production frontend build, set `VITE_API_URL` in `frontend/.env` to the deployed backend URL and run `npm run build`.

## Disclaimer

This project is for educational purposes. AI-generated output is not medical advice. Always consult a qualified doctor.
