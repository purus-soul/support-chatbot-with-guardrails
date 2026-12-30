
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from ollama import ResponseError

from app.services.ollama_service import generate_response


app = FastAPI(
    title="Support Chatbot API",
    description="AI-powered customer support chatbot with guardrails",
    version="0.3.0"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=2000,
        description="Customer support question"
    )


@app.get("/")
def home():
    return {
        "message": "Support Chatbot API is running!",
        "status": "success"
    }


@app.get("/app", include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Support Chatbot"
    }


@app.post("/chat")
def chat_endpoint(request: ChatRequest):

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    try:
        answer = generate_response(request.message)

        return {
            "question": request.message,
            "answer": answer,
            "model": "llama3.2:3b"
        }

    except ResponseError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama error: {error.error}"
        )

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Could not connect to the local AI model. Check Ollama."
        )
