# -*- coding: utf-8 -*-
"""
forensic_coverage.panel_coverage  (KA-02)
=========================================
Mevcut tarama panelinin KAPSAMINI degerlendirir: bir varyant, kullanmakta
oldugunuz immunoassay kiti tarafindan yakalanabilir mi, yoksa panele ayrica
eklenmesi mi gerekir?

Cikti yonu: "panele ekle" / "dogrulama gerekli" / "kapsanmis". Modul, bir
bilesigin taramadan nasil kacabilecegini hesaplamaz; panelin hangi yapi
siniflarini kapsamadigini ve kapsamin nasil genisletilecegini belirler.

Yontem siniri -- onemli: immunoassay kiti YAPIYI degil antikorun tanidigi
EPITOPU tanir. Capraz reaktivite, yalnizca ureticinin beyan ettigi veriden veya
yayimlanmis capraz reaktivite calismalarindan bilinebilir. Bu modul o veriyi
UYDURMAZ: kit verisi yuklenmediginde durum "bilinmiyor" doner ve eylem
"ureticinin capraz reaktivite beyanini talep et" olur. Yapi benzerligi yalnizca
hangi varyantlarin once arastirilacagini SIRALAMAK icin kullanilir.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List, Optional, Sequence

from .accurate_mass import parse_formula


class Coverage(str, Enum):
    COVERED = "kapsanmis (kit capraz reaksiyon veriyor)"
    NOT_COVERED = "kapsanmamis (kit yakalamaz)"
    PARTIAL = "kismi (esik alti/degisken capraz reaksiyon)"
    UNKNOWN = "bilinmiyor (kit verisi yok)"


@dataclass
class KitDeclaration:
    """Ureticinin beyan ettigi tek bir capraz reaktivite kaydi."""
    kit_name: str
    compound: str
    cross_reactivity_pct: Optional[float]   # None = beyan edilmemis
    cutoff_ng_ml: Optional[float] = None
    source: str = ""

    @property
    def coverage(self) -> Coverage:
        if self.cross_reactivity_pct is None:
            return Coverage.UNKNOWN
        if self.cross_reactivity_pct >= 50.0:
            return Coverage.COVERED
        if self.cross_reactivity_pct >= 10.0:
            return Coverage.PARTIAL
        return Coverage.NOT_COVERED


@dataclass
class CoverageResult:
    compound: str
    kit_name: str
    coverage: Coverage
    cross_reactivity_pct: Optional[float]
    nearest_declared: str
    similarity: float
    action: str
    basis: str
    note: str = ""

    def as_row(self) -> Dict[str, object]:
        d = self.__dict__.copy()
        d["coverage"] = self.coverage.value
        d["similarity"] = round(self.similarity, 3)
        return d


def formula_similarity(f1: str, f2: str) -> float:
    """Formul bilesim benzerligi (0-1). Yapi benzerliginin kaba vekilidir.

    Yalnizca SIRALAMA amaclidir; capraz reaktivite kestirimi DEGILDIR.
    Gercek epitop benzerligi icin RDKit parmak izi ve hapten yapisi gerekir.
    """
    a, b = parse_formula(f1), parse_formula(f2)
    els = set(a) | set(b)
    num = sum(min(a.get(e, 0), b.get(e, 0)) for e in els)
    den = sum(max(a.get(e, 0), b.get(e, 0)) for e in els)
    return num / den if den else 0.0


class PanelCoverage:
    """Kit beyanlarini tutar; varyant basina kapsam durumu ve eylem uretir."""

    def __init__(self, declarations: Optional[Iterable[KitDeclaration]] = None,
                 formulas: Optional[Dict[str, str]] = None):
        self.decls: List[KitDeclaration] = list(declarations or [])
        self.formulas: Dict[str, str] = dict(formulas or {})

    @classmethod
    def from_csv(cls, path: str) -> "PanelCoverage":
        """Sutunlar: kit_name, compound, cross_reactivity_pct, cutoff_ng_ml, source, formula"""
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        decls, forms = [], {}
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                xr = (row.get("cross_reactivity_pct") or "").strip()
                decls.append(KitDeclaration(
                    kit_name=(row.get("kit_name") or "").strip(),
                    compound=(row.get("compound") or "").strip(),
                    cross_reactivity_pct=float(xr) if xr else None,
                    cutoff_ng_ml=float(row["cutoff_ng_ml"]) if (row.get("cutoff_ng_ml") or "").strip() else None,
                    source=(row.get("source") or "").strip()))
                fm = (row.get("formula") or "").strip()
                if fm:
                    forms[(row.get("compound") or "").strip().upper()] = fm
        return cls(decls, forms)

    def assess(self, compound: str, formula: str = "",
               kit_name: str = "") -> CoverageResult:
        """Tek varyant icin kapsam degerlendirmesi."""
        key = compound.strip().upper()
        pool = [d for d in self.decls if not kit_name or d.kit_name == kit_name]

        for d in pool:
            if d.compound.strip().upper() == key:
                cov = d.coverage
                act = {
                    Coverage.COVERED: "eylem gerekmiyor; kit yakalar (pozitifte dogrulama yine gerekir)",
                    Coverage.PARTIAL: "panele ayrica ekle; kit tek basina guvenilmez",
                    Coverage.NOT_COVERED: "PANELE EKLE; kit bu bilesigi yakalamaz",
                    Coverage.UNKNOWN: "ureticinin capraz reaktivite beyanini talep et",
                }[cov]
                return CoverageResult(
                    compound=compound, kit_name=d.kit_name, coverage=cov,
                    cross_reactivity_pct=d.cross_reactivity_pct,
                    nearest_declared=d.compound, similarity=1.0, action=act,
                    basis="ureticinin/yayimin beyan ettigi capraz reaktivite verisi",
                    note=d.source)

        best, bsim = "", 0.0
        if formula:
            for d in pool:
                fm = self.formulas.get(d.compound.strip().upper(), "")
                if not fm:
                    continue
                try:
                    s = formula_similarity(formula, fm)
                except Exception:
                    continue
                if s > bsim:
                    best, bsim = d.compound, s
        return CoverageResult(
            compound=compound, kit_name=kit_name or "(belirtilmedi)",
            coverage=Coverage.UNKNOWN, cross_reactivity_pct=None,
            nearest_declared=best, similarity=bsim,
            action="kit verisi yok -> HRMS suheli taramasina ekle ve "
                   "ureticinin capraz reaktivite beyanini talep et",
            basis="beyan bulunamadi; en yakin beyan edilmis bilesik yalnizca "
                  "arastirma sirasini belirlemek icin verildi",
            note="Yapi benzerligi capraz reaktivite kaniti DEGILDIR.")

    def gap_report(self, variants: Sequence[Dict[str, str]],
                   kit_name: str = "") -> List[Dict[str, object]]:
        """Varyant listesi icin kapsam acigi raporu.

        variants: [{"compound": ..., "formula": ...}, ...]
        Cikti, kapsanmamis ve bilinmeyenler basta olacak sekilde sirali.
        """
        order = {Coverage.NOT_COVERED: 0, Coverage.UNKNOWN: 1,
                 Coverage.PARTIAL: 2, Coverage.COVERED: 3}
        res = [self.assess(v.get("compound", ""), v.get("formula", ""), kit_name)
               for v in variants]
        res.sort(key=lambda r: (order[r.coverage], -r.similarity))
        return [r.as_row() for r in res]
