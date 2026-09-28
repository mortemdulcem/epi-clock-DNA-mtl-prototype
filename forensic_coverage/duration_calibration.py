# -*- coding: utf-8 -*-
"""
forensic_coverage.duration_calibration  (KA-18)
===============================================
Kullanim suresi kestirimi icin KAPILI (gated) kalibrasyon cercevesi.

NEDEN BU MODUL BOYLE YAZILDI
----------------------------
Kod havuzunda kullanim suresini delta -> yil DOGRUSAL donusumuyle hesaplayan
kural tabanli bir formul zaten mevcuttur (alti ayri modulde bagimsiz olarak
uygulanmistir). O formulun `years_per_delta` sabitleri UZMAN TAHMINIYLE
atanmistir; kalibre edilmis, yayimlanmis bir donusum orani hicbir madde sinifi
icin mevcut degildir. Elde gercek kullanim-suresi etiketi tasiyan tek veri
setiyle (GSE98203, eroin, n=23) yurutulen sizintisiz ic ice LOOCV denemesinde
anlamli bir sinyal SAPTANAMAMISTIR (bkz. PRIOR_ATTEMPTS).

Bu modul, o formulu "calisiyor" gibi sunmak yerine tersini yapar: bir madde
sinifi icin yil cinsinden cikti uretilmesini, ON TANIMLI bir kalibrasyon
kapisini gecmesine BAGLAR. Kapi gecilmezse `estimate()` sayi DONDURMEZ,
`NotCalibratedError` yukseltir. Boylece:

  * Dogrulanmamis bir kestirim yanlislikla rapora giremez.
  * Etiketli kohort geldiginde ayni cerceve dogrulamayi yurutur ve gecerse
    ciktiyi kendiliginden acar.
  * Kapinin olcutleri kodda sabittir; sonradan sonuca gore gevsetilemez.

KAPI OLCUTLERI (on tanimli)
---------------------------
  1) n >= MIN_N                                 -- yeterli ornek
  2) MAE < taban MAE x (1 - MIN_IMPROVEMENT)    -- naif ortalamayi yenmeli
  3) permutasyon p < MAX_P                      -- sansa karsi anlamli
  4) Pearson r > MIN_R                          -- isaret dogru ve yeterli buyuklukte

Sizinti karsiti tasarim: ozellik secimi ve olceklendirme YALNIZCA egitim
katlaminda yapilir; dis katlamdaki ornek hicbir asamada gorulmez.

Bagimlilik: yok (yalnizca Python standart kutuphanesi). Kucuk n ve
K <= MAX_FEATURES icin saf Python dogrusal cebir kullanilir.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

MIN_N = 60
MIN_IMPROVEMENT = 0.15
MAX_P = 0.05
MIN_R = 0.40
MAX_FEATURES = 50

STATUS_VALIDATED = "DOĞRULANDI"
STATUS_NO_SIGNAL = "SİNYAL_SAPTANAMADI"
STATUS_INSUFFICIENT = "VERİ_YETERSİZ"
STATUS_UNTESTED = "DENENMEDİ"

#: Yurutulmus bagimsiz dogrulama denemelerinin kalici kaydi.
PRIOR_ATTEMPTS: Dict[str, Dict] = {
    "opioid": {
        "veri_seti": "GSE98203 (eroin, prefrontal korteks nöronları, postmortem)",
        "n": 23,
        "etiket": "GEO örnek karakteristik alanından ayrıştırılmış kullanım "
                  "süresi (0,375–10 yıl)",
        "yontem": "Sızıntısız iç içe LOOCV; özellik seçimi yalnızca eğitim "
                  "katlamında; ElasticNet/Ridge; 3x3 önceden bildirilmiş ızgara",
        "taban_mae_yil": 1.69,
        "en_iyi_model_mae_yil": 1.945,
        "pearson_r": -0.229,
        "permutasyon_p": 0.92,
        "sonuc": STATUS_NO_SIGNAL,
        "yorum": ("Hiçbir yapılandırma naif ortalama tahminini yenememiştir; "
                  "r ters işaretlidir ve permütasyon sınaması anlamsızdır. "
                  "n=23'te öğrenilebilir sinyal saptanamamıştır."),
    },
}


class NotCalibratedError(RuntimeError):
    """Kalibrasyon kapisi gecilmedigi icin yil cinsinden cikti uretilemez."""


@dataclass
class CalibrationResult:
    substance_key: str
    status: str
    n: int
    baseline_mae: Optional[float] = None
    model_mae: Optional[float] = None
    pearson_r: Optional[float] = None
    permutation_p: Optional[float] = None
    n_features: Optional[int] = None
    gate: Dict = field(default_factory=dict)
    reason: str = ""

    @property
    def usable(self) -> bool:
        return self.status == STATUS_VALIDATED


def _mean(v: Sequence[float]) -> float:
    return sum(v) / len(v) if v else 0.0


def _std(v: Sequence[float]) -> float:
    if len(v) < 2:
        return 0.0
    m = _mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def _pearson(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) < 3:
        return 0.0
    ma, mb = _mean(a), _mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    return 0.0 if da == 0 or db == 0 else num / (da * db)


def _solve(A: List[List[float]], b: List[float]) -> Optional[List[float]]:
    """Gauss-Jordan ile Ax=b; tekil matriste None."""
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[piv][c]) < 1e-12:
            return None
        M[c], M[piv] = M[piv], M[c]
        pv = M[c][c]
        M[c] = [v / pv for v in M[c]]
        for r in range(n):
            if r != c and M[r][c]:
                f = M[r][c]
                M[r] = [vr - f * vc for vr, vc in zip(M[r], M[c])]
    return [M[i][n] for i in range(n)]


def _ridge_fit(X: List[List[float]], y: Sequence[float], lam: float
               ) -> Optional[Tuple[List[float], float]]:
    n, k = len(X), len(X[0])
    my = _mean(y)
    yc = [v - my for v in y]
    XtX = [[sum(X[i][a] * X[i][b] for i in range(n)) + (lam if a == b else 0.0)
            for b in range(k)] for a in range(k)]
    Xty = [sum(X[i][a] * yc[i] for i in range(n)) for a in range(k)]
    w = _solve(XtX, Xty)
    return (w, my) if w is not None else None


def _select_features(X: List[List[float]], y: Sequence[float], top_k: int) -> List[int]:
    scores = []
    for j in range(len(X[0])):
        col = [row[j] for row in X]
        scores.append((abs(_pearson(col, y)), j))
    scores.sort(key=lambda t: -t[0])
    return [j for _, j in scores[:min(top_k, len(X[0]), MAX_FEATURES)]]


def _loocv(X: List[List[float]], y: Sequence[float], top_k: int, lam: float
           ) -> Tuple[List[float], List[float]]:
    """Sizintisiz LOOCV: secim ve olceklendirme YALNIZCA egitim katlaminda."""
    preds, obs = [], []
    n = len(X)
    for i in range(n):
        tr = [j for j in range(n) if j != i]
        Xtr_full = [X[j] for j in tr]; ytr = [y[j] for j in tr]
        sel = _select_features(Xtr_full, ytr, top_k)
        mus = [_mean([X[j][c] for j in tr]) for c in sel]
        sds = [_std([X[j][c] for j in tr]) or 1.0 for c in sel]
        Xtr = [[(X[j][c] - mus[q]) / sds[q] for q, c in enumerate(sel)] for j in tr]
        fit = _ridge_fit(Xtr, ytr, lam)
        if fit is None:
            preds.append(_mean(ytr)); obs.append(y[i]); continue
        w, my = fit
        xi = [(X[i][c] - mus[q]) / sds[q] for q, c in enumerate(sel)]
        preds.append(my + sum(wj * xj for wj, xj in zip(w, xi)))
        obs.append(y[i])
    return preds, obs


def calibrate(substance_key: str, X: Sequence[Sequence[float]], y: Sequence[float],
              top_k: int = 20, lam: float = 1.0, n_permutations: int = 200,
              seed: int = 0) -> CalibrationResult:
    """Kalibrasyon kapisini yurutur. Kapi gecilmezse status != DOĞRULANDI."""
    n = len(y)
    gate = {"MIN_N": MIN_N, "MIN_IMPROVEMENT": MIN_IMPROVEMENT,
            "MAX_P": MAX_P, "MIN_R": MIN_R}
    if n < MIN_N:
        return CalibrationResult(
            substance_key, STATUS_INSUFFICIENT, n, gate=gate,
            reason=(f"n={n} < MIN_N={MIN_N}. Bu örneklem büyüklüğünde kalibrasyon "
                    "denemesi yürütülse bile sonuç genellenemez; kapı geçilemez."))

    Xl = [list(r) for r in X]
    preds, obs = _loocv(Xl, list(y), top_k, lam)
    mae = _mean([abs(p - o) for p, o in zip(preds, obs)])
    base = _mean([abs(_mean(obs) - o) for o in obs])
    r = _pearson(preds, obs)

    rng = random.Random(seed)
    worse = 0
    yp = list(y)
    for _ in range(n_permutations):
        rng.shuffle(yp)
        pp, oo = _loocv(Xl, yp, top_k, lam)
        if _mean([abs(a - b) for a, b in zip(pp, oo)]) <= mae:
            worse += 1
    p = (worse + 1) / (n_permutations + 1)

    if (mae < base * (1 - MIN_IMPROVEMENT)) and (p < MAX_P) and (r > MIN_R):
        return CalibrationResult(substance_key, STATUS_VALIDATED, n, round(base, 3),
                                 round(mae, 3), round(r, 3), round(p, 4), top_k, gate,
                                 "Kapının dört ölçütü de karşılandı; çıktı açılır.")
    fails = []
    if not mae < base * (1 - MIN_IMPROVEMENT):
        fails.append(f"MAE={mae:.3f} taban {base:.3f}'ü yeterince yenmedi")
    if not p < MAX_P:
        fails.append(f"permütasyon p={p:.3f} ≥ {MAX_P}")
    if not r > MIN_R:
        fails.append(f"r={r:.3f} ≤ {MIN_R}")
    return CalibrationResult(substance_key, STATUS_NO_SIGNAL, n, round(base, 3),
                             round(mae, 3), round(r, 3), round(p, 4), top_k, gate,
                             "Kapı geçilemedi: " + "; ".join(fails) + ".")


@dataclass
class GatedDurationEstimator:
    """Yil cinsinden ciktiyi YALNIZCA kalibrasyon gecilmisse uretir."""
    substance_key: str
    calibration: Optional[CalibrationResult] = None

    def status(self) -> Dict:
        prior = PRIOR_ATTEMPTS.get(self.substance_key)
        c = self.calibration
        return {
            "madde": self.substance_key,
            "durum": (c.status if c else
                      (prior["sonuc"] if prior else STATUS_UNTESTED)),
            "cikti_uretilebilir": bool(c and c.usable),
            "onceki_deneme": prior,
            "gerekce": (c.reason if c else
                        (prior["yorum"] if prior else
                         "Bu madde sınıfı için gerçek etiketle bağımsız bir "
                         "doğrulama denemesi yapılmamıştır.")),
        }

    def estimate(self, features: Sequence[float]) -> float:
        st = self.status()
        if not st["cikti_uretilebilir"]:
            raise NotCalibratedError(
                f"'{self.substance_key}' için kullanım süresi çıktısı üretilemez. "
                f"Durum: {st['durum']}. {st['gerekce']} "
                "Kapı geçilmeden yıl cinsinden değer döndürülmez.")
        raise NotCalibratedError(
            "Kalibrasyon geçilmiş ancak bu sürümde kestirim katsayıları "
            "saklanmamaktadır; calibrate() çıktısını modele bağlayın.")
