"""Automation A: pantau folder knowledge/, otomatis re-index saat ada file baru/berubah/dihapus.

Jalankan dari folder code/:
    python watcher.py
Tekan Ctrl+C untuk berhenti.
"""
import time
from config import KB_DIR, WATCH_INTERVAL
import indexer


def snapshot() -> dict[str, tuple[float, int]]:
    """Ambil potret nama file, waktu modifikasi, dan ukuran file .md/.txt."""
    KB_DIR.mkdir(parents=True, exist_ok=True)
    return {
        f.name: (f.stat().st_mtime, f.stat().st_size)
        for f in KB_DIR.glob("*")
        if f.is_file() and f.suffix.lower() in (".md", ".txt")
    }


def main(interval: int = WATCH_INTERVAL) -> None:
    print(f"[watcher] memantau {KB_DIR} setiap {interval} detik. Ctrl+C untuk berhenti.")
    last: dict[str, tuple[float, int]] | None = None
    try:
        while True:
            now = snapshot()
            if last is None or now != last:
                if last is not None:
                    added = sorted(set(now) - set(last))
                    removed = sorted(set(last) - set(now))
                    modified = sorted(k for k in set(now) & set(last) if now[k] != last[k])
                    print(
                        f"[watcher] perubahan terdeteksi -> "
                        f"baru={added}, diubah={modified}, dihapus={removed}"
                    )
                else:
                    print("[watcher] sinkronisasi awal indeks...")
                try:
                    indexer.build_index()
                    last = now
                except Exception as exc:
                    # Jangan hentikan watcher bila Ollama sementara belum aktif
                    print(f"[watcher] gagal memperbarui indeks: {exc}")
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[watcher] dihentikan oleh pengguna.")


if __name__ == "__main__":
    main()
