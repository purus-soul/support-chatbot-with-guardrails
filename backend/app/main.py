import logging

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from ollama import ResponseError
from pydantic import BaseModel, Field

from app.config import FRONTEND_DIR, MODEL_NAME, PROJECT_ROOT
from app.services.ollama_service import (
    generate_response,
    get_response_metadata,
    reset_response_metadata,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

app = FastAPI(
    title="Support Chatbot API",
    description="AI-powered customer support chatbot with guardrails",
    version="0.4.0",
)

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static",
)


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=2000,
        description="Customer support question",
    )


def _contains_disallowed_control_chars(text: str) -> bool:
    """Reject null bytes and non-whitespace ASCII control characters."""
    return any(
        ord(ch) < 32 and ch not in ("\n", "\r", "\t")
        for ch in text
    )


@app.get("/")
def home():
    return {
        "message": "Support Chatbot API is running!",
        "status": "success",
    }


@app.get("/app", include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Support Chatbot",
    }


@app.post("/chat")
def chat_endpoint(request: ChatRequest):
    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty",
        )

    if _contains_disallowed_control_chars(request.message):
        raise HTTPException(
            status_code=400,
            detail="Message contains invalid control characters",
        )

    token = reset_response_metadata()
    try:
        answer = generate_response(request.message)
        metadata = get_response_metadata() or {
            "response_mode": "unknown",
            "sources": [],
            "latency_ms": None,
        }

        return {
            "question": request.message,
            "answer": answer,
            "model": MODEL_NAME,
            "response_mode": metadata["response_mode"],
            "sources": metadata["sources"],
            "latency_ms": metadata["latency_ms"],
        }

    except ResponseError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama error: {error.error}",
        )

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Could not connect to the local AI model. Check Ollama.",
        )

    finally:
        from app.services.ollama_service import _last_response_metadata

        _last_response_metadata.reset(token)
