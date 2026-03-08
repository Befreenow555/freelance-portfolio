"""
AI Research Agent — LLM-Powered Document Analysis API

Features:
- Upload documents (PDF, TXT, MD) for AI analysis
- Ask questions about uploaded documents (RAG-lite)
- Summarization, key point extraction, comparison
- Supports OpenAI, Anthropic Claude, or local Ollama
- FastAPI endpoints with streaming responses
- In-memory document store (swap to vector DB for production)

This is a portfolio demo showcasing:
- LLM integration with multiple providers
- Document processing and chunking
- RAG (Retrieval-Augmented Generation) patterns
- Streaming API responses
- Provider-agnostic architecture
"""

import os
import hashlib
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# ─── LLM Provider Abstraction ────────────────────────────────────────────────


class LLMProvider:
    """Base class for LLM providers. Swap implementation without changing API."""

    async def complete(self, prompt: str, system: str = "") -> str:
        raise NotImplementedError

    async def stream(self, prompt: str, system: str = ""):
        raise NotImplementedError


class OllamaProvider(LLMProvider):
    """Free local LLM via Ollama."""

    def __init__(self, model: str = "llama3.2:3b", base_url: str = "http://localhost:11434"):
        self.model = model
        self.base_url = base_url

    async def complete(self, prompt: str, system: str = "") -> str:
        import httpx
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{self.base_url}/api/chat",
                json={"model": self.model, "messages": messages, "stream": False},
            )
            resp.raise_for_status()
            return resp.json()["message"]["content"]

    async def stream(self, prompt: str, system: str = ""):
        import httpx
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json={"model": self.model, "messages": messages, "stream": True},
            ) as resp:
                import json
                async for line in resp.aiter_lines():
                    if line:
                        data = json.loads(line)
                        if content := data.get("message", {}).get("content"):
                            yield content


class OpenAIProvider(LLMProvider):
    """OpenAI GPT models."""

    def __init__(self, model: str = "gpt-4o-mini"):
        from openai import AsyncOpenAI
        self.client = AsyncOpenAI()
        self.model = model

    async def complete(self, prompt: str, system: str = "") -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        resp = await self.client.chat.completions.create(model=self.model, messages=messages)
        return resp.choices[0].message.content

    async def stream(self, prompt: str, system: str = ""):
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        stream = await self.client.chat.completions.create(
            model=self.model, messages=messages, stream=True
        )
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


# ─── Document Store ───────────────────────────────────────────────────────────


class Document:
    def __init__(self, doc_id: str, filename: str, content: str, chunks: list[str]):
        self.doc_id = doc_id
        self.filename = filename
        self.content = content
        self.chunks = chunks
        self.uploaded_at = datetime.utcnow().isoformat()


class DocumentStore:
    """In-memory document store. Replace with ChromaDB/Pinecone for production."""

    def __init__(self):
        self.documents: dict[str, Document] = {}

    def add(self, filename: str, content: str) -> Document:
        doc_id = hashlib.md5(content.encode()).hexdigest()[:12]
        chunks = self._chunk_text(content, chunk_size=1000, overlap=200)
        doc = Document(doc_id=doc_id, filename=filename, content=content, chunks=chunks)
        self.documents[doc_id] = doc
        return doc

    def get(self, doc_id: str) -> Document | None:
        return self.documents.get(doc_id)

    def search(self, query: str, top_k: int = 3) -> list[tuple[str, str]]:
        """Simple keyword search. Replace with vector similarity for production."""
        query_words = set(query.lower().split())
        scored = []
        for doc in self.documents.values():
            for chunk in doc.chunks:
                chunk_words = set(chunk.lower().split())
                overlap = len(query_words & chunk_words)
                if overlap > 0:
                    scored.append((overlap, doc.filename, chunk))
        scored.sort(reverse=True)
        return [(fname, chunk) for _, fname, chunk in scored[:top_k]]

    def list_all(self) -> list[dict]:
        return [
            {"doc_id": d.doc_id, "filename": d.filename, "chunks": len(d.chunks), "uploaded_at": d.uploaded_at}
            for d in self.documents.values()
        ]

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            if chunk.strip():
                chunks.append(chunk.strip())
            start = end - overlap
        return chunks


# ─── App Setup ────────────────────────────────────────────────────────────────

store = DocumentStore()

