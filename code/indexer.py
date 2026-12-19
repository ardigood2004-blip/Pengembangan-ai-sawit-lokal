"""Membaca dokumen pengetahuan -> memecah -> embedding -> simpan indeks JSON.

Bersifat inkremental: hanya file baru atau berubah (hash MD5 berbeda) yang di-embed ulang.
"""
from datetime import datetime
import hashlib
import json
from pathlib import Path
from config import KB_DIR, INDEX_FILE, CHUNK_SIZE, CHUNK_OVERLAP
import ollama_client


def _split_long_paragraph(paragraph: str, size: int, overlap: int) -> list[str]:
    """Pecah paragraf yang melebihi batas karakter agar tidak menjadi satu chunk terlalu besar."""
    if len(paragraph) <= size:
        return [paragraph]
    parts = []
    start = 0
    step = max(1, size - overlap)
    while start < len(paragraph):
        end = start + size
        chunk = paragraph[start:end].strip()
        if chunk:
            parts.append(chunk)
        if end >= len(paragraph):
            break
        start += step
    return parts


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Pecah teks per paragraf lalu gabungkan hingga mendekati 'size' karakter."""
    raw_paragraphs = [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]
    paragraphs: list[str] = []
    for p in raw_paragraphs:
        paragraphs.extend(_split_long_paragraph(p, size, overlap))

    chunks: list[str] = []
    current = ""
    for p in paragraphs:
        if not current:
            current = p
        elif len(current) + len(p) + 2 <= size:
            current = f"{current}\n\n{p}".strip()
        else:
            chunks.append(current)
            tail = current[-overlap:] if overlap > 0 else ""
            candidate = f"{tail}\n\n{p}".strip() if tail else p
            if len(candidate) <= size * 1.25:
                current = candidate
            else:
                current = p
    if current:
        chunks.append(current)
    return chunks


def list_kb_files() -> list[Path]:
    """Daftar seluruh dokumen .md dan .txt di folder knowledge/."""
    KB_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(list(KB_DIR.glob("*.md")) + list(KB_DIR.glob("*.txt")), key=lambda p: p.name.lower())


def file_hash(path: Path) -> str:
    """Hitung hash MD5 dari isi berkas."""
    return hashlib.md5(path.read_bytes()).hexdigest()


def load_index() -> dict:
    """Muat indeks dari disk. Jika belum ada atau rusak, kembalikan struktur kosong."""
    if INDEX_FILE.exists():
        try:
            data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "files" in data and "chunks" in data:
                return data
        except (json.JSONDecodeError, OSError):
            pass
    return {"files": {}, "chunks": []}


def get_index_stats() -> dict:
    """Ringkasan status indeks dibanding berkas yang ada di folder knowledge/."""
    index = load_index()
    files = list_kb_files()
    current_hashes = {f.name: file_hash(f) for f in files}
    indexed_files = index.get("files", {})

    pending_files = [
        name for name, h in current_hashes.items() if indexed_files.get(name) != h
    ]
    removed_files = [name for name in indexed_files if name not in current_hashes]
    updated_at = None
    if INDEX_FILE.exists():
        updated_at = datetime.fromtimestamp(INDEX_FILE.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

    return {
        "index_exists": INDEX_FILE.exists(),
        "total_kb_files": len(files),
        "indexed_files": len(indexed_files),
        "total_chunks": len(index.get("chunks", [])),
        "pending_files": pending_files,
        "removed_files": removed_files,
        "is_synced": not pending_files and not removed_files and INDEX_FILE.exists(),
        "updated_at": updated_at,
    }


def _save_index_atomic(index: dict) -> None:
    """Simpan indeks secara atomik agar aman dibaca saat watcher/API aktif."""
    INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp_file = INDEX_FILE.with_suffix(".json.tmp")
    tmp_file.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    tmp_file.replace(INDEX_FILE)


def build_index(embed_fn=None, verbose: bool = True) -> dict:
    """Bangun/perbarui indeks. Parameter embed_fn dapat diganti saat pengujian."""
    embed_fn = embed_fn or ollama_client.embed
    index = load_index()
    files = list_kb_files()
    names = {f.name for f in files}

    # Hapus chunk milik dokumen yang sudah tidak ada di folder knowledge/
    before_chunks = len(index["chunks"])
    index["chunks"] = [c for c in index["chunks"] if c["source"] in names]
    index["files"] = {k: v for k, v in index["files"].items() if k in names}
    removed = before_chunks != len(index["chunks"])

    changed = 0
    for f in files:
        h = file_hash(f)
        if index["files"].get(f.name) == h:
            continue  # tidak berubah -> lewati

        index["chunks"] = [c for c in index["chunks"] if c["source"] != f.name]
        text = f.read_text(encoding="utf-8", errors="replace")
        parts = split_text(text)
        if parts:
            vectors = embed_fn(parts)
            for i, (t, v) in enumerate(zip(parts, vectors)):
                index["chunks"].append({"source": f.name, "id": i, "text": t, "vector": v})
        index["files"][f.name] = h
        changed += 1
        if verbose:
            print(f"[index] {f.name}: {len(parts)} potongan")

    if changed > 0 or removed or not INDEX_FILE.exists():
        _save_index_atomic(index)

    if verbose:
        print(f"[index] selesai: {changed} file diperbarui, total {len(index['chunks'])} potongan")
    return index


if __name__ == "__main__":
    build_index()
