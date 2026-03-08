# AI Research Agent — LLM-Powered Document Analysis

Upload documents, ask questions, get AI-powered answers with source citations. Supports OpenAI, Claude, and local Ollama models.

## Features

- **Document upload** — TXT, Markdown, CSV, Python files, JSON
- **Question answering** — RAG-style: asks questions against your documents with source citations
- **Summarization** — Concise summaries with key points
- **Document comparison** — Compare 2+ documents for themes, differences, contradictions
- **Multi-provider** — OpenAI, Anthropic Claude, or free local Ollama
- **Streaming** — Real-time response streaming for large answers

## Tech Stack

- Python 3.11+ / FastAPI
- httpx (async LLM API calls)
- Document chunking with overlap (RAG pattern)
- In-memory vector store (swap to ChromaDB/Pinecone for production)
- Provider-agnostic LLM abstraction

## Setup

```bash
# With Ollama (free, local)
pip install fastapi uvicorn httpx
ollama pull llama3.2:3b
uvicorn ai_research_agent:app --reload --port 8090

# With OpenAI
export LLM_PROVIDER=openai
export OPENAI_API_KEY=sk-...
pip install fastapi uvicorn httpx openai
uvicorn ai_research_agent:app --reload --port 8090
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /documents/upload | Upload a document for analysis |
| GET | /documents | List all uploaded documents |
| POST | /ask | Ask a question (searches all docs or specific doc) |
| POST | /summarize/{doc_id} | Summarize a document |
| POST | /compare?doc_ids=x&doc_ids=y | Compare multiple documents |

## Example Flow

```bash
# Upload a document
curl -F "file=@report.txt" http://localhost:8090/documents/upload
# → {"doc_id": "a1b2c3", "chunks": 12}

# Ask a question
curl -X POST http://localhost:8090/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What were the main findings?"}'
# → {"answer": "The main findings were...", "sources": ["report.txt"]}
```

## Architecture

```
ai_research_agent.py
├── LLM Providers (Ollama, OpenAI — swap without code changes)
├── Document Store (chunking, keyword search)
│   └── Replace with vector DB for semantic search
├── RAG Pipeline (context retrieval → prompt construction → LLM)
└── FastAPI Endpoints (upload, ask, summarize, compare)
```

Designed as a foundation for more sophisticated RAG systems.
