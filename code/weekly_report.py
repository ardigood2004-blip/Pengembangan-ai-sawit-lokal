"""Automation B: buat laporan produksi mingguan otomatis (.docx) lengkap grafik + ringkasan AI.

Jalankan dari folder code/:
    python weekly_report.py
Dapat dijadwalkan melalui Windows Task Scheduler atau cron.
"""
from datetime import date
from pathlib import Path
import re
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from docx import Document
from docx.shared import Inches, RGBColor
from config import DATA_DIR, REPORT_DIR, LLM_MODEL
import ollama_client


def _compute_facts(per_blok: pd.DataFrame, period_label: str) -> str:
    """Hitung fakta angka pasti di Python agar model AI tidak tertukar kolom."""
    total_tbs = float(per_blok["tbs_ton"].sum())
    avg_prod = float(per_blok["ton_per_ha"].mean())
    avg_gano = float(per_blok["ganoderma_pct"].mean())
    best = per_blok.loc[per_blok["ton_per_ha"].idxmax()]
    worst = per_blok.loc[per_blok["ton_per_ha"].idxmin()]
    oldest = per_blok.loc[per_blok["umur_th"].idxmax()]
    youngest = per_blok.loc[per_blok["umur_th"].idxmin()]
    high_gano = per_blok.loc[per_blok["ganoderma_pct"].idxmax()]
    low_gano = per_blok.loc[per_blok["ganoderma_pct"].idxmin()]
    return (
        f"- Periode laporan: {period_label}\n"
        f"- Total produksi TBS seluruh blok: {total_tbs:.1f} ton\n"
        f"- Rata-rata produktivitas seluruh blok: {avg_prod:.2f} ton/ha/bulan\n"
        f"- Blok produktivitas tertinggi: {best['blok']} ({best['ton_per_ha']:.2f} ton/ha/bulan, umur {int(best['umur_th'])} th)\n"
        f"- Blok produktivitas terendah: {worst['blok']} ({worst['ton_per_ha']:.2f} ton/ha/bulan, umur {int(worst['umur_th'])} th)\n"
        f"- Blok paling tua: {oldest['blok']} (umur {int(oldest['umur_th'])} th)\n"
        f"- Blok paling muda: {youngest['blok']} (umur {int(youngest['umur_th'])} th)\n"
        f"- Rata-rata serangan penyakit Ganoderma: {avg_gano:.2f}%\n"
        f"- Blok serangan Ganoderma tertinggi: {high_gano['blok']} ({high_gano['ganoderma_pct']:.2f}%)\n"
        f"- Blok serangan Ganoderma terendah: {low_gano['blok']} ({low_gano['ganoderma_pct']:.2f}%)"
    )


def _build_fallback_summary(per_blok: pd.DataFrame) -> str:
    """Ringkasan berbasis data bila Ollama sedang tidak aktif."""
    best = per_blok.loc[per_blok["ton_per_ha"].idxmax()]
    worst = per_blok.loc[per_blok["ton_per_ha"].idxmin()]
    high_gano = per_blok.loc[per_blok["ganoderma_pct"].idxmax()]
    return (
        "Ringkasan Eksekutif\n"
        "(Ringkasan AI tidak tersedia karena Ollama tidak berjalan. Berikut ringkasan otomatis dari data.)\n\n"
        "Tiga Temuan Utama\n"
        f"1. Blok dengan produktivitas tertinggi adalah {best['blok']} ({best['ton_per_ha']:.2f} ton/ha/bulan).\n"
        f"2. Blok dengan produktivitas terendah adalah {worst['blok']} ({worst['ton_per_ha']:.2f} ton/ha/bulan).\n"
        f"3. Persentase serangan Ganoderma tertinggi berada di blok {high_gano['blok']} ({high_gano['ganoderma_pct']:.2f}%).\n\n"
        "Tiga Rekomendasi Tindakan\n"
        f"1. Evaluasi kondisi agronomi, umur tanaman, pemeliharaan, dan drainase pada blok {worst['blok']}.\n"
        f"2. Lakukan pemeriksaan lapangan, sanitasi, dan parit isolasi pada blok {high_gano['blok']} sesuai SOP kebun.\n"
        "3. Konsultasikan rencana pemupukan dan peremajaan dengan agronom kebun."
    )


