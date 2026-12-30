from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS_DIR = PROJECT_ROOT / "data" / "raw"
CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"
FRONTEND_DIR = PROJECT_ROOT / "frontend"

COLLECTION_NAME = "support_knowledge"
MODEL_NAME = "llama3.2:3b"

# Lower cosine distance means greater similarity.
MAX_DISTANCE = 0.65

CHUNK_SIZE = 600
CHUNK_OVERLAP = 100

FALLBACK_RESPONSE = (
    "I don't have enough verified information in the "
    "TechStore knowledge base to answer that accurately. "
    "Please contact support@techstore.example for assistance."
)