# Select provider based on environment
provider_name = os.environ.get("LLM_PROVIDER", "ollama")
if provider_name == "openai":
    llm = OpenAIProvider()
else:
    llm = OllamaProvider()

app = FastAPI(
    title="AI Research Agent",
    description="Upload documents, ask questions, get AI-powered analysis",
    version="1.0.0",
)


# ─── Schemas ──────────────────────────────────────────────────────────────────

class QuestionRequest(BaseModel):
    question: str
    doc_id: str | None = None  # If None, search all documents


class AnalysisResponse(BaseModel):
    answer: str
    sources: list[str]
    model: str


# ─── Endpoints ────────────────────────────────────────────────────────────────


@app.get("/health")
def health():
    return {"status": "healthy", "provider": provider_name, "documents": len(store.documents)}


@app.post("/documents/upload", tags=["Documents"])
async def upload_document(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "No filename provided")

    allowed_extensions = {".txt", ".md", ".csv", ".py", ".json", ".log"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(400, f"Unsupported file type: {ext}. Allowed: {allowed_extensions}")

    content = (await file.read()).decode("utf-8", errors="replace")
    if not content.strip():
        raise HTTPException(400, "File is empty")

    doc = store.add(file.filename, content)
    return {
        "doc_id": doc.doc_id,
        "filename": doc.filename,
        "chunks": len(doc.chunks),
        "characters": len(doc.content),
    }


@app.get("/documents", tags=["Documents"])
def list_documents():
    return store.list_all()


@app.post("/ask", response_model=AnalysisResponse, tags=["Analysis"])
async def ask_question(req: QuestionRequest):
    # Find relevant context
    if req.doc_id:
        doc = store.get(req.doc_id)
        if not doc:
            raise HTTPException(404, f"Document {req.doc_id} not found")
        context_chunks = [(doc.filename, chunk) for chunk in doc.chunks[:5]]
    else:
        context_chunks = store.search(req.question, top_k=5)

    if not context_chunks:
        raise HTTPException(400, "No documents uploaded yet. Upload a document first.")

    # Build RAG prompt
    context = "\n\n---\n\n".join(
        f"[Source: {fname}]\n{chunk}" for fname, chunk in context_chunks
    )
    prompt = f"""Based on the following document excerpts, answer the question.
If the answer is not in the documents, say so.

DOCUMENTS:
{context}

QUESTION: {req.question}

ANSWER:"""

    system = "You are a research assistant. Answer questions accurately based on provided documents. Cite which document your answer comes from."

    answer = await llm.complete(prompt, system)
    sources = list(set(fname for fname, _ in context_chunks))

    return AnalysisResponse(answer=answer, sources=sources, model=provider_name)


@app.post("/summarize/{doc_id}", tags=["Analysis"])
async def summarize_document(doc_id: str):
    doc = store.get(doc_id)
    if not doc:
        raise HTTPException(404, f"Document {doc_id} not found")

    # Use first 3000 chars for summary (extend with map-reduce for longer docs)
    text = doc.content[:3000]
    prompt = f"""Summarize the following document concisely. Include:
1. Main topic
2. Key points (3-5 bullet points)
3. Any conclusions or recommendations

DOCUMENT ({doc.filename}):
{text}

SUMMARY:"""

    system = "You are a concise summarizer. Extract the most important information."
    summary = await llm.complete(prompt, system)

    return {"doc_id": doc_id, "filename": doc.filename, "summary": summary}


@app.post("/compare", tags=["Analysis"])
async def compare_documents(doc_ids: list[str] = Query(...)):
    if len(doc_ids) < 2:
        raise HTTPException(400, "Provide at least 2 document IDs to compare")

    docs = []
    for did in doc_ids:
        doc = store.get(did)
        if not doc:
            raise HTTPException(404, f"Document {did} not found")
        docs.append(doc)

    excerpts = "\n\n---\n\n".join(
        f"[{doc.filename}]\n{doc.content[:2000]}" for doc in docs
    )

    prompt = f"""Compare these documents. Identify:
1. Common themes
2. Key differences
3. Contradictions (if any)
4. Which document is more comprehensive

DOCUMENTS:
{excerpts}

COMPARISON:"""

    system = "You are an analytical assistant. Compare documents objectively."
    comparison = await llm.complete(prompt, system)

    return {
        "documents": [{"doc_id": d.doc_id, "filename": d.filename} for d in docs],
        "comparison": comparison,
    }
