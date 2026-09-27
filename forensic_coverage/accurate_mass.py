# -*- coding: utf-8 -*-
"""
forensic_coverage.accurate_mass  (KA-04)
========================================
Molekul formulunden dogru kutle, adduct m/z ve izotop zarfi hesaplar.

Amac: referans standardi bulunmayan bir varyantin yuksek cozunurluklu kutle
spektrometrisi (HRMS) ile SUPHELI TARAMASINDA aranabilmesi icin gereken
sayisal hedefleri uretmek. Cikti, tarama panelinin kapsamini genisletmeye
yonelik bir dahil etme listesidir.

Bagimlilik: yok (yalnizca Python standart kutuphanesi).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

# Monoizotopik kutleler (CODATA/AME uyumlu, birim: u)
MONO: Dict[str, float] = {
    "H": 1.00782503207, "D": 2.01410177785,
    "C": 12.0,          "N": 14.0030740048, "O": 15.9949146196,
    "F": 18.99840322,   "Na": 22.9897692809, "P": 30.97376163,
    "S": 31.97207100,   "Cl": 34.96885268,  "K": 38.96370668,
    "Br": 78.9183371,   "I": 126.904473,    "Si": 27.9769265325,
    "B": 11.0093054,    "Se": 79.9165213,
}

# Kararli izotoplar: (delta_kutle, bagil_bolluk) -- izotop zarfi icin
ISOTOPES: Dict[str, List[Tuple[float, float]]] = {
    "C":  [(0.0, 0.9893), (1.00335483780, 0.0107)],
    "H":  [(0.0, 0.999885), (1.00627674589, 0.000115)],
    "N":  [(0.0, 0.99632), (0.99703489000, 0.00368)],
    "O":  [(0.0, 0.99757), (1.00421707000, 0.00038), (2.00424603000, 0.00205)],
    "S":  [(0.0, 0.9493), (0.99938777000, 0.0076), (1.99579613000, 0.0429)],
    "Cl": [(0.0, 0.7578), (1.99704991000, 0.2422)],
    "Br": [(0.0, 0.5069), (1.99795996000, 0.4931)],
}

PROTON = 1.007276466879
ELECTRON = 0.00054857990907

# Yaygin adductlar: ad -> (kutle_kaymasi, yuk)
ADDUCTS: Dict[str, Tuple[float, int]] = {
    "[M+H]+":   (PROTON, 1),
    "[M+Na]+":  (MONO["Na"] - ELECTRON, 1),
    "[M+K]+":   (MONO["K"] - ELECTRON, 1),
    "[M+NH4]+": (MONO["N"] + 4 * MONO["H"] + PROTON, 1),
    "[M-H]-":   (-PROTON, -1),
    "[M+HCOO]-": (MONO["H"] + MONO["C"] + 2 * MONO["O"] - PROTON, -1),
    "[M+2H]2+": (2 * PROTON, 2),
}

_TOKEN = re.compile(r"([A-Z][a-z]?)(\d*)")


class FormulaError(ValueError):
    """Gecersiz molekul formulu."""


def parse_formula(formula: str) -> Dict[str, int]:
    """'C24H22FN3O' -> {'C':24,'H':22,'F':1,'N':3,'O':1}

    Parantez desteklenmez; duz formul beklenir. Bilinmeyen element hata verir.
    """
    s = formula.replace(" ", "")
    if not s:
        raise FormulaError("bos formul")
    counts: Dict[str, int] = {}
    pos = 0
    for m in _TOKEN.finditer(s):
        if m.start() != pos:
            raise FormulaError(f"cozumlenemeyen bolum: {s[pos:m.start()]!r}")
        el, num = m.group(1), m.group(2)
        if el not in MONO:
            raise FormulaError(f"bilinmeyen element: {el}")
        counts[el] = counts.get(el, 0) + (int(num) if num else 1)
        pos = m.end()
    if pos != len(s):
        raise FormulaError(f"cozumlenemeyen bolum: {s[pos:]!r}")
    return counts


def formula_to_string(counts: Dict[str, int]) -> str:
    """Hill duzeninde formul dizgisi (C, H, sonra alfabetik)."""
    out = ""
    for el in ("C", "H"):
        n = counts.get(el, 0)
        if n == 1:
            out += el
        elif n > 1:
            out += f"{el}{n}"
    for el in sorted(k for k in counts if k not in ("C", "H")):
        n = counts[el]
        if n == 1:
            out += el
        elif n > 1:
            out += f"{el}{n}"
    return out


def monoisotopic_mass(formula: str | Dict[str, int]) -> float:
    """Notr molekulun monoizotopik kutlesi (u)."""
    counts = parse_formula(formula) if isinstance(formula, str) else formula
    return sum(MONO[el] * n for el, n in counts.items())


def adduct_mz(formula: str | Dict[str, int], adduct: str = "[M+H]+") -> float:
    """Verilen adduct icin m/z."""
    if adduct not in ADDUCTS:
        raise FormulaError(f"taninmayan adduct: {adduct}")
    shift, charge = ADDUCTS[adduct]
    return (monoisotopic_mass(formula) + shift) / abs(charge)


def ppm_window(mz: float, ppm: float = 5.0) -> Tuple[float, float]:
    """Kutle dogrulugu penceresi (alt, ust)."""
    d = mz * ppm * 1e-6
    return (mz - d, mz + d)


def rdbe(formula: str | Dict[str, int]) -> float:
    """Halka + cift bag esdegeri. Negatif deger formulun gecersizligine isaret eder."""
    c = parse_formula(formula) if isinstance(formula, str) else formula
    tetra = c.get("C", 0) + c.get("Si", 0)
    tri = c.get("N", 0) + c.get("P", 0)
    mono = c.get("H", 0) + c.get("D", 0) + c.get("F", 0) + c.get("Cl", 0) \
        + c.get("Br", 0) + c.get("I", 0) + c.get("Na", 0) + c.get("K", 0)
    return tetra - mono / 2.0 + tri / 2.0 + 1.0


def isotope_pattern(formula: str | Dict[str, int], max_peaks: int = 4,
                    min_abundance: float = 1e-4) -> List[Tuple[float, float]]:
    """Izotop zarfi: [(delta_kutle, bagil_bolluk), ...] monoizotopiga gore.

    C, H, N, O, S, Cl ve Br icin coklu-binom katlama uygular; bollukar en
    yuksek tepe 1,0 olacak sekilde olceklenir. Halojen tasiyan sentetik
    kannabinoidlerde Cl/Br zarfi tanimlayicidir.
    """
    counts = parse_formula(formula) if isinstance(formula, str) else formula
    dist: List[Tuple[float, float]] = [(0.0, 1.0)]
    for el, n in counts.items():
        iso = ISOTOPES.get(el)
        if not iso or n <= 0:
            continue
        for _ in range(n):
            acc: Dict[int, Tuple[float, float]] = {}
            for dm, ab in dist:
                for idm, iab in iso:
                    ndm, nab = dm + idm, ab * iab
                    if nab < min_abundance:
                        continue
                    key = int(round(ndm))
                    if key in acc:
                        w0, a0 = acc[key]
                        tot = a0 + nab
                        acc[key] = ((w0 * a0 + ndm * nab) / tot, tot)
                    else:
                        acc[key] = (ndm, nab)
            dist = sorted(acc.values(), key=lambda t: t[0])
            if len(dist) > max_peaks + 4:
                dist = sorted(dist, key=lambda t: -t[1])[: max_peaks + 4]
                dist = sorted(dist, key=lambda t: t[0])
    top = max(a for _, a in dist) or 1.0
    out = [(round(dm, 6), round(ab / top, 6)) for dm, ab in dist if ab / top >= min_abundance]
    return sorted(out, key=lambda t: t[0])[:max_peaks]


@dataclass
class MassTarget:
    """HRMS suheli taramasi icin tek bir arama hedefi."""
    label: str
    formula: str
    adduct: str
    mz: float
    ppm: float
    mz_low: float
    mz_high: float
    rdbe: float
    isotopes: List[Tuple[float, float]] = field(default_factory=list)
    note: str = ""

    def as_row(self) -> Dict[str, object]:
        return {
            "label": self.label, "formula": self.formula, "adduct": self.adduct,
            "mz": round(self.mz, 5), "ppm": self.ppm,
            "mz_low": round(self.mz_low, 5), "mz_high": round(self.mz_high, 5),
            "rdbe": round(self.rdbe, 1),
            "isotope_deltas": ";".join(f"{d:.4f}:{a:.3f}" for d, a in self.isotopes),
            "note": self.note,
        }


def make_target(label: str, formula: str, adduct: str = "[M+H]+",
                ppm: float = 5.0, note: str = "") -> MassTarget:
    """Bir formul icin tam arama hedefi uretir."""
    mz = adduct_mz(formula, adduct)
    lo, hi = ppm_window(mz, ppm)
    counts = parse_formula(formula)
    return MassTarget(label=label, formula=formula_to_string(counts), adduct=adduct,
                      mz=mz, ppm=ppm, mz_low=lo, mz_high=hi,
                      rdbe=rdbe(counts), isotopes=isotope_pattern(counts), note=note)
