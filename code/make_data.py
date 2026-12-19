"""Membuat data produksi sawit sintetis (simulasi untuk latihan) -> data/produksi_kebun.csv."""
import numpy as np
import pandas as pd
from config import DATA_DIR


def generate_sample_data() -> pd.DataFrame:
    """Bangkitkan data sintetis 6 blok kebun sawit periode 2024-01 s.d. 2026-10."""
    rng = np.random.default_rng(42)
    blocks = {"A01": 8, "A02": 12, "B01": 15, "B02": 18, "C01": 22, "C02": 6}  # blok: umur tanam awal (th)
    luas = {"A01": 32, "A02": 30, "B01": 35, "B02": 28, "C01": 30, "C02": 25}    # luas (ha)
    months = pd.period_range("2024-01", "2026-10", freq="M")

    rows = []
    for m in months:
        # pola hujan musiman + noise (mm/bulan)
        rain = 190 + 90 * np.sin((m.month - 2) / 12 * 2 * np.pi) + rng.normal(0, 25)
        for b, age in blocks.items():
            base = 1.45 - abs(age - 14) * 0.025  # puncak produktivitas di sekitar umur ~14 th
            seasonal = 1 + 0.12 * np.sin((m.month - 5) / 12 * 2 * np.pi)
            ton_ha = max(0.3, base * seasonal + rng.normal(0, 0.06))
            rows.append(
                {
                    "bulan": str(m),
                    "blok": b,
                    "umur_th": age + (m.year - 2024),
                    "luas_ha": luas[b],
                    "curah_hujan_mm": round(max(rain, 20), 1),
                    "tbs_ton": round(ton_ha * luas[b], 1),
                    "ganoderma_pct": round(max(0, (age / 22) * 3 + rng.normal(0, 0.4)), 2),
                }
            )

    df = pd.DataFrame(rows)
    df["ton_per_ha"] = (df["tbs_ton"] / df["luas_ha"]).round(2)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out = DATA_DIR / "produksi_kebun.csv"
    df.to_csv(out, index=False)
    print(f"Tersimpan {len(df)} baris -> {out}")
    return df


if __name__ == "__main__":
    generate_sample_data()
