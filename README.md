# Support Chatbot with Guardrails

A locally running, retrieval-augmented customer-support chatbot built with **FastAPI, ChromaDB, and Ollama**. It retrieves answers from a curated knowledge base, applies evidence checks, and uses safe fallbacks when information is missing or a question is outside the available documentation.

> **Project status:** Learning / prototype project. The included TechStore policies are fictional sample data. This project is not connected to a real order-management system and cannot look up live customer orders.

## Features

- **Retrieval-augmented generation (RAG):** answers customer questions using local policy documents instead of relying only on model knowledge.
- **Document ingestion:** reads text files, splits them into overlapping chunks, and stores them in a persistent ChromaDB collection.
- **Local embeddings:** uses ChromaDB's built-in `DefaultEmbeddingFunction` (ONNX).
- **Semantic retrieval:** ranks knowledge chunks by cosine distance and applies an experimental similarity threshold.
- **Targeted query expansion:** adds an alternative search phrase for supported order-delivery questions.
- **Local LLM:** generates responses with Ollama and `llama3.2:3b`.
- **Answer verification:** asks a second LLM call to check generated answers against retrieved evidence; verification fails closed on errors or invalid JSON.
- **Evidence-based missing-policy response:** uses a deterministic response when the retrieved policy explicitly says estimated delivery timelines are unspecified.
- **API validation:** FastAPI/Pydantic validates customer messages (1–2,000 characters).
- **Automated tests:** pytest tests for API behavior, retrieval, guardrails, input validation, and missing-policy handling.

## Architecture

```text
Customer
   |
   v
FastAPI POST /chat
   |
   v
Input validation (Pydantic)
   |
   v
Query expansion (targeted delivery wording)
   |
   v
ChromaDB semantic retrieval
   |
   +---- No relevant evidence ----------------> Safe fallback
   |
   v
Retrieved policy context
   |
   +---- Explicitly documented missing delivery timeline
   |                                         |
   |                                         v
   |                              Deterministic safe response
   |
   v
Ollama (llama3.2:3b) answer generation
   |
   v
LLM evidence verification
   |
   +---- Unsupported / verifier error -------> Safe fallback
   |
   v
Customer response
```

### Main components

| Component | Responsibility |
|---|---|
| FastAPI | Exposes health and chat endpoints |
| ChromaDB | Stores and searches document embeddings |
| DefaultEmbeddingFunction | Creates local text embeddings |
| Ollama | Runs the local `llama3.2:3b` model |
| Retrieval service | Query expansion, similarity search, and threshold filtering |
| Guardrail service | Prompt boundaries, evidence verification, and safe fallback |
| pytest | Automated regression tests |