def ai_summary(per_blok: pd.DataFrame, period_label: str) -> str:
    """Minta Ollama membuat ringkasan eksekutif, 3 temuan, dan rekomendasi berbasis fakta terverifikasi."""
    if not ollama_client.is_alive():
        return _build_fallback_summary(per_blok)

    facts = _compute_facts(per_blok, period_label)
    prompt = (
        f"Berikut FAKTA TERVERIFIKASI data kebun kelapa sawit periode {period_label}:\n"
        f"{facts}\n\n"
        "Catatan istilah penting: TBS adalah Tandan Buah Segar (satuan ton). "
        "Produktivitas adalah ton/ha/bulan. Ganoderma adalah penyakit busuk pangkal batang (% tanaman terserang), BUKAN hasil produksi.\n\n"
        "Tulis dalam bahasa Indonesia yang formal, jelas, dan akurat. Salin nama blok dan angka PERSIS sesuai fakta di atas.\n"
        "Jangan mengarang angka, jangan menukar blok, dan jangan menyebutkan dosis pupuk.\n"
        "Gunakan format teks biasa tanpa tanda pagar (#) atau bintang ganda (**):\n"
        "Ringkasan Eksekutif:\n(1 paragraf singkat)\n\n"
        "Tiga Temuan Penting:\n1. ...\n2. ...\n3. ...\n\n"
        "Tiga Rekomendasi Tindakan:\n1. ...\n2. ...\n3. ..."
    )
    try:
        return ollama_client.chat([{"role": "user", "content": prompt}], temperature=0.0)
    except Exception as exc:
        return f"(Gagal memanggil Ollama: {exc})\n\n" + _build_fallback_summary(per_blok)


def _clean_markdown(text: str) -> str:
    """Bersihkan penanda markdown sederhana agar tampil rapi di dokumen Word."""
    text = re.sub(r"^#{1,6}\s*", "", text.strip())
    text = text.replace("**", "").replace("*", "")
    return text.strip()


