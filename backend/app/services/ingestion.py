
from pathlib import Path

import chromadb


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DOCUMENTS_DIR = PROJECT_ROOT / "data" / "raw"
CHROMA_DIR = PROJECT_ROOT / "data" / "chroma"


def load_documents():
    """Read text documents from the raw documents folder."""

    documents = []

    for file_path in DOCUMENTS_DIR.glob("*.txt"):
        text = file_path.read_text(encoding="utf-8")

        if text.strip():
            documents.append({
                "filename": file_path.name,
                "text": text
            })

    return documents


def split_into_chunks(text: str, chunk_size: int = 600):
    """Split text into smaller overlapping chunks."""

    paragraphs = [
        paragraph.strip()
        for paragraph in text.split("\n\n")
        if paragraph.strip()
    ]

    chunks = []
    current_chunk = ""

    for paragraph in paragraphs:
        if len(current_chunk) + len(paragraph) <= chunk_size:
            current_chunk += "\n" + paragraph
        else:
            if current_chunk.strip():
                chunks.append(current_chunk.strip())

            overlap = current_chunk[-100:] if current_chunk else ""
            current_chunk = overlap + "\n" + paragraph

    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks


def ingest_documents():
    """Load, chunk, embed and store documents in ChromaDB."""

    print("Loading documents...")

    documents = load_documents()

    if not documents:
        raise ValueError(
            f"No .txt documents found in {DOCUMENTS_DIR}"
        )

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    collection = client.get_or_create_collection(
        name="support_knowledge",
        metadata={"hnsw:space": "cosine"}
    )

    all_chunks = []
    all_ids = []
    all_metadata = []

    for document in documents:
        chunks = split_into_chunks(document["text"])

        for index, chunk in enumerate(chunks):
            all_chunks.append(chunk)
            all_ids.append(
                f"{document['filename']}_{index}"
            )
            all_metadata.append({
                "source": document["filename"],
                "chunk_index": index
            })

    print(f"Creating embeddings for {len(all_chunks)} chunks...")

    # ChromaDB's built-in ONNX embedding function
    # automatically converts documents into vectors.
    collection.upsert(
        ids=all_ids,
        documents=all_chunks,
        metadatas=all_metadata
    )

    print("\nIngestion completed!")
    print(f"Documents processed: {len(documents)}")
    print(f"Chunks stored: {len(all_chunks)}")
    print(f"Database location: {CHROMA_DIR}")


if __name__ == "__main__":
    ingest_documents()
