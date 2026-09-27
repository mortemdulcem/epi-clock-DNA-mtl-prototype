# -*- coding: utf-8 -*-
"""
forensic_coverage.uncertainty  (KA-12)
======================================
Olcum belirsizligi butcesi. Adli raporun mahkemede savunulabilmesi icin
olcum belirsizliginin bildirilmesi gerekir (ISO/IEC 17025 yaklasimi).

Bilesen standart belirsizlikleri karelerin toplami kokuyle birlestirilir;
genisletilmis belirsizlik U = k * u_c (varsayilan k = 2, ~%95 guven).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence


@dataclass
class UncertaintyComponent:
    """Tek bir belirsizlik bileseni (bagil, % olarak)."""
    name: str
    relative_pct: float
    distribution: str = "normal"   # normal | rectangular | triangular
    note: str = ""

    @property
    def standard_pct(self) -> float:
        """Dagilima gore standart belirsizlige cevrilmis bagil deger."""
        if self.distribution == "rectangular":
            return self.relative_pct / math.sqrt(3.0)
        if self.distribution == "triangular":
            return self.relative_pct / math.sqrt(6.0)
        return self.relative_pct


@dataclass
class UncertaintyBudget:
    analyte: str
    matrix: str
    components: List[UncertaintyComponent] = field(default_factory=list)
    coverage_factor: float = 2.0

    def add(self, name: str, relative_pct: float,
            distribution: str = "normal", note: str = "") -> None:
        self.components.append(UncertaintyComponent(name, relative_pct, distribution, note))

    @property
    def combined_pct(self) -> float:
        return math.sqrt(sum(c.standard_pct ** 2 for c in self.components))

    @property
    def expanded_pct(self) -> float:
        return self.coverage_factor * self.combined_pct

    def interval(self, measured_value: float) -> Dict[str, float]:
        u = self.expanded_pct / 100.0 * measured_value
        return {"value": measured_value, "expanded_abs": u,
                "low": measured_value - u, "high": measured_value + u}

    def decision(self, measured_value: float, cutoff: float) -> Dict[str, object]:
        """Esik degerine gore karar; belirsizlik araligi esigi kesiyorsa bildirir."""
        iv = self.interval(measured_value)
        if iv["low"] > cutoff:
            verdict = "esigin uzerinde (belirsizlik dahil)"
        elif iv["high"] < cutoff:
            verdict = "esigin altinda (belirsizlik dahil)"
        else:
            verdict = ("KARARSIZ -- belirsizlik araligi esigi kesiyor; "
                       "esik asildi/asilmadi biciminde kesin beyan verilemez")
        return {"measured": measured_value, "cutoff": cutoff,
                "expanded_pct": round(self.expanded_pct, 2),
                "low": round(iv["low"], 3), "high": round(iv["high"], 3),
                "verdict": verdict}

    def report_rows(self) -> List[Dict[str, object]]:
        tot = self.combined_pct or 1.0
        rows = [{"component": c.name, "relative_pct": c.relative_pct,
                 "distribution": c.distribution,
                 "standard_pct": round(c.standard_pct, 3),
                 "contribution_pct": round(100.0 * (c.standard_pct ** 2) / (tot ** 2), 1),
                 "note": c.note} for c in self.components]
        rows.sort(key=lambda r: -r["contribution_pct"])
        return rows


def typical_lcmsms_budget(analyte: str, matrix: str = "kan") -> UncertaintyBudget:
    """ISO/IEC 17025 kapsamindaki bir LC-MS/MS yonteminde ELE ALINMASI GEREKEN
    bilesenlerin ISKELETI. Sayisal degerler PLACEHOLDER'dir (0,0) ve
    laboratuvarin kendi dogrulama verisiyle doldurulmalidir.
    """
    b = UncertaintyBudget(analyte=analyte, matrix=matrix)
    for n, note in [
        ("kalibrasyon egrisi", "egri uyumu artik sapmasi"),
        ("tekrarlanabilirlik (gun ici)", "tekrarli olcum"),
        ("tekrar uretilebilirlik (gunler arasi)", "farkli gun/analist"),
        ("geri kazanim / matris etkisi", "matris karsilastirmali"),
        ("referans standart saflik", "sertifikadan"),
        ("hacimsel islemler", "pipet/balon jojesi"),
    ]:
        b.add(n, 0.0, "normal", note + " -- laboratuvar dogrulama verisiyle doldurun")
    return b