def _create_trend_chart(df: pd.DataFrame, out_path: Path) -> None:
    """Simpan grafik tren produksi TBS bulanan ke file PNG."""
    trend = df.groupby("bulan")["tbs_ton"].sum()
    fig, ax = plt.subplots(figsize=(7.5, 3.3))
    trend.plot(ax=ax, marker="o", color="#2E7D32", linewidth=2)
    ax.set_ylabel("TBS (ton)")
    ax.set_xlabel("Periode")
    ax.set_title("Tren Produksi TBS Bulanan")
    ax.grid(alpha=0.3)
    plt.xticks(rotation=60, fontsize=7)
    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _create_block_chart(per_blok: pd.DataFrame, period_label: str, out_path: Path) -> None:
    """Simpan grafik produktivitas dan Ganoderma per blok ke file PNG."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.5, 3.0))
    ax1.bar(per_blok["blok"], per_blok["ton_per_ha"], color="#2E7D32")
    ax1.set_title(f"Produktivitas ({period_label})")
    ax1.set_ylabel("ton/ha/bulan")
    ax1.grid(axis="y", alpha=0.3)

    ax2.bar(per_blok["blok"], per_blok["ganoderma_pct"], color="#C62828")
    ax2.set_title(f"Ganoderma ({period_label})")
    ax2.set_ylabel("Persentase (%)")
    ax2.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def generate_report(csv_path: Path | None = None, output_dir: Path | None = None) -> Path:
    """Hasilkan laporan Word (.docx) dari data produksi kebun."""
    report_dir = output_dir or REPORT_DIR
    report_dir.mkdir(parents=True, exist_ok=True)
    source_csv = csv_path or (DATA_DIR / "produksi_kebun.csv")
    if not source_csv.exists():
        raise FileNotFoundError(
            f"File data tidak ditemukan: {source_csv}. Jalankan make_data.py terlebih dahulu."
        )

    df = pd.read_csv(source_csv)
    last = sorted(df["bulan"].unique())[-1]
    cur = df[df["bulan"] == last].sort_values("blok")
    per_blok = cur[["blok", "umur_th", "luas_ha", "tbs_ton", "ton_per_ha", "ganoderma_pct"]]

    total_tbs = float(cur["tbs_ton"].sum())
    avg_prod = float(cur["ton_per_ha"].mean())
    avg_gano = float(cur["ganoderma_pct"].mean())
    best_row = per_blok.loc[per_blok["ton_per_ha"].idxmax()]
    worst_row = per_blok.loc[per_blok["ton_per_ha"].idxmin()]

    trend_png = report_dir / "tren.png"
    block_png = report_dir / "blok_ganoderma.png"
    _create_trend_chart(df, trend_png)
    _create_block_chart(per_blok, last, block_png)

    doc = Document()
    title = doc.add_heading(f"Laporan Produksi Kebun Sawit - {last}", 0)
    for run in title.runs:
        run.font.color.rgb = RGBColor(0x1B, 0x5E, 0x20)

    doc.add_paragraph(
        f"Dibuat otomatis oleh AI Sawit Lokal pada {date.today():%d-%m-%Y} | "
        f"Model AI: {LLM_MODEL} (lokal)."
    )
    doc.add_paragraph(
        "Catatan: Jika menggunakan data bawaan praktikum (produksi_kebun.csv), "
        "seluruh angka pada laporan ini adalah data simulasi untuk keperluan belajar."
    )

    doc.add_heading("1. Ringkasan Produksi", 1)
    summary_bullets = [
        f"Periode laporan: {last}",
        f"Total produksi TBS periode {last}: {total_tbs:,.1f} ton",
        f"Rata-rata produktivitas: {avg_prod:.2f} ton/ha/bulan",
        f"Blok produktivitas terbaik: {best_row['blok']} ({best_row['ton_per_ha']:.2f} ton/ha/bulan)",
        f"Blok produktivitas terendah: {worst_row['blok']} ({worst_row['ton_per_ha']:.2f} ton/ha/bulan)",
        f"Rata-rata serangan Ganoderma: {avg_gano:.2f}%",
    ]
    for item in summary_bullets:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_heading("2. Analisis, Temuan, dan Rekomendasi AI", 1)
    for raw_line in ai_summary(per_blok, last).split("\n"):
        cleaned = _clean_markdown(raw_line)
        if not cleaned:
            continue
        if cleaned.rstrip(":") in (
            "Ringkasan Eksekutif",
            "Tiga Temuan Penting",
            "Tiga Temuan Utama",
            "Tiga Rekomendasi Tindakan",
        ):
            doc.add_heading(cleaned.rstrip(":"), 2)
        else:
            doc.add_paragraph(cleaned)

    doc.add_heading("3. Tren Produksi Bulanan", 1)
    doc.add_picture(str(trend_png), width=Inches(6.2))

    doc.add_heading(f"4. Produktivitas dan Kondisi Ganoderma per Blok ({last})", 1)
    doc.add_picture(str(block_png), width=Inches(6.2))

    headers = ["Blok", "Umur (th)", "Luas (ha)", "TBS (ton)", "ton/ha", "Ganoderma (%)"]
    table = doc.add_table(rows=1, cols=len(headers))
    try:
        table.style = "Light Grid Accent 1"
    except KeyError:
        pass
    for i, header in enumerate(headers):
        table.rows[0].cells[i].text = header
    for _, row in per_blok.iterrows():
        cells = table.add_row().cells
        values = [
            str(row["blok"]),
            str(int(row["umur_th"])),
            f"{row['luas_ha']:.0f}",
            f"{row['tbs_ton']:.1f}",
            f"{row['ton_per_ha']:.2f}",
            f"{row['ganoderma_pct']:.2f}",
        ]
        for i, val in enumerate(values):
            cells[i].text = val

    out = report_dir / f"laporan_{last}.docx"
    doc.save(out)
    print(f"[report] tersimpan: {out}")
    return out


def main() -> Path:
    return generate_report()


if __name__ == "__main__":
    main()
