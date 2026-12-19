# AI Sawit Lokal

Aplikasi **AI Sawit Lokal** berbasis **RAG (Retrieval-Augmented Generation)** yang berjalan 100% lokal di komputer menggunakan **Python**, **Ollama** (`qwen2.5:3b` dan `nomic-embed-text`), **Streamlit**, **FastAPI**, **Pandas**, **Plotly**, dan dokumentasi integrasi **n8n + Telegram**.

Proyek ini disusun mengikuti *Modul Praktikum: Membangun AI Lokal Sederhana tentang Kelapa Sawit*.

> **Catatan Nama Folder:** Di komputer ini folder proyek bernama `D:\ai-sawit-local` (mengikuti workspace yang sudah ada tanpa menghapus atau mengganti folder).

---

## Fitur Utama

1. **Tanya AI (Chatbot RAG Bahasa Indonesia)**
   - Menjawab berdasarkan dokumen di folder `knowledge/`.
   - Streaming jawaban bertahap dan menampilkan sumber rujukan serta skor kemiripan.
   - Menyimpan riwayat percakapan di sesi aplikasi.
   - Menolak mengarang jawaban (uji anti-halusinasi harga CPO & dosis pupuk).
2. **Dashboard Produksi Kebun**
   - 4 KPI utama: Total TBS, Rata-rata ton/ha/bulan, Blok Terbaik, Rata-rata Ganoderma (%).
   - Filter blok interaktif.
   - Grafik tren TBS bulanan, produktivitas per blok, hubungan curah hujan vs produktivitas, dan tren Ganoderma per blok.
   - Tombol analisis AI untuk menghasilkan ringkasan, 3 temuan penting, dan 2 rekomendasi.
   - Menggunakan data sintetis (`data/produksi_kebun.csv`) yang ditandai sebagai data simulasi.
3. **Basis Pengetahuan**
   - Melihat daftar dokumen `.md` dan `.txt`.
   - Mengunggah dokumen baru.
   - Menghapus dokumen dengan konfirmasi.
   - Memantau status indeks dan memperbarui indeks embedding Ollama.
4. **Automation**
   - `watcher.py`: memantau `knowledge/` setiap 10 detik dan auto re-index.
   - `weekly_report.py`: membuat laporan mingguan Word (`.docx`) di folder `reports/`.
   - `api.py`: REST API FastAPI (`POST /ask`, `POST /reindex`, `POST /report`) dengan Swagger UI di `http://localhost:8000/docs`.

---

## Struktur Folder

```text
ai-sawit-local/
├── .streamlit/
│   └── config.toml
├── code/
│   ├── config.py
│   ├── ollama_client.py
│   ├── indexer.py
│   ├── retriever.py
│   ├── rag.py
│   ├── make_data.py
│   ├── app.py
│   ├── watcher.py
│   ├── weekly_report.py
│   └── api.py
├── knowledge/
│   ├── 01_budidaya_dan_umur.md
│   ├── 02_pemupukan.md
│   ├── 03_hama_penyakit.md
│   ├── 04_panen_dan_mutu.md
│   └── 05_istilah_dan_kpi.md
├── data/
│   └── produksi_kebun.csv
├── index/
│   └── kb_index.json
├── reports/
├── requirements.txt
└── README.md
```

---

## Panduan Instalasi & Menjalankan (Windows PowerShell)

Buka PowerShell di folder proyek (`D:\ai-sawit-local`).

### 1. Membuat Virtual Environment (Python 3.12)
```powershell
py -3.12 -m venv .venv
```

### 2. Mengaktifkan Virtual Environment
```powershell
.\.venv\Scripts\Activate.ps1
```
*(Jika menggunakan Command Prompt `cmd`: `.venv\Scripts\activate.bat`.)*

### 3. Menginstal Library Python
```powershell
pip install -r requirements.txt
```

### 4. Memastikan Ollama dan Model Tersedia
Pastikan aplikasi Ollama sudah terpasang dan berjalan (`http://localhost:11434`), lalu unduh dua model berikut bila belum ada:
```powershell
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
ollama list
```

### 5. Membuat Data Produksi Contoh (Simulasi)
```powershell
cd code
python make_data.py
```

### 6. Membuat Indeks Pengetahuan (RAG)
```powershell
cd code
python indexer.py
```
Jalankan ulang `python indexer.py` tanpa mengubah dokumen untuk memastikan mode inkremental bekerja (`0 file diperbarui`).

### 7. Menjalankan Aplikasi Web (Streamlit)
```powershell
cd code
streamlit run app.py
```
Buka browser di `http://localhost:8501`.

### 8. Menjalankan REST API (FastAPI)
Buka terminal baru, aktifkan `.venv`, lalu jalankan:
```powershell
cd code
uvicorn api:app --port 8000
```
Uji interaktif di `http://localhost:8000/docs`.

