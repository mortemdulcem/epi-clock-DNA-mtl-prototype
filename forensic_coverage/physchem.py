# -*- coding: utf-8 -*-
"""
forensic_coverage.physchem  (KA-06)
===================================
Fizikokimyasal ve ADME betimleyicileri. Bilesigin ORNEKLENEN MATRISTE bulunup
bulunmayacagini belirler: kanda olculemeyen bir bilesik icin kan paneli
tasarlamak anlamsizdir.

RDKit kuruluysa Crippen logP, TPSA, HBD/HBA ve donebilir bag sayisi gercek
degerlerle hesaplanir. RDKit yoksa formul temelli KABA bir kestirim yapilir ve
`method` alani bunu acikca bildirir ("formula_estimate"). Kaba kestirim
siralama/on eleme icindir; rapor edilecek kesin deger olarak kullanilmamalidir.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

from .accurate_mass import parse_formula, monoisotopic_mass, rdbe

try:
    from rdkit import Chem                                    # type: ignore
    from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors  # type: ignore
    _RDKIT = True
except Exception:
    _RDKIT = False

# Formul temelli kaba logP katsayilari (atom katkisi yaklasimi).
_LOGP_ATOM = {"C": 0.20, "H": 0.06, "N": -0.70, "O": -0.55,
              "F": 0.17, "Cl": 0.60, "Br": 0.80, "I": 1.00, "S": 0.25}


@dataclass
class PhysChem:
    formula: str
    mono_mass: float
    rdbe: float
    logp: float
    tpsa: Optional[float]
    hbd: Optional[int]
    hba: Optional[int]
    rotatable_bonds: Optional[int]
    halogen_count: int
    method: str
    bbb_likely: bool
    preferred_matrix: str
    note: str = ""

    def as_row(self) -> Dict[str, object]:
        d = self.__dict__.copy()
        d["mono_mass"] = round(self.mono_mass, 5)
        d["logp"] = round(self.logp, 2)
        return d


def _matrix_advice(logp: float, mass: float) -> str:
    """Hangi matriste aranmasi gerektigine iliskin yonlendirme."""
    if logp >= 5.0:
        return "kan/serum + karaciger (yuksek lipofilite, dokuda birikim beklenir)"
    if logp >= 3.0:
        return "kan/serum ve idrar (metabolit olarak)"
    if logp >= 1.0:
        return "idrar (metabolit) + kan"
    return "idrar (polar; kanda kisa pencere)"


def compute(formula: str, smiles: Optional[str] = None) -> PhysChem:
    """Betimleyicileri hesaplar. SMILES verildiyse ve RDKit varsa gercek degerler."""
    counts = parse_formula(formula)
    mass = monoisotopic_mass(counts)
    hal = sum(counts.get(x, 0) for x in ("F", "Cl", "Br", "I"))

    if _RDKIT and smiles:
        m = Chem.MolFromSmiles(smiles)
        if m is not None:
            lp = float(Crippen.MolLogP(m))
            return PhysChem(
                formula=formula, mono_mass=mass, rdbe=rdbe(counts), logp=lp,
                tpsa=float(rdMolDescriptors.CalcTPSA(m)),
                hbd=int(rdMolDescriptors.CalcNumHBD(m)),
                hba=int(rdMolDescriptors.CalcNumHBA(m)),
                rotatable_bonds=int(Descriptors.NumRotatableBonds(m)),
                halogen_count=hal, method="rdkit_crippen",
                bbb_likely=(1.5 <= lp <= 6.0 and mass <= 450.0),
                preferred_matrix=_matrix_advice(lp, mass))
    lp = sum(_LOGP_ATOM.get(el, 0.0) * n for el, n in counts.items())
    return PhysChem(
        formula=formula, mono_mass=mass, rdbe=rdbe(counts), logp=lp,
        tpsa=None, hbd=None, hba=None, rotatable_bonds=None,
        halogen_count=hal, method="formula_estimate",
        bbb_likely=(1.5 <= lp <= 6.0 and mass <= 450.0),
        preferred_matrix=_matrix_advice(lp, mass),
        note="RDKit yok veya SMILES verilmedi; logP kaba kestirimdir, "
             "yalnizca on eleme/siralama icin kullanilmalidir.")
