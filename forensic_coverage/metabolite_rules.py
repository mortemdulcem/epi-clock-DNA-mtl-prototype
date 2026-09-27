# -*- coding: utf-8 -*-
"""
forensic_coverage.metabolite_rules  (KA-03)
===========================================
Faz I / Faz II biyotransformasyon urunlerini FORMUL duzeyinde ongorur.

Neden gerekli: sentetik kannabinoidler yogun metabolize olur; idrar taramasinda
aranan analit ana bilesik degil metabolittir. Metabolit ongorusu olmadan yanlis
analit aranir. Bu modul, ana bilesigin formulunden olasi metabolit formullerini
ve dolayisiyla HRMS suheli taramasinda aranacak dogru kutleleri uretir.

Kapsam siniri: donusumler FORMUL duzeyindedir (hangi atomlarin eklendigi/
cikarildigi). Bolgesel secicilik (hangi karbonun hidroksillendigi) icin RDKit ve
SMARTS tabanli bir motor gerekir; RDKit kuruluysa `enumerate_smarts()` ek yol
olarak kullanilabilir. Formul duzeyi, kutle temelli tarama icin yeterlidir.

Bagimlilik: yok (RDKit istege bagli).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from .accurate_mass import (parse_formula, formula_to_string, monoisotopic_mass,
                            adduct_mz, FormulaError)

try:  # istege bagli
    from rdkit import Chem  # type: ignore
    _RDKIT = True
except Exception:  # pragma: no cover
    _RDKIT = False


@dataclass(frozen=True)
class Transform:
    """Tek bir biyotransformasyon kurali (formul duzeyinde)."""
    key: str
    label_tr: str
    phase: str                 # "I" | "II"
    delta: Dict[str, int]      # atom degisimi, or. {"O": +1}
    requires: Dict[str, int]   # uygulanabilirlik kosulu: en az bu kadar atom
    note: str = ""


# Sentetik kannabinoid ve genel YPM metabolizmasinda baskin yollar.
# Kaynak niteligi: ders kitabi duzeyinde standart Faz I/II donusumleri.
TRANSFORMS: List[Transform] = [
    Transform("hydroxylation", "Hidroksilasyon (mono)", "I", {"O": 1},
              {"C": 1}, "En yaygin Faz I yolu; +15,9949 u"),
    Transform("dihydroxylation", "Dihidroksilasyon", "I", {"O": 2},
              {"C": 2}, "Iki ayri pozisyonda hidroksilasyon"),
    Transform("carboxylation", "Karboksilasyon (terminal)", "I", {"O": 2, "H": -2},
              {"C": 2, "H": 2}, "Alkil zincirinin karboksilik asite yukseltgenmesi"),
    Transform("ketone", "Keton olusumu", "I", {"O": 1, "H": -2},
              {"C": 1, "H": 2}, "Ikincil alkolun ketona yukseltgenmesi"),
    Transform("oxidative_defluorination", "Oksidatif defluorinasyon", "I",
              {"F": -1, "O": 1, "H": 1}, {"F": 1},
              "5F-ikameli SK'larda baskin yol; F yerine OH"),
    Transform("defluorination_to_acid", "Defluorinasyon + karboksilasyon", "I",
              {"F": -1, "O": 2, "H": -1}, {"F": 1, "H": 1},
              "5F-SK'larin idrardaki ana metaboliti"),
    Transform("n_dealkylation_pentyl", "N-dealkilasyon (pentil)", "I",
              {"C": -5, "H": -10}, {"C": 5, "H": 10}, "Pentil zincirinin kopmasi"),
    Transform("amide_hydrolysis", "Amid hidrolizi", "I", {"H": 2, "O": 1},
              {"N": 1, "O": 1}, "Karboksamid bagin hidrolizi"),
    Transform("ester_hydrolysis", "Ester hidrolizi", "I", {"H": 2, "O": 1},
              {"O": 2}, "Metil ester tasiyan SK'larda (or. MDMB-) baskin"),
    Transform("reduction", "Indirgenme", "I", {"H": 2},
              {"O": 1}, "Karbonilin alkole indirgenmesi"),
    Transform("glucuronidation", "Glukuronidasyon", "II", {"C": 6, "H": 8, "O": 6},
              {"O": 1}, "Faz II konjugasyonu; idrarda baskin form"),
    Transform("sulfation", "Sulfatasyon", "II", {"S": 1, "O": 3},
              {"O": 1}, "Faz II konjugasyonu"),
]

TRANSFORMS_BY_KEY = {t.key: t for t in TRANSFORMS}


@dataclass
class Metabolite:
    """Ongorulen tek bir metabolit."""
    parent_formula: str
    formula: str
    route: str                 # uygulanan donusum zinciri, or. "hydroxylation>glucuronidation"
    label_tr: str
    phase: str
    generation: int            # kac ardisik donusum uygulandi
    mono_mass: float
    mz_mplus_h: float
    matrix_hint: str = ""

    def as_row(self) -> Dict[str, object]:
        return {
            "parent_formula": self.parent_formula, "formula": self.formula,
            "route": self.route, "label_tr": self.label_tr, "phase": self.phase,
            "generation": self.generation,
            "mono_mass": round(self.mono_mass, 5),
            "mz_[M+H]+": round(self.mz_mplus_h, 5),
            "matrix_hint": self.matrix_hint,
        }


def _apply(counts: Dict[str, int], t: Transform) -> Optional[Dict[str, int]]:
    """Donusumu uygular; kosul saglanmazsa None."""
    for el, need in t.requires.items():
        if counts.get(el, 0) < need:
            return None
    out = dict(counts)
    for el, d in t.delta.items():
        out[el] = out.get(el, 0) + d
        if out[el] < 0:
            return None
        if out[el] == 0:
            del out[el]
    if out.get("C", 0) < 1:
        return None
    return out


_MATRIX_HINT = {
    "I": "kan ve idrar (ana + Faz I)",
    "II": "oncelikle idrar (konjuge form)",
}


def predict_metabolites(formula: str, generations: int = 2,
                        include_phase2: bool = True,
                        max_results: int = 60) -> List[Metabolite]:
    """Ana bilesik formulunden ongorulen metabolit listesi uretir.

    generations=2 ile Faz I sonrasi Faz II konjugasyonu da kapsanir
    (or. hidroksilasyon -> glukuronidasyon), ki idrar taramasinda aranan
    baskin form genellikle budur.
    """
    root = parse_formula(formula)
    root_str = formula_to_string(root)
    seen = {root_str}
    out: List[Metabolite] = []
    frontier = [(root, "", 0)]

    for gen in range(1, max(1, generations) + 1):
        nxt = []
        for counts, route, _ in frontier:
            for t in TRANSFORMS:
                if t.phase == "II" and not include_phase2:
                    continue
                # Faz II yalnizca bir Faz I adimindan sonra veya dogrudan
                if t.phase == "II" and gen == 1 and "O" not in counts:
                    continue
                new = _apply(counts, t)
                if new is None:
                    continue
                fs = formula_to_string(new)
                nroute = f"{route}>{t.key}" if route else t.key
                if fs in seen:
                    continue
                seen.add(fs)
                mm = monoisotopic_mass(new)
                out.append(Metabolite(
                    parent_formula=root_str, formula=fs, route=nroute,
                    label_tr=t.label_tr, phase=t.phase, generation=gen,
                    mono_mass=mm, mz_mplus_h=adduct_mz(new, "[M+H]+"),
                    matrix_hint=_MATRIX_HINT.get(t.phase, "")))
                nxt.append((new, nroute, gen))
                if len(out) >= max_results:
                    return out
        frontier = nxt
        if not frontier:
            break
    return out


def priority_metabolites(formula: str, top: int = 6) -> List[Metabolite]:
    """Idrar taramasi icin oncelikli analit onerisi.

    Siralama olcutu: 5F-ikameli bilesiklerde defluorinasyon urunleri ve ester
    hidrolizi urunleri, yayimlanmis idrar bulgularinda en sik bildirilen
    formlardir; bunlar one alinir, ardindan mono-hidroksil ve glukuronid gelir.
    """
    rank = {"defluorination_to_acid": 0, "oxidative_defluorination": 1,
            "ester_hydrolysis": 2, "hydroxylation": 3,
            "hydroxylation>glucuronidation": 4, "carboxylation": 5}
    mets = predict_metabolites(formula, generations=2)
    mets.sort(key=lambda m: (rank.get(m.route, 90), m.generation, m.formula))
    return mets[:top]


def enumerate_smarts(smiles: str) -> List[str]:  # pragma: no cover
    """RDKit kuruluysa yapi duzeyinde bolgesel secicilik icin giris noktasi.

    Su an yalnizca kanonik SMILES dogrulamasi yapar; SMARTS tabanli bolgesel
    hidroksilasyon motoru KA-03'un ikinci asamasi olarak planlanmistir.
    """
    if not _RDKIT:
        raise RuntimeError("RDKit kurulu degil; formul duzeyi yollari kullanin.")
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        raise FormulaError(f"cozumlenemeyen SMILES: {smiles}")
    return [Chem.MolToSmiles(m)]
