# -*- coding: utf-8 -*-
"""
forensic_coverage.suspect_screening  (KA-11)
============================================
Hedefsiz yuksek cozunurluklu kutle spektrometrisi (HRMS) is akisi butunlesmesi.
Paketin KAPANIS HALKASI: diger butun modullerin ciktisini tek bir SUPHELI
TARAMA LISTESI hâlinde birlestirir ve laboratuvarin kullanabilecegi CSV'ye yazar.

Mantik: referans standardi bulunmayan bir varyant, hedefli panelde gorunmez;
ancak hedefsiz toplanmis HRMS verisinde dogru kutle + izotop oruntusu + alikonma
penceresi ile ISARETLENEBILIR. Bu modul o isaretleme icin gereken sayisal
hedefleri uretir -- ana bilesik ve ongorulen metabolitleri birlikte.

Cikti yonu: "panele/dahil etme listesine ekle", "dogrulama standardi gerekli",
"alternatif matris ornekle". Bir bilesigin taramadan nasil kacabilecegi
hesaplanmaz.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

from .accurate_mass import make_target, MassTarget, adduct_mz
from .metabolite_rules import priority_metabolites
from .physchem import compute as physchem_compute
from .retention_time import QSRRModel
from .crm_registry import CRMRegistry
from .panel_coverage import PanelCoverage
from .emergence_prior import VariantEvidence, score_variant, EmergenceWeights


@dataclass
class SuspectEntry:
    """Suheli tarama listesinde tek satir."""
    rank: int
    identifier: str
    analyte_role: str          # "ana bilesik" | "metabolit"
    formula: str
    adduct: str
    mz: float
    mz_low: float
    mz_high: float
    isotope_deltas: str
    rt_pred_min: Optional[float]
    rt_low: Optional[float]
    rt_high: Optional[float]
    matrix: str
    crm_status: str
    confirmation_level: str
    panel_coverage: str
    emergence_score: Optional[float]
    action: str
    note: str = ""

    def as_row(self) -> Dict[str, object]:
        d = self.__dict__.copy()
        for k in ("mz", "mz_low", "mz_high"):
            d[k] = round(d[k], 5)
        for k in ("rt_pred_min", "rt_low", "rt_high"):
            if d[k] is not None:
                d[k] = round(d[k], 2)
        if d["emergence_score"] is not None:
            d["emergence_score"] = round(d["emergence_score"], 4)
        return d


@dataclass
class VariantInput:
    """Tarama listesine girecek tek varyant."""
    identifier: str
    formula: str
    smiles: str = ""
    evidence: Optional[VariantEvidence] = None
    include_metabolites: bool = True
    metabolite_top: int = 4


class SuspectScreeningBuilder:
    """Tum modulleri birlestirerek suheli tarama listesi uretir.

    Butun yardimci kayitlar ISTEGE BAGLIDIR. Verilmezse ilgili sutun
    "bilinmiyor" olarak isaretlenir; modul sayi uydurmaz.
    """

    def __init__(self, crm: Optional[CRMRegistry] = None,
                 coverage: Optional[PanelCoverage] = None,
                 qsrr: Optional[QSRRModel] = None,
                 kit_name: str = "",
                 adducts: Sequence[str] = ("[M+H]+",),
                 ppm: float = 5.0,
                 weights: Optional[EmergenceWeights] = None):
        self.crm = crm
        self.coverage = coverage
        self.qsrr = qsrr
        self.kit_name = kit_name
        self.adducts = tuple(adducts)
        self.ppm = ppm
        self.weights = weights

    def _rt(self, formula: str, smiles: str):
        if self.qsrr is None or not self.qsrr.fitted:
            return (None, None, None)
        lp = physchem_compute(formula, smiles or None).logp
        return self.qsrr.predict(lp)

    def _one(self, vi: VariantInput) -> List[SuspectEntry]:
        rows: List[SuspectEntry] = []
        emg = score_variant(vi.evidence, self.weights).score if vi.evidence else None

        crm_rec = self.crm.get(vi.identifier) if self.crm else None
        crm_status = crm_rec.status.value if crm_rec else "bilinmiyor"
        conf = crm_rec.confirmation.value if crm_rec else "yalnizca tarama isareti"
        crm_action = crm_rec.action if crm_rec else "CRM kaydini olustur"

        cov = (self.coverage.assess(vi.identifier, vi.formula, self.kit_name)
               if self.coverage else None)
        cov_txt = cov.coverage.value if cov else "bilinmiyor (kit verisi yok)"
        cov_action = cov.action if cov else "HRMS suheli taramasina ekle"

        pc = physchem_compute(vi.formula, vi.smiles or None)
        rt, rlo, rhi = self._rt(vi.formula, vi.smiles)

        for add in self.adducts:
            t: MassTarget = make_target(vi.identifier, vi.formula, add, self.ppm)
            rows.append(SuspectEntry(
                rank=0, identifier=vi.identifier, analyte_role="ana bilesik",
                formula=t.formula, adduct=add, mz=t.mz, mz_low=t.mz_low,
                mz_high=t.mz_high,
                isotope_deltas=";".join(f"{d:.4f}:{a:.3f}" for d, a in t.isotopes),
                rt_pred_min=rt, rt_low=rlo, rt_high=rhi,
                matrix=pc.preferred_matrix, crm_status=crm_status,
                confirmation_level=conf, panel_coverage=cov_txt,
                emergence_score=emg,
                action=f"{cov_action} | {crm_action}",
                note=pc.note))

        if vi.include_metabolites:
            for m in priority_metabolites(vi.formula, top=vi.metabolite_top):
                mt = make_target(f"{vi.identifier} / {m.label_tr}", m.formula,
                                 "[M+H]+", self.ppm)
                mrt, mlo, mhi = self._rt(m.formula, "")
                rows.append(SuspectEntry(
                    rank=0, identifier=f"{vi.identifier} / {m.route}",
                    analyte_role="metabolit", formula=m.formula, adduct="[M+H]+",
                    mz=mt.mz, mz_low=mt.mz_low, mz_high=mt.mz_high,
                    isotope_deltas=";".join(f"{d:.4f}:{a:.3f}" for d, a in mt.isotopes),
                    rt_pred_min=mrt, rt_low=mlo, rt_high=mhi,
                    matrix=m.matrix_hint, crm_status="bilinmiyor",
                    confirmation_level="yalnizca tarama isareti",
                    panel_coverage="metabolit -- immunoassay kapsami disinda",
                    emergence_score=emg,
                    action="idrar taramasinda hedefle; ana bilesikle birlikte ara",
                    note=f"{m.phase}. faz; {m.label_tr}"))
        return rows

    def build(self, variants: Iterable[VariantInput]) -> List[SuspectEntry]:
        """Tum varyantlar icin tarama listesi; belirme skoruna gore sirali."""
        out: List[SuspectEntry] = []
        for vi in variants:
            out.extend(self._one(vi))
        out.sort(key=lambda e: (-(e.emergence_score if e.emergence_score is not None else -1.0),
                                e.identifier, e.analyte_role != "ana bilesik", e.mz))
        for i, e in enumerate(out, 1):
            e.rank = i
        return out

    def to_csv(self, variants: Iterable[VariantInput], path: str) -> int:
        """Listeyi CSV'ye yazar (Excel uyumlu utf-8-sig). Satir sayisini dondurur."""
        rows = [e.as_row() for e in self.build(variants)]
        if not rows:
            return 0
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        return len(rows)

    def inclusion_list(self, variants: Iterable[VariantInput],
                       max_entries: int = 200) -> List[Dict[str, object]]:
        """Kutle spektrometresi dahil etme listesi (sadece m/z, pencere, RT).

        Cihaz yazilimina aktarilmak uzere sadelestirilmis ciktidir.
        """
        out = []
        for e in self.build(variants)[:max_entries]:
            out.append({"name": e.identifier, "formula": e.formula,
                        "adduct": e.adduct, "mz": round(e.mz, 5),
                        "mz_tolerance_ppm": self.ppm,
                        "rt_min": None if e.rt_pred_min is None else round(e.rt_pred_min, 2),
                        "rt_window_min": None if e.rt_low is None
                                         else round(e.rt_high - e.rt_low, 2),
                        "polarity": "positive" if e.adduct.endswith("+") else "negative"})
        return out
