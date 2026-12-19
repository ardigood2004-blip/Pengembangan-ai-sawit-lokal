"""RAG: ambil konteks dari basis pengetahuan lalu minta LLM lokal menjawab."""
import ollama_client
from retriever import search

NOT_FOUND_MESSAGE = (
    "Maaf, informasi tersebut belum tersedia di basis pengetahuan saat ini. "
    "Silakan tambahkan dokumen rujukan yang sesuai atau konsultasikan langsung "
    "dengan agronom kebun."
)

SYSTEM_PROMPT = (
    "Kamu adalah Asisten Sawit, asisten pakar budidaya dan pengelolaan kelapa sawit. "
    "Selalu jawab dalam bahasa Indonesia yang jelas, sopan, dan ringkas. "
    "Gunakan HANYA fakta yang tertulis secara eksplisit di dalam bagian KONTEKS. "
    "JANGAN menggunakan pengetahuan di luar KONTEKS, JANGAN menebak, dan JANGAN mengarang angka "
    "(termasuk angka harga CPO hari ini atau angka dosis pupuk per pokok/hektar). "
    "Jika jawaban atau angka spesifik yang diminta tidak tertulis di KONTEKS, katakan dengan jelas "
    "bahwa informasi tersebut belum tersedia di basis pengetahuan dan sarankan berkonsultasi "
    "dengan agronom kebun serta analisis daun/tanah bila terkait pemupukan."
)


def build_messages(question: str, contexts: list[dict], history: list[dict] | None = None) -> list[dict]:
    """Susun daftar pesan (system + riwayat singkat + konteks + pertanyaan)."""
    ctx = "\n\n".join(
        f"[{i + 1}] ({c['source']}) {c['text']}" for i, c in enumerate(contexts)
    )
    user = f"KONTEKS:\n{ctx or '(kosong)'}\n\nPERTANYAAN: {question}"
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in (history or [])[-4:]:
        if item.get("role") in ("user", "assistant") and item.get("content"):
            msgs.append({"role": item["role"], "content": item["content"]})
    msgs.append({"role": "user", "content": user})
    return msgs


def _yield_text(text: str):
    """Generator sederhana untuk mengembalikan pesan statis dalam mode streaming."""
    yield text


def ask(question: str, history: list[dict] | None = None, stream: bool = False):
    """Jawab pertanyaan menggunakan RAG. Mengembalikan (jawaban/generator, daftar sumber)."""
    contexts = search(question)
    if not contexts:
        if stream:
            return _yield_text(NOT_FOUND_MESSAGE), []
        return NOT_FOUND_MESSAGE, []

    messages = build_messages(question, contexts, history)
    answer = ollama_client.chat(messages, stream=stream)
    return answer, contexts
