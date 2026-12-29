import sys
from pathlib import Path

# Add the backend directory to Python's import path.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

import json
import time

from ollama import chat

from app.services.retrieval import retrieve_context
from app.services.ollama_service import (
    MODEL_NAME,
    SYSTEM_PROMPT,
    VERIFIER_PROMPT,
)


QUESTIONS = [
    "How can I track my order?",
    "What are the shipping charges?",
]


def diagnose(question):

    print("\n" + "=" * 75)
    print("QUESTION:", question)
    print("=" * 75)

    # STEP 1: Retrieval
    print("\n[STEP 1] RETRIEVAL")

    chunks = retrieve_context(question, n_results=3)

    if not chunks:
        print("No relevant chunks returned.")
        print("The request was rejected at the retrieval stage.")
        return

    context_parts = []

    for index, chunk in enumerate(chunks, start=1):

        print(f"\nDocument {index}:")
        print("Source:", chunk["source"])
        print("Distance:", round(chunk["distance"], 4))
        print("Content:", chunk["content"])

        context_parts.append(
            f"""
[Document {index}]
Source: {chunk['source']}
Content:
{chunk['content']}
"""
        )

    context = "\n".join(context_parts)

    # STEP 2: Answer generation
    print("\n[STEP 2] ANSWER GENERATION")

    start = time.time()

    try:
        generation = chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": (
                        "Answer using only the reference documents.\n\n"
                        f"REFERENCE DOCUMENTS:\n{context}\n\n"
                        f"CUSTOMER QUESTION:\n{question}"
                    )
                }
            ],
            options={"temperature": 0}
        )

        answer = generation.message.content.strip()

        print("Generated answer:")
        print(answer)
        print("Generation time:", round(time.time() - start, 2), "seconds")

    except Exception as error:
        print("Generation error:", repr(error))
        return

    # STEP 3: Verification
    print("\n[STEP 3] ANSWER VERIFICATION")

    start = time.time()

    try:
        verification = chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": VERIFIER_PROMPT
                },
                {
                    "role": "user",
                    "content": (
                        f"REFERENCE EVIDENCE:\n{context}\n\n"
                        f"PROPOSED ANSWER:\n{answer}"
                    )
                }
            ],
            format="json",
            options={"temperature": 0}
        )

        raw_result = verification.message.content

        print("Raw verifier response:")
        print(raw_result)

        print("Verification time:", round(time.time() - start, 2), "seconds")

        try:
            parsed = json.loads(raw_result)

            print("\nParsed verifier result:")
            print(json.dumps(parsed, indent=2))

            print(
                "\nFINAL DECISION:",
                "APPROVED"
                if parsed.get("supported") is True
                else "REJECTED"
            )

        except json.JSONDecodeError:
            print("\nVerifier returned invalid JSON.")

    except Exception as error:
        print("Verification error:", repr(error))


if __name__ == "__main__":

    for question in QUESTIONS:
        diagnose(question)
