"""Automation C: REST API AI Sawit Lokal agar n8n atau aplikasi lain dapat mengakses AI lokal.

Jalankan dari folder code/:
    uvicorn api:app --port 8000
Dokumentasi interaktif Swagger: http://localhost:8000/docs
"""
from pathlib import Path
import sys

# Pastikan modul di folder code/ tetap terbaca saat dijalankan dari root proyek
_CODE_DIR = str(Path(__file__).resolve().parent)
if _CODE_DIR not in sys.path:
    sys.path.insert(0, _CODE_DIR)

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from config import LLM_MODEL, EMBED_MODEL
import ollama_client
import indexer
from rag import ask
import weekly_report

app = FastAPI(
    title="AI Sawit Lokal API",
    description="REST API lokal berbasis RAG (Ollama) untuk chatbot sawit, re-indexing, dan laporan mingguan.",
    version="1.0.0",
)


class Question(BaseModel):
    question: str = Field(..., min_length=1, description="Pertanyaan tentang kelapa sawit.")


@app.get("/")
def root():
    return {
        "service": "AI Sawit Lokal API",
        "status": "running",
        "docs": "/docs",
        "endpoints": ["POST /ask", "POST /reindex", "POST /report"],
    }


@app.get("/health")
def health():
    stats = indexer.get_index_stats()
    return {
        "ollama_alive": ollama_client.is_alive(),
        "llm_model": LLM_MODEL,
        "embed_model": EMBED_MODEL,
        "index_chunks": stats["total_chunks"],
        "index_synced": stats["is_synced"],
    }


@app.post("/ask")
def ask_endpoint(body: Question):
    if not ollama_client.is_alive():
        raise HTTPException(
            status_code=503,
            detail="Ollama belum berjalan. Jalankan aplikasi Ollama atau 'ollama serve'.",
        )
    try:
        answer, sources = ask(body.question)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal memproses pertanyaan: {exc}") from exc

    return {
        "answer": answer,
        "sources": [
            {"file": s["source"], "score": round(s["score"], 3), "text": s["text"]}
            for s in sources
        ],
    }


@app.post("/reindex")
def reindex():
    if not ollama_client.is_alive():
        raise HTTPException(
            status_code=503,
            detail="Ollama belum berjalan. Tidak dapat membuat embedding indeks.",
        )
    try:
        idx = indexer.build_index(verbose=False)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal memperbarui indeks: {exc}") from exc

    return {
        "status": "ok",
        "files": len(idx.get("files", {})),
        "chunks": len(idx.get("chunks", [])),
    }


@app.post("/report")
def report():
    try:
        out_path = weekly_report.main()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal membuat laporan: {exc}") from exc

    return {"status": "ok", "file": str(out_path)}
