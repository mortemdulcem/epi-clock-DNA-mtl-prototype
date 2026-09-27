# -*- coding: utf-8 -*-
"""
EpiClock v4.0 — Kural Tabanlı Kullanım Süresi Formülü (kaynak koddan birebir çıkarım)
=======================================================================================
Bu modül, modules/substance_detection.py içinde tanımlı GERÇEK formülü yeniden üretir:
her madde için ortalama metilasyon sapması (delta), sabit bir "years_per_delta"
katsayısıyla doğrusal olarak yıla çevrilir; eşik (threshold_delta) ve tavan
(max_delta) değerleriyle sınırlanır; %95 güven aralığı marker'lar arası sapmadan
hesaplanır.

    normalized_delta = min(mean_delta, max_delta) / max_delta
    estimated_years  = normalized_delta * (max_delta / threshold_delta) * years_per_delta
    ci_genislik      = 1.96 * std_delta * years_per_delta

KRİTİK AYRIM — SABİTLERİN KAYNAĞI
---------------------------------
`years_per_delta` (tütün 2,5; opioid 2,5; esrar 4,0; halüsinojenler 5,0; ...),
`threshold_delta` ve `max_delta`, kod havuzunda madde SINIFI başına SABİT olarak
atanmıştır. Koddaki "reference" alanı (örn. opioid için Doehring vd., 2013;
esrar için Markunas vd., 2021) bu sabitleri KALİBRE ETMEMEKTEDİR — bu kaynaklar
yalnızca hangi CpG/genin ilgili maddeyle ilişkili olduğunu doğrulayan yayınlardır.
Delta-yıl dönüşüm oranının kendisi için kalibre edilmiş, yayımlanmış bir değer
HİÇBİR maddede mevcut değildir; sabitler uzman tahminiyle atanmış prototip
değerlerdir.

BAĞIMSIZ DOĞRULAMA DENEMESİ
----------------------------
Bu varsayım sınıfının (delta -> yıl doğrusal dönüşümü) GERÇEK bir etiketle
sınanabildiği tek durum, GSE98203 (eroin, prefrontal korteks nöronları, n=23,
gerçek kullanım süresi 0,375-10 yıl) veri setidir. Bu veri üzerinde yürütülen
bağımsız, sızıntısız iç-içe LOOCV kalibrasyon denemesi (bkz. HEROIN_VALIDATION),
dokuz önceden tanımlı hiper-parametre birleşiminin HİÇBİRİNDE naif ortalama-tahmin
tabanını geçememiş; 60 permütasyonluk sınamada gözlenen hata şansla ayırt
edilememiştir (p=0,92). Bu sonuç, doğrusal delta-yıl varsayımının GEÇERSİZ
olduğunu KANITLAMAZ; yalnızca mevcut örneklem büyüklüğünde (n=23) bu varsayımı
DOĞRULAYAN bir kanıt bulunamadığını gösterir.

Kullanım
--------
>>> from duration_formula import estimate_duration_rule_based
>>> estimate_duration_rule_based("opioid", mean_delta=0.12, std_delta=0.03)
{'estimated_years': ..., 'ci_lower': ..., 'ci_upper': ..., 'validated': False, ...}
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Optional

# --- kod havuzundan birebir alınan sınıf sabitleri (modules/substance_detection.py) ---
SUBSTANCE_CONSTANTS: Dict[str, Dict] = {
    "tobacco":    {"direction": "hypo",  "reference_beta_healthy": 0.85, "threshold_delta": 0.05,
                   "max_delta": 0.40, "years_per_delta": 2.5,
                   "kaynak_marker": "Joehanes vd., 2016 (Circ Cardiovasc Genet)"},
    "alcohol":    {"direction": "hypo",  "reference_beta_healthy": 0.80, "threshold_delta": 0.05,
                   "max_delta": 0.30, "years_per_delta": 3.0,
                   "kaynak_marker": "kod havuzu — madde sınıfı varsayılan değeri"},
    "cannabis":   {"direction": "hypo",  "reference_beta_healthy": 0.75, "threshold_delta": 0.04,
                   "max_delta": 0.25, "years_per_delta": 4.0,
                   "kaynak_marker": "Markunas vd., 2021 (Clin Epigenetics)"},
    "opioid":     {"direction": "hyper", "reference_beta_healthy": 0.35, "threshold_delta": 0.07,
                   "max_delta": 0.35, "years_per_delta": 2.5,
                   "kaynak_marker": "Doehring vd., 2013 (Pharmacogenomics)"},
    "stimulant":  {"direction": "hyper", "reference_beta_healthy": 0.40, "threshold_delta": 0.05,
                   "max_delta": 0.30, "years_per_delta": 2.5,
                   "kaynak_marker": "kod havuzu — madde sınıfı varsayılan değeri"},
    "synthetic_cannabinoid": {"direction": "hyper", "reference_beta_healthy": 0.72,
                   "threshold_delta": 0.06, "max_delta": 0.35, "years_per_delta": 2.0,
                   "kaynak_marker": "Markunas vd., 2021 (Clin Epigenetics) — is_synthetic=True dalı"},
}

# --- eroin (GSE98203) üzerinde yürütülen bağımsız doğrulama denemesinin sonucu ---
HEROIN_VALIDATION = {
    "kaynak_veri_seti": "GSE98203", "n": 23, "sure_araligi_yil": (0.375, 10.0),
    "taban_mae_yil": 1.69, "en_iyi_model_mae_yil": 1.945, "en_iyi_model_r": -0.229,
    "permutasyon_n": 60, "permutasyon_p": 0.92,
    "sonuc": "doğrusal delta-yıl varsayımını destekleyen bir sinyal n=23'te saptanamadı",
}


@dataclass
class DurationFormulaResult:
    substance_key: str
    estimated_years: float
    ci_lower: float
    ci_upper: float
    validated: bool
    validation_note: str
    formula_note: str


def estimate_duration_rule_based(substance_key: str, mean_delta: float,
                                  std_delta: float = 0.05) -> Dict:
    """Kod havuzunun GERÇEK formülünü birebir uygular. Çıktı HER ZAMAN
    validated=False ile birlikte döner — hiçbir madde için kalibre edilmiş bir
    doğrulama yoktur; eroin için AYRICA olumsuz bir doğrulama denemesi vardır."""
    c = SUBSTANCE_CONSTANTS.get(substance_key)
    if c is None:
        raise KeyError(f"'{substance_key}' için sınıf sabiti tanımlı değil.")
    normalized = min(mean_delta, c["max_delta"]) / c["max_delta"]
    est_years = normalized * (c["max_delta"] / c["threshold_delta"]) * c["years_per_delta"]
    ci_width = 1.96 * std_delta * c["years_per_delta"]

    note = ("years_per_delta = %.1f; bu sabit uzman tahminiyle atanmıştır, kalibre "
            "edilmiş bir çalışmaya dayanmamaktadır (kaynak marker ilişkisi: %s)."
            % (c["years_per_delta"], c["kaynak_marker"]))
    if substance_key == "opioid":
        v = HEROIN_VALIDATION
        val_note = ("Bu madde sınıfı için BAĞIMSIZ DOĞRULAMA DENENMİŞTİR (n=%d, %s): %s "
                    "(taban MAE=%.2f yıl, model MAE=%.2f yıl, permütasyon p=%.2f)."
                    % (v["n"], v["kaynak_veri_seti"], v["sonuc"], v["taban_mae_yil"],
                       v["en_iyi_model_mae_yil"], v["permutasyon_p"]))
    else:
        val_note = "Bu madde sınıfı için gerçek etiketle bağımsız bir doğrulama denemesi yapılmamıştır."

    return DurationFormulaResult(
        substance_key=substance_key, estimated_years=round(est_years, 1),
        ci_lower=round(max(0.5, est_years - ci_width), 1),
        ci_upper=round(est_years + ci_width, 1),
        validated=False, validation_note=val_note, formula_note=note).__dict__
