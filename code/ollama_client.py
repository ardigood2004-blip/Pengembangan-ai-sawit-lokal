"""Pembungkus sederhana untuk REST API Ollama (berjalan 100% lokal)."""
import json
import requests
from config import OLLAMA_URL, LLM_MODEL, EMBED_MODEL, LLM_TEMPERATURE


def embed(texts: list[str]) -> list[list[float]]:
    """Ubah daftar teks menjadi vektor embedding melalui Ollama."""
    if not texts:
        return []
    r = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": texts},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["embeddings"]


def chat(messages: list[dict], stream: bool = False, temperature: float | None = None):
    """Kirim percakapan ke LLM lokal. Jika stream=True, mengembalikan generator teks."""
    temp = LLM_TEMPERATURE if temperature is None else temperature
    payload = {
        "model": LLM_MODEL,
        "messages": messages,
        "stream": stream,
        "options": {"temperature": temp},
    }
    if not stream:
        r = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=300)
        r.raise_for_status()
        return r.json()["message"]["content"]
    return _stream(payload)


def _stream(payload: dict):
    """Generator potongan teks streaming dari Ollama."""
    with requests.post(
        f"{OLLAMA_URL}/api/chat",
        json=payload,
        stream=True,
        timeout=300,
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            if not data.get("done"):
                chunk = data.get("message", {}).get("content", "")
                if chunk:
                    yield chunk


def is_alive() -> bool:
    """Cek apakah layanan Ollama sedang aktif."""
    try:
        return requests.get(OLLAMA_URL, timeout=2).status_code == 200
    except requests.RequestException:
        return False


def list_models() -> list[str]:
    """Ambil daftar nama model yang tersedia di Ollama lokal."""
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        r.raise_for_status()
        return [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
    except requests.RequestException:
        return []
