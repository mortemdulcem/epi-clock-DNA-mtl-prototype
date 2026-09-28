# -*- coding: utf-8 -*-
"""
forensic_coverage.fragmentation  (KA-16)
========================================
ADAY urun iyonu listesi ve carpisma enerjisi (CE) onerisi.

KAPSAM BEYANI -- onemli: bu modul spektrum ONGORMEZ. Kuantum kimyasal ya da
ogrenilmis bir fragmentasyon modeli DEGILDIR; formul duzeyinde KURAL TABANLI
bir ADAY urun iyonu kumesi uretir. Cikti, MS/MS taramasinda NEYE BAKILACAGINI
soyler; bir spektrumun nasil gorunecegini soylemez. Gercek urun iyonu
dogrulamasi referans madde veya spektral kutuphane ile yapilir (KA-17).
Bu sinir raporlarda ve istemlerde korunmalidir.

Iki kural kumesi uygulanir:
  1) Sistematik notr kayiplar -- yapidan bagimsiz genel kayiplar
  2) Yapi sinifina ozgu tanisal cekirdek iyonlari -- sentetik kannabinoid alt
     siniflarinda cekirdegin acilyum iyonu ALT SINIFI isaretler; tek basina
     bilesigi tanimlamaz

Cikti siralamasi: tanisal cekirdek iyonlari ONCE gelir (analitik olarak en
degerli olanlar bunlardir), notr kayiplar ardindan azalan m/z sirasinda.

Bagimlilik: yok (yalnizca Python standart kutuphanesi).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from .accurate_mass import (MONO, PROTON, monoisotopic_mass, parse_formula,
                            formula_to_string)

NEUTRAL_LOSSES: Dict[str, str] = {
    "H2O": "H2O", "NH3": "NH3", "CO": "CO", "CO2": "CO2", "HF": "HF",
    "HCl": "HCl", "CH3OH": "CH4O", "CH2O": "CH2O", "C2H4": "C2H4",
    "HCOOH": "CH2O2", "C3H6": "C3H6", "CH3NH2": "CH5N",
}

DIAGNOSTIC_CORES: Dict[str, Dict] = {
    "indazol-3-karboksamid": {
        "core_formula": "C8H5N2O",
        "aciklama": "İndazol-3-karbonil (asilyum) çekirdeği; MDMB-/AB-/ADB-PINACA "
                    "ve FUBINACA ailelerinde tanısaldır.",
        "kaynak": "Yapı sınıfı işaretleyicisi — alt sınıfı gösterir, "
                  "bileşiği tek başına tanımlamaz.",
    },
    "indol-3-karboksamid": {
        "core_formula": "C9H6NO",
        "aciklama": "İndol-3-karbonil (asilyum) çekirdeği; JWH ve ilgili indol "
                    "türevlerinde tanısaldır.",
        "kaynak": "Yapı sınıfı işaretleyicisi — alt sınıfı gösterir, "
                  "bileşiği tek başına tanımlamaz.",
    },
    "naftoil": {
        "core_formula": "C11H7O",
        "aciklama": "Naftoil (asilyum) çekirdeği; JWH-018 ve naftoilindol "
                    "türevlerinde tanısaldır.",
        "kaynak": "Yapı sınıfı işaretleyicisi.",
    },
}


@dataclass
class ProductIon:
    label: str
    mz: float
    kind: str
    basis: str
    formula: Optional[str] = None


def _sub(counts: Dict[str, int], loss: str) -> Optional[Dict[str, int]]:
    out = dict(counts)
    for el, n in parse_formula(loss).items():
        if out.get(el, 0) < n:
            return None
        out[el] -= n
        if out[el] == 0:
            out.pop(el)
    return out or None


def candidate_product_ions(formula: str, precursor_mz: Optional[float] = None,
                           subclass: Optional[str] = None,
                           max_losses: int = 8) -> List[ProductIon]:
    """Aday urun iyonlarini uretir. Cikti bir ARAMA LISTESIDIR, ongoru degildir."""
    counts = parse_formula(formula)
    out: List[ProductIon] = []
    for name, loss in list(NEUTRAL_LOSSES.items())[: max_losses + 4]:
        rem = _sub(counts, loss)
        if rem is None:
            continue
        out.append(ProductIon(
            label=f"[M+H−{name}]+", mz=round(monoisotopic_mass(rem) + PROTON, 4),
            kind="nötr kayıp", formula=formula_to_string(rem),
            basis=f"Sistematik {name} kaybı; yapıdan bağımsız genel kural."))
    for key, spec in DIAGNOSTIC_CORES.items():
        if subclass and key != subclass:
            continue
        cc = parse_formula(spec["core_formula"])
        if all(counts.get(el, 0) >= n for el, n in cc.items()):
            out.append(ProductIon(
                label=f"çekirdek: {key}",
                mz=round(monoisotopic_mass(cc) + PROTON, 4),
                kind="tanısal çekirdek", formula=spec["core_formula"],
                basis=spec["aciklama"] + " " + spec["kaynak"]))
    # Tanisal cekirdek iyonlari ONCE gelir.
    out.sort(key=lambda p: (0 if p.kind == "tanısal çekirdek" else 1, -p.mz))
    return out[:max_losses + len(DIAGNOSTIC_CORES)]


#: CE, oncu iyon m/z'si ile yaklasik dogrusal olceklenir. Katsayilar cihaz ve
#: kaynak gerilimine baglidir; asagidaki degerler BASLANGIC NOKTASIDIR ve
#: referans madde ile optimize edilmelidir.
CE_SLOPE_PER_100MZ = 3.6
CE_INTERCEPT = 8.0


def recommend_ce(precursor_mz: float, charge: int = 1, ramp: bool = True) -> Dict:
    """Baslangic CE onerisi ve ramp araligi. HEURISTIKTIR, optimize edilmelidir."""
    mz_z = precursor_mz / max(1, charge)
    base = CE_INTERCEPT + CE_SLOPE_PER_100MZ * (mz_z / 100.0)
    out = {
        "ce_onerilen_eV": round(base, 1),
        "kural": f"CE = {CE_INTERCEPT} + {CE_SLOPE_PER_100MZ} x (m/z / z / 100)",
        "durum": "HEURİSTİK — referans madde ile optimize edilmelidir",
    }
    if ramp:
        out["ce_ramp_eV"] = [round(base * f, 1) for f in (0.6, 1.0, 1.4)]
        out["ramp_gerekcesi"] = ("Üç basamaklı ramp, hem kırılgan hem dayanıklı "
                                 "bağların aynı koşuda gözlenmesini sağlar.")
    return out
