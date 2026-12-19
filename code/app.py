"""Antarmuka web AI Sawit Lokal: Chatbot RAG + Dashboard Produksi + Kelola Basis Pengetahuan.

Jalankan dari folder code/:
    streamlit run app.py
"""
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
from config import KB_DIR, DATA_DIR, LLM_MODEL, EMBED_MODEL, MIN_SCORE, TOP_K
import ollama_client
import indexer
from rag import ask

st.set_page_config(
    page_title="AI Sawit Lokal",
    page_icon="🌴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Gaya visual hijau perkebunan yang bersih dan modern
st.markdown(
    """
    <style>
    .hero-card {
        background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 60%, #43A047 100%);
        color: #FFFFFF;
        padding: 1.15rem 1.5rem;
        border-radius: 14px;
        margin-bottom: 1.2rem;
        box-shadow: 0 4px 14px rgba(27, 94, 32, 0.16);
    }
    .hero-card h1 {
        margin: 0;
        font-size: 1.65rem;
        font-weight: 700;
        color: #FFFFFF;
    }
    .hero-card p {
        margin: 0.3rem 0 0 0;
        font-size: 0.94rem;
        opacity: 0.92;
        color: #F1F8E9;
    }
    .status-pill-ok {
        background-color: #E8F5E9;
        color: #1B5E20;
        border: 1px solid #A5D6A7;
        padding: 0.4rem 0.7rem;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.85rem;
        margin-bottom: 0.5rem;
    }
    .status-pill-off {
        background-color: #FFEBEE;
        color: #B71C1C;
        border: 1px solid #EF9A9A;
        padding: 0.4rem 0.7rem;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.85rem;
        margin-bottom: 0.5rem;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #D8E6DA;
        border-left: 4px solid #2E7D32;
        border-radius: 10px;
        padding: 0.8rem 1rem;
        box-shadow: 0 2px 6px rgba(27, 94, 32, 0.05);
    }
    .sim-banner {
        background-color: #FFF8E1;
        border: 1px solid #FFE082;
        border-left: 4px solid #F59E0B;
        color: #5D4037;
        padding: 0.65rem 0.9rem;
        border-radius: 8px;
        font-size: 0.88rem;
        margin-bottom: 0.9rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=60)
def load_data(file_mtime: float) -> pd.DataFrame:
    csv_path = DATA_DIR / "produksi_kebun.csv"
    return pd.read_csv(csv_path)


def render_sidebar():
    st.sidebar.markdown("## 🌴 AI SAWIT LOKAL")
    st.sidebar.caption("Asisten Kebun Berbasis RAG & Analitik Produksi")
    menu = st.sidebar.radio(
        "Navigasi",
        ["Tanya AI", "Dashboard", "Basis Pengetahuan"],
        label_visibility="collapsed",
    )

    st.sidebar.markdown("---")
    alive = ollama_client.is_alive()
    if alive:
        st.sidebar.markdown('<div class="status-pill-ok">● Ollama: Aktif</div>', unsafe_allow_html=True)
    else:
        st.sidebar.markdown('<div class="status-pill-off">● Ollama: Tidak Aktif</div>', unsafe_allow_html=True)

    st.sidebar.markdown(
        f"**Model Chat:** `{LLM_MODEL}`  \n"
        f"**Model Embedding:** `{EMBED_MODEL}`  \n"
        f"**Mode:** 100% Lokal"
    )
    if alive:
        available = ollama_client.list_models()
        llm_ok = any(m == LLM_MODEL or m.startswith(LLM_MODEL) for m in available)
        emb_ok = any(m == EMBED_MODEL or m.startswith(EMBED_MODEL) for m in available)
        if not llm_ok:
            st.sidebar.warning(f"Model `{LLM_MODEL}` belum terdeteksi di Ollama.")
        if not emb_ok:
            st.sidebar.warning(f"Model `{EMBED_MODEL}` belum terdeteksi di Ollama.")

    st.sidebar.markdown("---")
    stats = indexer.get_index_stats()
    st.sidebar.caption(
        f"Dokumen: {stats['total_kb_files']} | Potongan terindeks: {stats['total_chunks']}  \n"
        f"Status indeks: {'Sinkron' if stats['is_synced'] else 'Perlu diperbarui'}"
    )
    st.sidebar.caption(f"Parameter RAG: top-{TOP_K}, min skor {MIN_SCORE:.2f}")
    return menu, alive


def render_chat_page(alive: bool):
    st.markdown(
        """
        <div class="hero-card">
            <h1>Tanya AI Sawit</h1>
            <p>Ajukan pertanyaan tentang budidaya, TBM/TM, pemupukan, Ganoderma, kumbang tanduk, panen, mutu TBS, rendemen CPO, dan KPI kebun. Jawaban berbasis dokumen lokal.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.session_state.setdefault("history", [])

    col_info, col_clear = st.columns([5, 1])
    with col_info:
        st.caption(
            "Contoh pertanyaan: *Apa ciri serangan Ganoderma?* · *Kapan tanaman sawit mulai berbuah?* · *Apa itu rendemen CPO?*"
        )
    with col_clear:
        if st.button("Hapus riwayat", use_container_width=True):
            st.session_state.history = []
            st.rerun()

    for m in st.session_state.history:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("sources"):
                with st.expander(f"Sumber rujukan ({len(m['sources'])})"):
                    for s in m["sources"]:
                        st.caption(f"📄 `{s['source']}` · skor kemiripan `{s['score']:.2f}`")
                        st.write(s["text"])

    q = st.chat_input("Tulis pertanyaan tentang kelapa sawit di sini...")
    if q:
        if not alive:
            st.error("Ollama belum berjalan. Buka aplikasi Ollama atau jalankan `ollama serve` di terminal.")
            st.stop()

        stats = indexer.get_index_stats()
        if stats["total_chunks"] == 0:
            st.warning(
                "Indeks pengetahuan masih kosong. Buka menu **Basis Pengetahuan** lalu klik **Perbarui indeks**."
            )
            st.stop()

        st.chat_message("user").markdown(q)
        hist = [{"role": m["role"], "content": m["content"]} for m in st.session_state.history]

        with st.chat_message("assistant"):
            try:
                stream, srcs = ask(q, history=hist, stream=True)
                answer = st.write_stream(stream)
            except Exception as exc:
                st.error(f"Terjadi kesalahan saat menghubungi Ollama: {exc}")
                st.stop()

            if srcs:
                with st.expander(f"Sumber rujukan ({len(srcs)})"):
                    for s in srcs:
                        st.caption(f"📄 `{s['source']}` · skor kemiripan `{s['score']:.2f}`")
                        st.write(s["text"])
            else:
                st.caption("ℹ️ Tidak ditemukan potongan dokumen yang melewati ambang kemiripan minimum.")

        st.session_state.history.extend(
            [
                {"role": "user", "content": q},
                {"role": "assistant", "content": answer, "sources": srcs},
            ]
        )


def render_dashboard_page(alive: bool):
    st.markdown(
        """
        <div class="hero-card">
            <h1>Dashboard Produksi Kebun</h1>
            <p>Pantau total produksi TBS, produktivitas per blok, kondisi serangan Ganoderma, serta hubungan curah hujan dengan produktivitas.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    csv_path = DATA_DIR / "produksi_kebun.csv"
    if not csv_path.exists():
        st.error(
            f"Data produksi belum tersedia di `{csv_path}`. Jalankan `python make_data.py` di folder `code/`."
        )
        return

    st.markdown(
        '<div class="sim-banner">ℹ️ <strong>Keterangan Data:</strong> Jika Anda belum mengganti file '
        '<code>data/produksi_kebun.csv</code> dengan data kebun asli, seluruh angka yang ditampilkan '
        'merupakan <strong>data contoh sintetis (simulasi)</strong> untuk keperluan praktikum.</div>',
        unsafe_allow_html=True,
    )

    df = load_data(csv_path.stat().st_mtime)
    all_blocks = sorted(df["blok"].unique().tolist())
    blok = st.multiselect("Filter blok kebun", all_blocks, default=all_blocks)

    if not blok:
        st.warning("Silakan pilih minimal satu blok untuk menampilkan KPI dan grafik.")
        return

    d = df[df["blok"].isin(blok)].copy()
    blok_avg = d.groupby("blok", as_index=False)["ton_per_ha"].mean()
    best_block = blok_avg.loc[blok_avg["ton_per_ha"].idxmax(), "blok"]
    best_val = blok_avg["ton_per_ha"].max()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total TBS (ton)", f"{d['tbs_ton'].sum():,.0f}")
    c2.metric("Rata-rata ton/ha/bulan", f"{d['ton_per_ha'].mean():.2f}")
    c3.metric("Blok Terbaik", f"{best_block}", f"{best_val:.2f} ton/ha")
    c4.metric("Rata-rata Ganoderma (%)", f"{d['ganoderma_pct'].mean():.2f}%")

    monthly = d.groupby("bulan", as_index=False)["tbs_ton"].sum()
    fig_trend = px.line(
        monthly,
        x="bulan",
        y="tbs_ton",
        markers=True,
        title="Tren Produksi TBS Bulanan (ton)",
        labels={"bulan": "Periode", "tbs_ton": "TBS (ton)"},
        color_discrete_sequence=["#2E7D32"],
    )
    fig_trend.update_layout(plot_bgcolor="#FFFFFF", hovermode="x unified")
    st.plotly_chart(fig_trend, use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        fig_bar = px.bar(
            blok_avg,
            x="blok",
            y="ton_per_ha",
            text_auto=".2f",
            title="Produktivitas Rata-rata per Blok (ton/ha/bulan)",
            labels={"blok": "Blok", "ton_per_ha": "ton/ha/bulan"},
            color="ton_per_ha",
            color_continuous_scale="Greens",
        )
        fig_bar.update_layout(plot_bgcolor="#FFFFFF", coloraxis_showscale=False)
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_b:
        fig_scatter = px.scatter(
            d,
            x="curah_hujan_mm",
            y="ton_per_ha",
            color="blok",
            title="Hubungan Curah Hujan dengan Produktivitas",
            labels={"curah_hujan_mm": "Curah Hujan (mm/bulan)", "ton_per_ha": "ton/ha/bulan", "blok": "Blok"},
        )
        fig_scatter.update_layout(plot_bgcolor="#FFFFFF")
        st.plotly_chart(fig_scatter, use_container_width=True)

    gano_trend = d.groupby(["bulan", "blok"], as_index=False)["ganoderma_pct"].mean()
    fig_gano = px.line(
        gano_trend,
        x="bulan",
        y="ganoderma_pct",
        color="blok",
        title="Tren Persentase Serangan Ganoderma per Blok (%)",
        labels={"bulan": "Periode", "ganoderma_pct": "Ganoderma (%)", "blok": "Blok"},
    )
    fig_gano.update_layout(plot_bgcolor="#FFFFFF", hovermode="x unified")
    st.plotly_chart(fig_gano, use_container_width=True)

    st.markdown("---")
    st.subheader("Analisis AI atas Data Produksi")
    if st.button("Minta AI menjelaskan data ini", type="primary"):
        if not alive:
            st.error("Ollama belum berjalan. Jalankan Ollama terlebih dahulu.")
        else:
            agg = (
                d.groupby("blok", as_index=False)
                .agg(
                    umur_maks=("umur_th", "max"),
                    luas_ha=("luas_ha", "first"),
                    total_tbs=("tbs_ton", "sum"),
                    rata_ton_ha=("ton_per_ha", "mean"),
                    rata_ganoderma=("ganoderma_pct", "mean"),
                )
            )
            best_row = agg.loc[agg["rata_ton_ha"].idxmax()]
            worst_row = agg.loc[agg["rata_ton_ha"].idxmin()]
            high_gano = agg.loc[agg["rata_ganoderma"].idxmax()]
            oldest_row = agg.loc[agg["umur_maks"].idxmax()]
            facts = (
                f"- Total TBS seluruh blok terpilih: {agg['total_tbs'].sum():,.1f} ton\n"
                f"- Rata-rata produktivitas: {d['ton_per_ha'].mean():.2f} ton/ha/bulan\n"
                f"- Blok produktivitas tertinggi: {best_row['blok']} ({best_row['rata_ton_ha']:.2f} ton/ha/bulan, umur maks {int(best_row['umur_maks'])} th)\n"
                f"- Blok produktivitas terendah: {worst_row['blok']} ({worst_row['rata_ton_ha']:.2f} ton/ha/bulan, umur maks {int(worst_row['umur_maks'])} th)\n"
                f"- Blok paling tua: {oldest_row['blok']} (umur maks {int(oldest_row['umur_maks'])} th)\n"
                f"- Rata-rata serangan Ganoderma: {d['ganoderma_pct'].mean():.2f}%\n"
                f"- Blok serangan Ganoderma tertinggi: {high_gano['blok']} ({high_gano['rata_ganoderma']:.2f}%)"
            )
            prompt = (
                "Berikut FAKTA TERVERIFIKASI data simulasi produksi kebun kelapa sawit:\n"
                f"{facts}\n\n"
                "Catatan istilah: TBS adalah Tandan Buah Segar (ton). Ganoderma adalah penyakit busuk pangkal batang (% serangan), BUKAN hasil produksi.\n"
                "Jawab dalam bahasa Indonesia yang jelas, singkat, dan akurat sesuai fakta di atas.\n"
                "Salin nama blok dan angka persis dari fakta. Jangan mengarang angka atau dosis pupuk.\n"
                "Buat:\n"
                "1. Ringkasan singkat kondisi kebun\n"
                "2. Tepat 3 temuan penting\n"
                "3. Tepat 2 rekomendasi tindakan"
            )
            try:
                with st.chat_message("assistant"):
                    st.write_stream(
                        ollama_client.chat([{"role": "user", "content": prompt}], stream=True, temperature=0.0)
                    )
            except Exception as exc:
                st.error(f"Gagal meminta penjelasan AI: {exc}")


def render_kb_page(alive: bool):
    st.markdown(
        """
        <div class="hero-card">
            <h1>Basis Pengetahuan</h1>
            <p>Kelola dokumen sumber (.md dan .txt) yang menjadi dasar jawaban RAG. Perbarui indeks setiap kali menambah atau mengubah dokumen.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    stats = indexer.get_index_stats()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Jumlah Dokumen", stats["total_kb_files"])
    k2.metric("Dokumen Terindeks", stats["indexed_files"])
    k3.metric("Total Potongan Teks", stats["total_chunks"])
    k4.metric("Status Indeks", "Sinkron" if stats["is_synced"] else "Perlu Update")

    if stats["updated_at"]:
        st.caption(f"Indeks terakhir diperbarui: `{stats['updated_at']}`")
    if stats["pending_files"]:
        st.warning(f"Dokumen baru/berubah belum terindeks: {', '.join(stats['pending_files'])}")
    if stats["removed_files"]:
        st.warning(f"Dokumen terhapus masih ada di indeks: {', '.join(stats['removed_files'])}")

    if st.button("Perbarui indeks sekarang", type="primary"):
        if not alive:
            st.error("Ollama belum berjalan. Jalankan Ollama agar proses embedding bisa dilakukan.")
        else:
            with st.spinner("Membuat embedding dokumen dengan Ollama..."):
                try:
                    idx = indexer.build_index(verbose=False)
                    st.success(
                        f"Indeks berhasil diperbarui. Total {len(idx['files'])} dokumen "
                        f"dan {len(idx['chunks'])} potongan teks terindeks."
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(f"Gagal memperbarui indeks: {exc}")

    st.markdown("---")
    st.subheader("Unggah Dokumen Baru (.md / .txt)")
    up = st.file_uploader("Pilih file dokumen pengetahuan", type=["md", "txt"])
    if up is not None:
        safe_name = Path(up.name).name
        file_key = f"{safe_name}:{up.size}"
        if st.session_state.get("last_uploaded_key") != file_key:
            KB_DIR.mkdir(parents=True, exist_ok=True)
            (KB_DIR / safe_name).write_bytes(up.getvalue())
            st.session_state["last_uploaded_key"] = file_key
            st.success(
                f"Dokumen `{safe_name}` berhasil disimpan ke folder `knowledge/`. "
                "Klik **Perbarui indeks sekarang** (atau jalankan `watcher.py`) agar AI membacanya."
            )
            st.rerun()

    st.markdown("---")
    st.subheader("Daftar Dokumen di Folder knowledge/")
    files = indexer.list_kb_files()
    if not files:
        st.info("Belum ada dokumen `.md` atau `.txt` di folder `knowledge/`.")
        return

    confirm_target = st.session_state.get("confirm_delete_doc")
    for f in files:
        col_name, col_size, col_act = st.columns([5, 2, 2])
        with col_name:
            st.write(f"📄 **{f.name}**")
        with col_size:
            st.caption(f"{f.stat().st_size:,} byte")
        with col_act:
            if st.button("Hapus", key=f"del_{f.name}", use_container_width=True):
                st.session_state["confirm_delete_doc"] = f.name
                st.rerun()

        if confirm_target == f.name:
            st.warning(f"Yakin ingin menghapus dokumen **`{f.name}`** dari basis pengetahuan?")
            yc, nc, _ = st.columns([1.2, 1.2, 4])
            with yc:
                if st.button("Ya, hapus", key=f"confirm_yes_{f.name}", type="primary"):
                    try:
                        f.unlink()
                        st.session_state["confirm_delete_doc"] = None
                        if alive:
                            indexer.build_index(verbose=False)
                        else:
                            # Hapus chunk lama dari indeks lokal tanpa perlu memanggil Ollama
                            idx = indexer.load_index()
                            idx["files"].pop(f.name, None)
                            idx["chunks"] = [c for c in idx["chunks"] if c["source"] != f.name]
                            indexer._save_index_atomic(idx)
                        st.success(f"Dokumen `{f.name}` berhasil dihapus.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Gagal menghapus dokumen: {exc}")
            with nc:
                if st.button("Batal", key=f"confirm_no_{f.name}"):
                    st.session_state["confirm_delete_doc"] = None
                    st.rerun()


def main():
    menu, alive = render_sidebar()
    if menu == "Tanya AI":
        render_chat_page(alive)
    elif menu == "Dashboard":
        render_dashboard_page(alive)
    else:
        render_kb_page(alive)


if __name__ == "__main__":
    main()