## Repository structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   └── services/
│   │       ├── ingestion.py
│   │       ├── retrieval.py
│   │       └── ollama_service.py
│   ├── scripts/
│   │   ├── diagnose_guardrails.py
│   │   └── test_real_guardrails.py
│   └── tests/
│       ├── test_chat_api.py
│       ├── test_guardrails.py
│       ├── test_input_validation.py
│       ├── test_missing_policy.py
│       └── test_retrieval.py
├── data/
│   └── raw/
│       ├── company_info.txt
│       ├── customer_support.txt
│       ├── order_tracking.txt
│       ├── payment_policy.txt
│       ├── refund_policy.txt
│       ├── returns_policy.txt
│       └── shipping_policy.txt
├── .gitignore
└── README.md
```

The ChromaDB persistence directory is generated locally at `data/chroma/` and is excluded from Git.

## Prerequisites

- Python **3.13** (the project was developed and tested with Python 3.13.17)
- [Ollama](https://ollama.com/) installed and running
- Git

## Setup

Run these commands in PowerShell from the cloned repository directory.

### 1. Clone the repository

```powershell
git clone https://github.com/purus-soul/support-chatbot-with-guardrails.git
cd support-chatbot-with-guardrails
```

### 2. Create and activate a virtual environment

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the Python executable directly or adjust the execution policy for your user according to your organization's security guidance.

### 3. Install Python dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Download the local Ollama model

Make sure Ollama is installed and running, then execute:

```powershell
ollama pull llama3.2:3b
ollama list
```

The application expects the model name `llama3.2:3b`.

### 5. Build the local knowledge base

From the repository root:

```powershell
cd backend
python -m app.services.ingestion
```

This reads the `data/raw/*.txt` files, chunks the text, creates embeddings with ChromaDB's default embedding function, and persists the collection under `data/chroma/`.

Run ingestion again after changing the source documents.

## Run the API

From the `backend` directory, with the virtual environment active and Ollama running:

```powershell
uvicorn app.main:app --reload
```

The API is available at:

- Root: http://127.0.0.1:8000/
- Health: http://127.0.0.1:8000/health
- Interactive API docs: http://127.0.0.1:8000/docs

## API usage

### Health check

```http
GET /health
```

Example response:

```json
{
  "status": "healthy",
  "application": "Support Chatbot"
}
```

### Send a chat message

```http
POST /chat
Content-Type: application/json
```

Request:

```json
{
  "message": "How can I track my order?"
}
```

Example response (wording may vary):

```json
{
  "question": "How can I track my order?",
  "answer": "You can check the My Orders section in your account. Tracking information becomes available after your order is shipped.",
  "model": "llama3.2:3b"
}
```

Messages must contain 1–2,000 characters. The service rejects blank messages and returns a safe fallback when relevant evidence is unavailable.

## Run tests

From the repository's `backend/` directory:

```powershell
python -m pytest tests -v
```

The current development test suite contains **22 tests** covering:

- API root and health endpoints
- Valid, empty, missing, and oversized messages
- API error handling
- Retrieval success and rejection
- LLM verifier acceptance, rejection, and invalid JSON
- Prompt/answer guardrail behavior
- Explicitly missing delivery-policy information

The 22-test result is the latest result recorded during development; run the suite in your own environment to verify the current checkout.

## Real-model guardrail checks

With Ollama running, the API server started, and the knowledge base ingested, open a second terminal in `backend/` and run:

```powershell
python scripts/test_real_guardrails.py
```

The script exercises supported questions, missing policy information, prompt-injection input, and an out-of-scope question. It writes `real_guardrail_test_results.json`, which is excluded from Git.

## Current limitations and security notes

- The TechStore documents are fictional sample policies, not a real company's policies.
- There is no authentication, authorization, rate limiting, or connection to an order database.
- The chatbot cannot retrieve live order status or customer records.
- The retrieval threshold (`0.65`) is experimental and specific to the current sample knowledge base; it requires evaluation against a broader dataset.
- Query expansion currently contains a targeted rule for order-delivery wording, not a general query-rewriting system.
- The deterministic missing-delivery response handles one documented policy case; it is not a universal missing-information engine.
- LLM verification is a probabilistic check, not a security proof. Prompt injection and unsafe output defenses require broader adversarial testing.
- Do not place real customer data, credentials, API keys, or confidential documents in the sample knowledge base.

## Roadmap

- [ ] Expand adversarial prompt-injection tests, including malicious instructions embedded in retrieved documents.
- [ ] Build a retrieval evaluation dataset and measure retrieval quality.
- [ ] Evaluate answer faithfulness and unsupported-claim rates.
- [ ] Measure retrieval, generation, verification, and end-to-end latency.
- [ ] Add structured logging, rate limiting, and authentication.
- [ ] Add a frontend for customer conversations.
- [ ] Replace sample policies with a versioned, validated knowledge source for a realistic deployment.

## Learning outcomes

This project provides hands-on practice with Python backend development, REST APIs, document preprocessing, embeddings, vector databases, semantic search, RAG pipelines, local LLM inference, prompt boundaries, evidence-based response handling, automated testing, and Git/GitHub workflows.

## License

No license has been added yet. Until a license is selected, normal copyright restrictions apply to reuse of this repository.

## Security Evaluation

See [Security Evaluation](docs/SECURITY_EVALUATION.md) for the implemented security controls, test results, indirect prompt-injection experiment, and known limitations.
