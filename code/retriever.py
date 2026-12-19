"""Pencarian semantik hibrida: cosine similarity + kecocokan kata kunci domain Indonesia."""
import re
import numpy as np
from config import TOP_K, MIN_SCORE
from indexer import load_index
import ollama_client

_STOPWORDS = {
    "apa", "apakah", "itu", "ini", "dan", "atau", "yang", "di", "ke", "dari",
    "untuk", "pada", "dengan", "adalah", "bagaimana", "cara", "kapan", "sebaiknya",
    "berapa", "perbedaan", "beda", "antara", "sebutkan", "jelaskan", "mana", "bila",
    "jika", "saat", "saya", "anda", "kita", "hari", "per", "lebih", "tidak", "ada",
}


def _tokenize(text: str) -> set[str]:
    """Ekstrak kata kunci huruf/angka (min 2 karakter) tanpa stopword umum."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if len(t) >= 2 and t not in _STOPWORDS}


def search(
    query: str,
    top_k: int = TOP_K,
    embed_fn=None,
    index: dict | None = None,
    min_score: float = MIN_SCORE,
) -> list[dict]:
    """Cari potongan dokumen paling relevan menggunakan vektor + bobot kata kunci."""
    if not query or not query.strip():
        return []
    embed_fn = embed_fn or ollama_client.embed
    index = index if index is not None else load_index()
    chunks = index.get("chunks", [])
    if not chunks:
        return []

    q = np.array(embed_fn([query])[0], dtype=float)
    compatible_chunks = [c for c in chunks if len(c.get("vector", [])) == len(q)]
    if not compatible_chunks:
        return []

    m = np.array([c["vector"] for c in compatible_chunks], dtype=float)
    vec_scores = (m @ q) / (np.linalg.norm(m, axis=1) * np.linalg.norm(q) + 1e-9)

    q_tokens = _tokenize(query)
    scored = []
    for i, c in enumerate(compatible_chunks):
        v_score = float(vec_scores[i])
        if v_score < min_score:
            continue
        if q_tokens:
            c_tokens = _tokenize(c["text"])
            overlap = sum(1 for t in q_tokens if t in c_tokens) / len(q_tokens)
            # Beri bonus saat istilah domain muncul persis di potongan dokumen
            rank_score = v_score + (0.25 * overlap)
        else:
            rank_score = v_score
        scored.append((rank_score, v_score, c))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "score": float(v_score),
            "source": c["source"],
            "id": c["id"],
            "text": c["text"],
        }
        for _, v_score, c in scored[:top_k]
    ]