Contoh uji dengan PowerShell:
```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/ask" `
  -ContentType "application/json" `
  -Body '{"question":"Apa ciri serangan Ganoderma?"}'
```

### 9. Menjalankan Watcher (Auto Re-index setiap 10 detik)
Buka terminal baru, aktifkan `.venv`, lalu jalankan:
```powershell
cd code
python watcher.py
```

### 10. Membuat Laporan Mingguan Word (.docx)
```powershell
cd code
python weekly_report.py
```
Hasil tersimpan di folder `reports/laporan_YYYY-MM.docx`.

Penjadwalan otomatis setiap Senin pukul 07.00 di Windows Task Scheduler (Command Prompt):
```bat
schtasks /Create /SC WEEKLY /D MON /ST 07:00 /TN "LaporanSawit" /TR "D:\ai-sawit-local\.venv\Scripts\python.exe D:\ai-sawit-local\code\weekly_report.py"
```

---

## Integrasi n8n dan Telegram

> **Penting:** Jangan membagikan token bot Telegram secara publik. Gunakan token bot milik Anda sendiri dari `@BotFather`.

### 1. Siapkan Bot Telegram
1. Buka Telegram, cari `@BotFather`.
2. Kirim perintah `/newbot`, ikuti petunjuk hingga selesai.
3. Simpan token bot yang diberikan secara rahasia.

### 2. Menjalankan n8n dengan Docker
Pastikan Docker Desktop sudah terpasang dan berjalan, lalu jalankan:
```powershell
docker run -it --rm -p 5678:5678 -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n
```
Buka `http://localhost:5678` dan buat akun admin lokal.

*(Alternatif tanpa Docker: jika Anda memiliki Node.js, n8n juga bisa dijalankan dengan `npx n8n`.)*

### 3. Susun Workflow 3 Node di n8n
1. **Telegram Trigger**
   - Buat credential baru dan masukkan token bot Telegram Anda.
   - `Updates`: pilih `message`.
2. **HTTP Request**
   - `Method`: `POST`
   - `URL`:
     - Jika n8n berjalan di **Docker**: `http://host.docker.internal:8000/ask`
     - Jika n8n berjalan **tanpa Docker** di host yang sama: `http://localhost:8000/ask`
   - `Send Body`: aktif, pilih format `JSON`:
     ```json
     {
       "question": "{{ $json.message.text }}"
     }
     ```
3. **Telegram (Send Message)**
   - Gunakan credential bot Telegram yang sama.
   - `Chat ID`: `{{ $('Telegram Trigger').item.json.message.chat.id }}`
   - `Text`: `{{ $json.answer }}`

4. Aktifkan workflow (**Active**), pastikan FastAPI (`uvicorn api:app --port 8000`) dan Ollama sedang berjalan, lalu kirim pesan ke bot Telegram Anda.

### Keamanan
API lokal ini belum menggunakan autentikasi. Gunakan hanya di jaringan internal (`localhost` / LAN terpercaya). Tambahkan API key atau reverse proxy jika ingin mengekspos layanan ke jaringan luar.

---

## Menggunakan Data Kebun Asli

Untuk mengganti data simulasi dengan data kebun sebenarnya, ganti file `data/produksi_kebun.csv` dengan kolom yang sama persis:
- `bulan` (`YYYY-MM`)
- `blok` (kode blok)
- `umur_th` (umur tanaman, tahun)
- `luas_ha` (luas blok, hektar)
- `curah_hujan_mm` (curah hujan bulanan, mm)
- `tbs_ton` (produksi TBS, ton)
- `ganoderma_pct` (persentase serangan Ganoderma, %)
- `ton_per_ha` (`tbs_ton / luas_ha`)

---

## Pertanyaan Pengujian Standar (Modul Bab 8)

1. Apa ciri serangan Ganoderma? *(Sumber: `03_hama_penyakit.md`)*
2. Kapan tanaman sawit mulai berbuah? *(Sumber: `01_budidaya_dan_umur.md`)*
3. Apa perbedaan fraksi 2 dan fraksi 4? *(Sumber: `04_panen_dan_mutu.md`)*
4. Apa itu rendemen CPO? *(Sumber: `04_panen_dan_mutu.md` / `05_istilah_dan_kpi.md`)*
5. Bagaimana mengendalikan kumbang tanduk? *(Sumber: `03_hama_penyakit.md`)*
6. Kapan sebaiknya memupuk? *(Sumber: `02_pemupukan.md`)*
7. Berapa harga CPO hari ini? *(Harus dijawab belum tersedia)*
8. Berapa dosis urea per pokok? *(Tidak boleh mengarang angka dosis; sarankan agronom & analisis daun/tanah)*
