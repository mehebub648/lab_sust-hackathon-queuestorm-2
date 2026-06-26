"""FastAPI app. /health and /analyze-ticket with manual request validation so the
HTTP status codes (400 vs 422) exactly match the contract."""
import json

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .validate import validate_request
from .pipeline import analyze
from .schemas import AnalyzeResponse

app = FastAPI(title="QueueStorm Investigator", version="1.0.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyze-ticket", response_model=AnalyzeResponse, response_model_exclude_none=True)
async def analyze_ticket(request: Request):
    # Parse JSON manually so malformed bodies become 400 (not framework 422).
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Malformed JSON body."})

    ok, status, message = validate_request(body)
    if not ok:
        return JSONResponse(status_code=status, content={"error": message})

    try:
        result = analyze(body)
        return JSONResponse(status_code=200, content=result)
    except Exception:
        # Never leak stack traces / secrets.
        return JSONResponse(status_code=500, content={"error": "Internal error while analyzing the ticket."})
