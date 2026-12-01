"""
Medicine Recognition System - FastAPI backend.

Endpoints
---------
GET  /api/health    -> {"status": "ok", "models": [...]}
POST /api/analyze   -> multipart form with field "file" (jpg/png/webp image)
                       returns {"result": "<markdown>", "model": "<model used>"}
"""
import io
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import errors
from PIL import Image, UnidentifiedImageError

# Load .env from backend/ first, then from the project root
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")

API_KEY = os.getenv("GOOGLE_API_KEY")
if not API_KEY:
    raise RuntimeError("GOOGLE_API_KEY is missing. Put it in backend/.env (see .env.example).")

client = genai.Client(api_key=API_KEY)

# Models to try in order. If one is busy (503) or rate-limited (429), the next is used.
MODELS = [m.strip() for m in os.getenv(
    "GEMINI_MODELS",
    "gemini-3.5-flash,gemini-2.5-flash,gemini-3.5-flash-lite,gemini-2.5-flash-lite",
).split(",") if m.strip()]

# Frontend URLs allowed to call this API
ALLOWED_ORIGINS = [o.strip() for o in os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",") if o.strip()]

MAX_UPLOAD_MB = 10

IMAGE_PROMPT = """
You are a medical assistant. Analyse the given image and reply ONLY in GitHub-flavoured Markdown
using exactly these sections and tables (keep each cell short, no long paragraphs):

## 1. Image Overview
| Field | Details |
|---|---|
| Image Type | (e.g. medicine packaging, X-ray, skin photo) |
| Product / Subject | |
| Brand / Manufacturer | |
| Form & Quantity | |
| Key Label Claims / Findings | |

## 2. Medical Analysis
| Aspect | Details |
|---|---|
| Purpose / Use | |
| Active Ingredients / Observed Features | |
| Possible Conditions / Symptoms Addressed | |
| Possible Underlying Causes | |

## 3. Recommendations & Precautions
| Category | Recommendation |
|---|---|
| Medical Consultation | |
| Suggested Tests | |
| Safety / Interactions | |
| Side Effects | |
| Lifestyle Advice | |

> **Disclaimer:** short one-line note that this is AI-generated and not a substitute for a doctor.

Be accurate and clinically relevant. Do not invent information; write "Not visible" if unknown.
"""

VALIDATION_PROMPT = (
    "Check if the following context is related to the medical field. "
    "Just reply with 'Yes' or 'No'.\n\nContext:\n"
)


class ModelBusyError(Exception):
    pass


def generate(contents) -> tuple[str, str]:
    """Call Gemini, retrying once per model and falling back to the next model if busy.
    Returns (text, model_name)."""
    last_error = None
    for model in MODELS:
        for attempt in range(2):
            try:
                response = client.models.generate_content(model=model, contents=contents)
                return (response.text or ""), model
            except errors.APIError as e:
                last_error = e
                code = getattr(e, "code", None)
                if code in (429, 500, 503, 504):
                    print(f"[gemini] {model} returned {code}, attempt {attempt + 1}")
                    time.sleep(2)
                    continue
                if code == 404:
                    print(f"[gemini] {model} not available for this key, skipping")
                    break
                raise
    raise ModelBusyError(str(last_error))


app = FastAPI(title="Medicine Recognition API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "models": MODELS}


# Plain `def` (not async): FastAPI runs it in a thread pool, so the blocking
# Gemini calls don't freeze the server.
@app.post("/api/analyze")
def analyze(file: UploadFile = File(...)):
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(status_code=400, detail="Please upload a JPG, PNG or WEBP image.")

    data = file.file.read()
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"Image is larger than {MAX_UPLOAD_MB} MB.")

    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="The file could not be read as an image.")

    try:
        result, model_used = generate([IMAGE_PROMPT, image])
    except ModelBusyError:
        raise HTTPException(
            status_code=503,
            detail="Google's AI service is busy right now. Please wait a minute and try again.",
        )
    except errors.APIError as e:
        raise HTTPException(status_code=502, detail=f"Gemini API error: {e}")

    # Secondary check that the answer is medical; don't fail the request if it errors
    try:
        verdict, _ = generate(VALIDATION_PROMPT + result)
    except (ModelBusyError, errors.APIError):
        verdict = "yes"

    if not verdict.strip().lower().startswith("yes"):
        raise HTTPException(status_code=422, detail="Please provide a valid medical image.")

    return {"result": result, "model": model_used}
