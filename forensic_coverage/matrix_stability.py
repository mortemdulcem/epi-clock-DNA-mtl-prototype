# -*- coding: utf-8 -*-
"""
forensic_coverage.matrix_stability  (KA-07)
===========================================
Matris ve postmortem kararlilik modeli. "Olum ya da yasarken" ayrimi burada
karsilanir: ayni bilesik canlida kanda saptanirken postmortem kanda bozunmus,
karacigerde birikmis olabilir.

TASARIM ILKESI -- kritik: bu modul kararlilik sabiti UYDURMAZ. Parametreler
yayimlanmis calismalardan yuklenir (CSV). Parametre yoksa sonuc
`data_available=False` ile doner ve yorum "veri yok -- bu matris icin kararlilik
bilinmiyor" olur. Kalibre edilmemis bir sabiti gercek deger gibi sunmamak icin
bilincli bir tercihtir.
"""
from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Iterable, List, Optional, Tuple


class Matrix(str, Enum):
    BLOOD_AM = "kan (antemortem)"
    BLOOD_PM = "kan (postmortem)"
    URINE = "idrar"
    VITREOUS = "vitreus humor"
    LIVER = "karaciger"
    MUSCLE = "kas"
    HAIR = "sac"
    BILE = "safra"


@dataclass(frozen=True)
class StabilityParam:
    """Tek bir (bilesik sinifi, matris) icin yayimlanmis kararlilik parametresi."""
    compound_class: str
    matrix: Matrix
    half_life_days: Optional[float] = None      # matriste bozunma yarilanma omru
    pm_redistribution_ratio: Optional[float] = None  # C_kalp/C_periferik
    recovery_pct: Optional[float] = None
    storage_temp_c: Optional[float] = None
    reference: str = ""


@dataclass
class StabilityAssessment:
    compound_class: str
    matrix: str
    data_available: bool
    remaining_fraction: Optional[float]
    pm_redistribution_ratio: Optional[float]
    recovery_pct: Optional[float]
    interpretation: str
    action: str
    reference: str = ""

    def as_row(self) -> Dict[str, object]:
        d = self.__dict__.copy()
        if self.remaining_fraction is not None:
            d["remaining_fraction"] = round(self.remaining_fraction, 4)
        return d


class StabilityModel:
    """Yayimlanmis parametrelerden matris kararliligi degerlendirir."""

    def __init__(self, params: Optional[Iterable[StabilityParam]] = None):
        self._p: Dict[Tuple[str, str], StabilityParam] = {}
        for p in params or []:
            self._p[(p.compound_class.strip().lower(), p.matrix.value)] = p

    @classmethod
    def from_csv(cls, path: str) -> "StabilityModel":
        """Sutunlar: compound_class, matrix, half_life_days,
        pm_redistribution_ratio, recovery_pct, storage_temp_c, reference
        matrix degeri Matrix enum degerlerinden biri olmalidir.
        """
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        vals = {m.value: m for m in Matrix}
        out = cls()
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                mx = vals.get((row.get("matrix") or "").strip())
                if mx is None:
                    continue
                def _f(k):
                    v = (row.get(k) or "").strip()
                    return float(v) if v else None
                p = StabilityParam(
                    compound_class=(row.get("compound_class") or "").strip(),
                    matrix=mx, half_life_days=_f("half_life_days"),
                    pm_redistribution_ratio=_f("pm_redistribution_ratio"),
                    recovery_pct=_f("recovery_pct"),
                    storage_temp_c=_f("storage_temp_c"),
                    reference=(row.get("reference") or "").strip())
                out._p[(p.compound_class.lower(), mx.value)] = p
        return out

    def assess(self, compound_class: str, matrix: Matrix,
               interval_days: float = 0.0) -> StabilityAssessment:
        """Verilen postmortem/depolama araligi icin kalan analit orani."""
        p = self._p.get((compound_class.strip().lower(), matrix.value))
        if p is None:
            return StabilityAssessment(
                compound_class=compound_class, matrix=matrix.value,
                data_available=False, remaining_fraction=None,
                pm_redistribution_ratio=None, recovery_pct=None,
                interpretation="Bu (bilesik sinifi, matris) cifti icin yayimlanmis "
                               "kararlilik verisi yuklenmemistir; kararlilik BILINMIYOR.",
                action="Yayin taramasi yapip parametreyi CSV ile yukleyin veya "
                       "kurum ici kararlilik calismasi planlayin.")
        frac = None
        if p.half_life_days and p.half_life_days > 0 and interval_days >= 0:
            frac = math.pow(0.5, interval_days / p.half_life_days)
        if frac is None:
            interp = "Yarilanma omru verisi yok; yalnizca yeniden dagilim/geri kazanim bilgisi var."
            act = "Kantitatif yorum icin kararlilik calismasi gerekir."
        elif frac >= 0.8:
            interp = f"Analit bu aralikta buyuk olcude korunur (kalan ~%{frac*100:.0f})."
            act = "Standart is akisi yeterli."
        elif frac >= 0.5:
            interp = f"Belirgin kayip beklenir (kalan ~%{frac*100:.0f})."
            act = "Sonucu kayip payiyla yorumlayin; alternatif matris de ornekleyin."
        else:
            interp = f"Ciddi kayip beklenir (kalan ~%{frac*100:.0f}); yanlis negatif riski yuksek."
            act = ("Alternatif matrise gecin (or. karaciger/vitreus/sac) ve "
                   "metabolit hedefleyin.")
        if p.pm_redistribution_ratio and p.pm_redistribution_ratio > 1.5:
            act += " Postmortem yeniden dagilim belirgin; periferik kan ornegi tercih edin."
        return StabilityAssessment(
            compound_class=compound_class, matrix=matrix.value, data_available=True,
            remaining_fraction=frac, pm_redistribution_ratio=p.pm_redistribution_ratio,
            recovery_pct=p.recovery_pct, interpretation=interp, action=act,
            reference=p.reference)

    def matrix_ranking(self, compound_class: str,
                       interval_days: float) -> List[Dict[str, object]]:
        """Bu bilesik sinifi icin hangi matrisin once ornekleneceğini siralar."""
        res = [self.assess(compound_class, m, interval_days) for m in Matrix]
        res.sort(key=lambda a: (not a.data_available,
                                -(a.remaining_fraction or 0.0)))
        return [a.as_row() for a in res]
