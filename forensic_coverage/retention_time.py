# -*- coding: utf-8 -*-
"""
forensic_coverage.retention_time  (KA-05)
=========================================
Kromatografik alikonma zamani (RT) kestirimi -- nicel yapi-alikonma iliskisi
(QSRR). Suheli taramasinda yanlis pozitifleri daraltir: dogru kutle tek basina
izobarik bilesikleri ayirmaz, RT penceresi ayirir.

Tasarim ilkesi: RT laboratuvara ozgudur (kolon, gradiyent, mobil faz). Bu
nedenle modul SABIT bir model tasimaz; kendi referans standartlarinizla
kalibre edilir. Kalibrasyonsuz kullanildiginda kestirim DONMEZ, hata verir --
uydurma bir RT bildirmemek icin bilincli bir tercih.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple


@dataclass
class QSRRModel:
    """logP -> RT dogrusal kalibrasyonu (en kucuk kareler)."""
    slope: float = 0.0
    intercept: float = 0.0
    n: int = 0
    r2: float = 0.0
    rmse_min: float = 0.0
    column: str = ""
    gradient: str = ""
    fitted: bool = False

    def predict(self, logp: float) -> Tuple[float, float, float]:
        """(RT, alt_pencere, ust_pencere) -- pencere +/- 2*RMSE."""
        if not self.fitted:
            raise RuntimeError(
                "QSRR modeli kalibre edilmedi. Kendi referans standartlarinizla "
                "fit() cagirin; kalibrasyonsuz RT kestirimi bildirilmemelidir.")
        rt = self.slope * logp + self.intercept
        w = 2.0 * self.rmse_min
        return (rt, max(0.0, rt - w), rt + w)


def fit(logp_values: Sequence[float], rt_values: Sequence[float],
        column: str = "", gradient: str = "") -> QSRRModel:
    """Kendi standartlarinizin (logP, RT) ciftlerinden model kalibre eder."""
    x = [float(v) for v in logp_values]
    y = [float(v) for v in rt_values]
    n = len(x)
    if n != len(y) or n < 3:
        raise ValueError("kalibrasyon icin en az 3 eslesmis (logP, RT) cifti gerekir")
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("logP degerleri ayni; egim hesaplanamaz")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    slope = sxy / sxx
    intercept = my - slope * mx
    pred = [slope * a + intercept for a in x]
    ss_res = sum((b - p) ** 2 for b, p in zip(y, pred))
    ss_tot = sum((b - my) ** 2 for b in y)
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0
    rmse = (ss_res / n) ** 0.5
    return QSRRModel(slope=slope, intercept=intercept, n=n, r2=r2,
                     rmse_min=rmse, column=column, gradient=gradient, fitted=True)
