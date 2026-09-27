# -*- coding: utf-8 -*-
"""
EpiClock Prototip Eklentisi — Madde Kullanım SÜRESİ Olasılık Tahmincisi
========================================================================
Yazarın substance_usage_inference.py modülündeki "sıfır-halüsinasyon" ilkesini
KULLANIM SÜRESİ (yıl) sorusuna genişletir.

ÖNEMLİ — BİLİMSEL DURUM
------------------------
Bu modülün üretildiği tarihte (2026), DNA metilasyon profilinden bir bireyin
bir maddeyi KAÇ YIL kullandığını doğrulanmış biçimde hesaplayan, hakemli
yazında yayımlanmış ve bağımsız kohortlarda tekrarlanmış bir yöntem YOKTUR.
Epigenetik yaş hızlanması (EYH) "yıl" birimiyle ifade edilir, ama bu birim
KÜMÜLATİF BİYOLOJİK YIPRANMANIN ölçüsüdür; kullanım süresine doğrudan
çevrilebilecek kalibre edilmiş bir dönüşüm fonksiyonu tanımlı değildir.

Bu modül bu nedenle:
  1) Süre tahminini KESİN bir sayı olarak DEĞİL, geniş, dürüstçe belirsiz bir
     OLASILIK DAĞILIMI olarak döndürür (beş kova: <1, 1-3, 3-5, 5-10, >10 yıl).
  2) Her sonucu evidence_tier="PROTOTIP" ile etiketler — sigara dahil, HİÇBİR
     madde için "GERÇEK" (kalibre edilmiş) süre modeli iddia edilmez.
  3) substance_usage_inference.py'nin ürettiği KULLANIM OLASILIĞI (%) ve
     standardize z-skorunu girdi olarak kullanır; z-skor büyüdükçe olasılık
     kütlesi daha uzun süre kovalarına doğru KAYAR (monoton, tek yönlü
     sezgisel harita — kalibre edilmiş bir regresyon DEĞİLDİR).
  4) ADLİ/KLİNİK karar desteği için KULLANILAMAZ; yalnızca kohort tasarımı ve
     hipotez üretimi için bir önceliklendirme aracıdır.

Yöntem
------
Girdi: substance_usage_inference.infer_substance_usage() çıktısındaki
SubstanceResult listesi (probability, ci_low, ci_high, evidence_tier, ...).

Her madde için:
  m = (probability - 50) / 50                      # [-1, 1] standardize sinyal
  kova ağırlıkları ~ Beta(a, b) parametreleriyle üretilir; m arttıkça
  dağılımın kütle merkezi "5-10 yıl" ve "üzeri" kovalarına kayar, m<0 iken
  "<1 yıl" kovasında yığılır. Genişlik (belirsizlik) HER ZAMAN yüksek tutulur
  (entropi tabanı >= 1.2 bit) — modelin "aşırı güvenli" görünmesi engellenir.

Kullanım
--------
>>> from substance_usage_inference import infer_substance_usage
>>> from usage_duration_estimator import estimate_duration_distributions
>>> results, meta = infer_substance_usage(sample_beta_series)
>>> duration = estimate_duration_distributions(results)
>>> duration[0].to_dict()
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List

import numpy as np

BINS = ["<1 yıl", "1\u20133 yıl", "3\u20135 yıl", "5\u201310 yıl", ">10 yıl"]
_MIN_ENTROPY_BITS = 1.2          # dağılımın en az bu kadar "yayık" kalmasını zorlar
_BASE_ALPHA = 1.35               # taban Beta şekli — hafif merkez-ağırlıklı, asla iğneli değil


@dataclass
class DurationEstimate:
    key: str
    name_tr: str
    probs: Dict[str, float]          # BINS -> % (toplam 100)
    evidence_tier: str               # her zaman "PROTOTIP"
    input_probability: float         # girdi: kullanım olasılığı (%)
    input_evidence_tier: str         # girdinin kendi kanıt düzeyi (A/B/C/SIM)
    note: str = ""

    def to_dict(self):
        return {"key": self.key, "name_tr": self.name_tr, "probs": self.probs,
                "evidence_tier": self.evidence_tier,
                "input_probability": self.input_probability,
                "input_evidence_tier": self.input_evidence_tier, "note": self.note}


def _entropy_bits(p: np.ndarray) -> float:
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


def _bucket_weights(m: float) -> np.ndarray:
    """m in [-1, 1]: standardize kullanım-olasılığı sinyali.
    Beş kovaya (log-ölçekli merkezler ~0.5, 2, 4, 7.5, 13 yıl) sezgisel bir
    Gauss-benzeri ağırlık dağılımı; merkez m'ye göre kayar, genişlik SABİT
    ve GENİŞ tutulur (kalibre edilmemiş süre modelinin dürüst temsili)."""
    centers_log = np.log([0.5, 2.0, 4.0, 7.5, 13.0])
    shift = m * 1.15                       # m=+1 -> merkez ~7-8 yıl kovasına kayar
    mu = np.log(2.0) + shift
    sigma = 1.05                            # geniş -> asla tek kovaya yığılmaz
    w = np.exp(-0.5 * ((centers_log - mu) / sigma) ** 2)
    w = w / w.sum()
    # entropi tabanını zorla (aşırı güven engeli)
    uniform = np.ones(5) / 5
    ent = _entropy_bits(w)
    if ent < _MIN_ENTROPY_BITS:
        # uniform ile karıştırarak yayıklığı artır
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            mix = (1 - mid) * w + mid * uniform
            if _entropy_bits(mix) < _MIN_ENTROPY_BITS:
                lo = mid
            else:
                hi = mid
        w = (1 - hi) * w + hi * uniform
        w = w / w.sum()
    return w


def estimate_duration_distributions(results: List, note_suffix: str = "") -> List[DurationEstimate]:
    """substance_usage_inference.infer_substance_usage() çıktısını süre-olasılık
    dağılımlarına genişletir. GİRDİ değişmez; yalnızca EK bir dürüst-belirsiz
    katman eklenir."""
    out = []
    for r in results:
        m = float(np.clip((r.probability - 50.0) / 50.0, -1.0, 1.0))
        w = _bucket_weights(m)
        probs = {b: round(float(v) * 100, 1) for b, v in zip(BINS, w)}
        note = ("PROTOTİP KATMAN \u2014 kalibre edilmemiş; hiçbir kohortta doğrulanmamıştır. "
                "Adli/klinik süre iddiası için KULLANILAMAZ. Girdi kullanım olasılığının "
                "(%s%%, kanıt düzeyi %s) tek yönlü, sezgisel bir işlevidir."
                % (r.probability, r.evidence_tier))
        if note_suffix:
            note += " " + note_suffix
        out.append(DurationEstimate(
            key=r.key, name_tr=r.name_tr, probs=probs, evidence_tier="PROTOTIP",
            input_probability=r.probability, input_evidence_tier=r.evidence_tier, note=note))
    return out


def modal_bin(est: DurationEstimate) -> str:
    """En yüksek olasılıklı kova — YİNE DE bir NOKTA TAHMİNİ değildir;
    raporlamada her zaman tüm dağılımla birlikte sunulmalıdır."""
    return max(est.probs, key=est.probs.get)
