# -*- coding: utf-8 -*-
"""
EpiClock Prototip Eklentisi — Madde Başına Kullanım SÜRESİ Kestirim Kapasitesi
================================================================================
Bu modül, "her madde için DNA metilasyonundan kullanım süresi (yıl) kestir"
isteğinin dürüst biçimde ele alınmasıdır. Üç farklı kapasite durumu tanımlar ve
HER MADDE İÇİN GERÇEK durumunu bildirir — hiçbir maddeye sahte bir kalibrasyon
atfedilmez.

ÜÇ KAPASİTE DURUMU
------------------
1) LITERATUR_YAYIMLANMIŞ_KODDA_YOK
   Yazında geçerliliği kanıtlanmış bir yöntem VAR (örn. sigara için DNAm
   Pack-Years; Lu vd., 2019 — 172 CpG, eğitimde r=0,79, sınamada r=0,66),
   ANCAK bu kod havuzunda o yöntemin CpG-katsayı tablosu yeniden üretilmemiş;
   kod, paket-yılı kendi başına metilasyondan HESAPLAMIYOR, dışarıdan girdi
   olarak alıyor (bkz. modules/epigenetic_clocks.py::calculate_grimage,
   smoking_pack_years parametresi). Bu nedenle bu modül de sigara için bir
   sayı ÜRETMEZ; kaynağı gösterir.

2) KALIBRASYON_DENENDI_SINYAL_YOK  (yalnızca eroin)
   GSE98203 (prefrontal korteks nöronları) örnek meta verisinde GERÇEK
   kullanım süresi etiketleri bulunmaktadır (n=23; 0,375-10 yıl). Bu modülün
   geliştirilmesi sırasında, İÇ İÇE geçmiş bir tek-dışarıda-bırak (LOOCV)
   çapraz doğrulama ile dokuz önceden tanımlı hiper-parametre birleşiminde
   (K öznitelik sayısı x düzenlileştirme gücü) ElasticNet/Ridge regresyonu
   denenmiştir. SONUÇ: hiçbir yapılandırma naif ortalama-tahmin tabanını
   (MAE = 1,69 yıl) anlamlı biçimde geçmemiştir; en iyi yapılandırmada
   Pearson r = -0,23 (yanlış işaretli) ve 60 permütasyonluk sınamada
   p = 0,92 bulunmuştur — YANİ MEVCUT ÖRNEKLEM BÜYÜKLÜĞÜNDE (n=23) ÖĞRENİLEBİLİR
   BİR SİNYAL SAPTANAMAMIŞTIR. Bu, bir başarısızlık değil, dürüst bir negatif
   bulgudur; ayrıntılar HEROIN_CALIBRATION_RESULT içinde saklanır.

3) SÜRE_ETIKETI_YOK  (kalan tüm maddeler)
   Bu çalışmada taranan on beş veri setinin hiçbirinde alkol, kokain,
   metamfetamin, esrar, enjeksiyonla madde kullanımı, sentetik kannabinoid,
   MDMA ya da ketamin için GERÇEK bir kullanım-süresi alanı bulunmamaktadır
   (yalnızca maruziyet evet/hayır durumu ya da -in vitro deneylerde- doz
   bulunmaktadır). Bu maddeler için usage_duration_estimator.py'deki
   PROTOTİP sezgisel katman kullanılır: kalibre edilmemiş, geniş belirsizlikli,
   girdi kullanım-olasılığının tek yönlü işlevi.

Kullanım
--------
>>> from duration_capability import estimate_usage_duration
>>> estimate_usage_duration("smoking")["status"]
'LITERATUR_YAYIMLANMIŞ_KODDA_YOK'
>>> estimate_usage_duration("opioid")["status"]
'KALIBRASYON_DENENDI_SINYAL_YOK'
>>> estimate_usage_duration("cocaine", usage_result=some_SubstanceResult)["status"]
'SÜRE_ETIKETI_YOK'
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional

# ---------------------------------------------------------------------------
# Kaynak kodun doğrudan okunmasıyla saptanan gerçek kapasite durumu
# ---------------------------------------------------------------------------
CAPABILITY: Dict[str, str] = {
    "smoking":              "LITERATUR_YAYIMLANMIŞ_KODDA_YOK",
    "opioid":               "KALIBRASYON_DENENDI_SINYAL_YOK",
    "alcohol":              "SÜRE_ETIKETI_YOK",
    "cocaine":              "SÜRE_ETIKETI_YOK",
    "methamphetamine":      "SÜRE_ETIKETI_YOK",
    "cannabis":             "SÜRE_ETIKETI_YOK",
    "injection_drug_use":   "SÜRE_ETIKETI_YOK",
    "synthetic_cannabinoid":"SÜRE_ETIKETI_YOK",
    "mdma":                 "SÜRE_ETIKETI_YOK",
    "ketamine":             "SÜRE_ETIKETI_YOK",
    "benzodiazepine":       "SÜRE_ETIKETI_YOK",
    "amphetamine":          "SÜRE_ETIKETI_YOK",
}

HEROIN_CALIBRATION_RESULT = {
    "kaynak_veri_seti": "GSE98203",
    "doku": "prefrontal korteks nöronları (postmortem)",
    "n_etiketli_ornek": 23,
    "sure_araligi_yil": (0.375, 10.0),
    "yontem": "iç içe LOOCV; öznitelik seçimi (|Pearson r| top-K) yalnızca "
              "eğitim katmanında; ElasticNet ve Ridge; 9 önceden tanımlı "
              "(K, düzenlileştirme) birleşimi",
    "taban_mae_yil": 1.69,          # ortalama-tahmin (öznitelik kullanmayan) taban
    "en_iyi_model_mae_yil": 1.945,
    "en_iyi_model_pearson_r": -0.229,
    "permutasyon_n": 60,
    "permutasyon_p": 0.92,
    "sonuc": "HİÇBİR yapılandırma tabanı geçmedi; korelasyon yanlış işaretli; "
             "permütasyon sınaması şansla ayırt edilemez bulundu (p=0,92). "
             "n=23 ile öğrenilebilir bir süre sinyali SAPTANAMAMIŞTIR.",
}


@dataclass
class DurationCapabilityReport:
    key: str
    status: str
    point_estimate_years: Optional[float] = None
    distribution: Optional[Dict[str, float]] = None
    detail: str = ""

    def to_dict(self):
        return {"key": self.key, "status": self.status,
                "point_estimate_years": self.point_estimate_years,
                "distribution": self.distribution, "detail": self.detail}


def estimate_usage_duration(key: str, usage_result=None) -> Dict:
    """Tek giriş noktası. HİÇBİR koşulda kalibre edilmemiş bir nokta tahmini
    'kesin süre' olarak döndürmez; her zaman durumu ve varsa dürüst geniş
    dağılımı birlikte verir."""
    status = CAPABILITY.get(key, "SÜRE_ETIKETI_YOK")

    if status == "LITERATUR_YAYIMLANMIŞ_KODDA_YOK":
        rep = DurationCapabilityReport(
            key=key, status=status,
            detail="Yazında DNAm Pack-Years (Lu vd., 2019; 172 CpG; egitim r=0,79, "
                   "sınama r=0,66) doğrulanmış bir yöntemdir; bu kod havuzu CpG "
                   "katsayı tablosunu içermediğinden burada hesaplanamaz. "
                   "Paket-yılı gerekiyorsa yazarın orijinal 172-CpG katsayı "
                   "tablosu ayrıca temin edilip modüle eklenmelidir.")
        return rep.to_dict()

    if status == "KALIBRASYON_DENENDI_SINYAL_YOK":
        r = HEROIN_CALIBRATION_RESULT
        rep = DurationCapabilityReport(
            key=key, status=status,
            detail=("Gerçek etiketle (n=%d, %s) kalibrasyon denendi; sonuç: %s "
                     "(taban MAE=%.2f yıl, en iyi model MAE=%.2f yıl, r=%.2f, "
                     "permütasyon p=%.2f). Bu nedenle NOKTA TAHMİNİ değil, yalnızca "
                     "PROTOTİP sezgisel dağılım aşağıda sunulmaktadır."
                     % (r["n_etiketli_ornek"], r["kaynak_veri_seti"], r["sonuc"],
                        r["taban_mae_yil"], r["en_iyi_model_mae_yil"],
                        r["en_iyi_model_pearson_r"], r["permutasyon_p"])))
        if usage_result is not None:
            from usage_duration_estimator import estimate_duration_distributions
            d = estimate_duration_distributions([usage_result],
                note_suffix="(Bu madde için KALİBRASYON DENENMİŞ VE BAŞARISIZ OLMUŞTUR; "
                            "aşağıdaki dağılım yalnızca sezgisel tabana geri düşüştür.)")[0]
            rep.distribution = d.probs
        return rep.to_dict()

    # SÜRE_ETIKETI_YOK -> yalnızca prototip sezgisel katman
    rep = DurationCapabilityReport(
        key=key, status=status,
        detail="Bu madde için hiçbir veri setinde gerçek kullanım-süresi etiketi "
               "yoktur; kalibrasyon denenmemiştir (denenecek etiket mevcut değildir). "
               "Aşağıdaki dağılım PROTOTİP sezgisel katmandır.")
    if usage_result is not None:
        from usage_duration_estimator import estimate_duration_distributions
        d = estimate_duration_distributions([usage_result])[0]
        rep.distribution = d.probs
    return rep.to_dict()


def capability_table() -> list:
    """Tüm maddelerin kapasite durumunu tek tabloda döndürür (rapor/şekil için)."""
    order = ["smoking", "opioid", "alcohol", "cocaine", "methamphetamine",
             "cannabis", "injection_drug_use", "synthetic_cannabinoid",
             "mdma", "ketamine", "benzodiazepine", "amphetamine"]
    return [(k, CAPABILITY[k]) for k in order if k in CAPABILITY]
