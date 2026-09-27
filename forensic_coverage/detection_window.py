# -*- coding: utf-8 -*-
"""
forensic_coverage.detection_window  (KA-08)
===========================================
Saptama penceresi. Kapsanan bir analit bile pencere disinda orneklenirse
negatif cikar; NEGATIF SONUCUN YORUMU icin pencere bilgisi zorunludur.

Model: tek bolmeli birinci derece eliminasyon. Parametreler (yarilanma omru,
gorunur dagilim hacmi, biyoyararlanim) YAYINDAN gelir; modul sabit uydurmaz.
Parametre verilmezse hata doner.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional


@dataclass
class PKParams:
    """Yayimlanmis farmakokinetik parametreler."""
    compound: str
    half_life_h: float
    vd_l_per_kg: float
    bioavailability: float = 1.0
    reference: str = ""


@dataclass
class WindowResult:
    compound: str
    matrix: str
    dose_mg: float
    body_weight_kg: float
    c0_ng_ml: float
    lod_ng_ml: float
    window_h: float
    detectable_now: bool
    interpretation: str
    reference: str = ""

    def as_row(self) -> Dict[str, object]:
        d = self.__dict__.copy()
        d["c0_ng_ml"] = round(self.c0_ng_ml, 3)
        d["window_h"] = round(self.window_h, 2)
        return d


def detection_window(pk: PKParams, dose_mg: float, lod_ng_ml: float,
                     body_weight_kg: float = 70.0, matrix: str = "kan",
                     elapsed_h: Optional[float] = None) -> WindowResult:
    """Verilen doz ve saptama alt siniri icin saptanabilirlik penceresi (saat)."""
    if pk.half_life_h <= 0 or pk.vd_l_per_kg <= 0:
        raise ValueError("yarilanma omru ve dagilim hacmi pozitif olmalidir")
    if lod_ng_ml <= 0:
        raise ValueError("saptama alt siniri (LOD) pozitif olmalidir")
    vd_l = pk.vd_l_per_kg * body_weight_kg
    c0 = (dose_mg * pk.bioavailability * 1e6) / (vd_l * 1000.0)  # ng/mL
    if c0 <= lod_ng_ml:
        win = 0.0
        interp = ("Bu dozda baslangic derisimi saptama alt sinirinin altinda; "
                  "yontem bu dozu hic saptamaz. Daha duyarli yontem veya "
                  "metabolit hedefleme gerekir.")
    else:
        win = pk.half_life_h * math.log2(c0 / lod_ng_ml)
        interp = (f"Analit yaklasik {win:.1f} saat boyunca saptanabilir kalir. "
                  "Bu surenin otesinde alinan negatif sonuc, kullanilmadigi "
                  "anlamina GELMEZ.")
    det = None
    if elapsed_h is not None:
        det = elapsed_h <= win
        interp += (f" Ornekleme {elapsed_h:.1f}. saatte yapilmis: "
                   f"{'pencere icinde' if det else 'PENCERE DISINDA -- yanlis negatif riski'}.")
    return WindowResult(compound=pk.compound, matrix=matrix, dose_mg=dose_mg,
                        body_weight_kg=body_weight_kg, c0_ng_ml=c0,
                        lod_ng_ml=lod_ng_ml, window_h=win,
                        detectable_now=bool(det) if det is not None else (win > 0),
                        interpretation=interp, reference=pk.reference)
