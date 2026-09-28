# -*- coding: utf-8 -*-
"""
forensic_coverage.spectral_match  (KA-17)
=========================================
MS/MS spektrumunun kutuphane ile eslestirilmesi.

KAPSAM BEYANI -- onemli: bu modul SPEKTRAL KUTUPHANE ICERMEZ. Kutuphane
kullanici tarafindan saglanir (laboratuvarin kendi olcumleri, MassBank,
mzCloud, HighResNPS vb. disa aktarimlari). Modul PUANLAMA ALGORITMASINI
uygular; eslesmenin hukuki agirligi kutuphanenin kaynagina ve ayni sistemde
olculup olculmedigine baglidir (bkz. peak_matching guven duzeyi kurallari).

Iki puanlama saglanir:
  1) Agirlikli kosinus     -- klasik kutuphane eslesmesi (ayni bilesik)
  2) Degistirilmis kosinus -- oncu kutle FARKI kadar kaymis urun iyonlarini da
                              eslestirir; boylece kutuphanede bulunmayan bir
                              TUREV, bilinen analogu uzerinden isaretlenebilir.
                              Yeni psikoaktif maddelerde belirleyici olan
                              yetenek budur: kutuphanede tam kayit yoktur ama
                              analogu vardir.

Siddet agirliklandirmasi, spektral kutuphane arama uygulamalarinda yerlesik
olan `I^0,5` (karekok) ve `m/z^0` bicimindedir; parametrelerle degistirilebilir
ve kullanilan degerler her sonuçta dondurulur.

Bagimlilik: yok (yalnizca Python standart kutuphanesi).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

DEFAULT_INT_POWER = 0.5
DEFAULT_MZ_POWER = 0.0
DEFAULT_TOL_DA = 0.02


@dataclass
class Spectrum:
    identifier: str
    precursor_mz: Optional[float]
    peaks: Sequence[Tuple[float, float]]
    source: str = "kullanıcı tarafından sağlandı"
    measured_same_system: bool = False

    def normalized(self) -> List[Tuple[float, float]]:
        if not self.peaks:
            return []
        top = max(i for _, i in self.peaks) or 1.0
        return [(mz, i / top) for mz, i in self.peaks if i > 0]


def _weight(mz: float, inten: float, mz_power: float, int_power: float) -> float:
    return (inten ** int_power) * ((mz ** mz_power) if mz_power else 1.0)


def _greedy_pairs(qa: Sequence[Tuple[float, float]], lb: Sequence[Tuple[float, float]],
                  tol_da: float, shift: float, mz_power: float,
                  int_power: float) -> List[Tuple[int, int, float]]:
    """Her tepeyi en fazla bir kez kullanan acgozlu eslestirme."""
    cands: List[Tuple[float, int, int]] = []
    for i, (mzq, iq) in enumerate(qa):
        wq = _weight(mzq, iq, mz_power, int_power)
        for j, (mzl, il) in enumerate(lb):
            if abs(mzq - (mzl + shift)) <= tol_da:
                cands.append((wq * _weight(mzl, il, mz_power, int_power), i, j))
    cands.sort(key=lambda t: -t[0])
    uq, ul, out = set(), set(), []
    for w, i, j in cands:
        if i in uq or j in ul:
            continue
        uq.add(i); ul.add(j); out.append((i, j, w))
    return out


def cosine_score(query: Spectrum, lib: Spectrum, tol_da: float = DEFAULT_TOL_DA,
                 mz_power: float = DEFAULT_MZ_POWER,
                 int_power: float = DEFAULT_INT_POWER,
                 allow_precursor_shift: bool = False) -> Dict:
    """Agirlikli kosinus; `allow_precursor_shift=True` ise degistirilmis kosinus."""
    qa, lb = query.normalized(), lib.normalized()
    if not qa or not lb:
        return {"skor": 0.0, "eslesen_tepe": 0, "kullanilan_kayma_Da": 0.0,
                "yontem": "veri yok", "parametreler": {}}
    shifts = [0.0]
    if allow_precursor_shift and query.precursor_mz and lib.precursor_mz:
        d = query.precursor_mz - lib.precursor_mz
        if abs(d) > tol_da:
            shifts.append(d)
    best = {"skor": 0.0, "eslesen_tepe": 0, "kullanilan_kayma_Da": 0.0}
    for sh in shifts:
        pairs = _greedy_pairs(qa, lb, tol_da, sh, mz_power, int_power)
        num = sum(w for _, _, w in pairs)
        dq = math.sqrt(sum(_weight(mz, i, mz_power, int_power) ** 2 for mz, i in qa))
        dl = math.sqrt(sum(_weight(mz, i, mz_power, int_power) ** 2 for mz, i in lb))
        sc = 0.0 if dq == 0 or dl == 0 else num / (dq * dl)
        if sc > best["skor"]:
            best = {"skor": round(sc, 4), "eslesen_tepe": len(pairs),
                    "kullanilan_kayma_Da": round(sh, 4)}
    best["yontem"] = ("değiştirilmiş kosinüs" if best["kullanilan_kayma_Da"]
                      else "ağırlıklı kosinüs")
    best["parametreler"] = {"tol_Da": tol_da, "mz_power": mz_power,
                            "int_power": int_power}
    best["kutuphane_kaynagi"] = lib.source
    best["ayni_sistemde_olculdu"] = lib.measured_same_system
    return best


def search_library(query: Spectrum, library: Sequence[Spectrum],
                   tol_da: float = DEFAULT_TOL_DA, min_score: float = 0.60,
                   allow_precursor_shift: bool = True, top: int = 5) -> Dict:
    """Sorgu spektrumunu kutuphaneye karsi arar ve siralanmis eslesmeleri verir."""
    hits: List[Dict] = []
    for lib in library:
        r = cosine_score(query, lib, tol_da=tol_da,
                         allow_precursor_shift=allow_precursor_shift)
        if r["skor"] >= min_score:
            hits.append({"kutuphane_kaydi": lib.identifier, **r})
    hits.sort(key=lambda h: -h["skor"])
    exact = [h for h in hits if h["kullanilan_kayma_Da"] == 0.0]
    analog = [h for h in hits if h["kullanilan_kayma_Da"] != 0.0]
    return {
        "sorgu": query.identifier,
        "eslesmeler": hits[:top],
        "tam_eslesme_sayisi": len(exact),
        "analog_eslesme_sayisi": len(analog),
        "yorum": (
            "Tam eşleşme mevcut — kütüphane kaydıyla aynı bileşik olabilir."
            if exact else
            "Yalnızca öncü kütle kayması ile eşleşme var: kütüphanede tam kayıt "
            "yok, ancak bilinen bir analogun türevi olabilir. Bu, yeni türev "
            "işaretlemesi için kullanılır; kesin tanımlama değildir."
            if analog else
            "Eşik üstünde eşleşme yok."),
        "kapsam_beyani": ("Kütüphane kullanıcı tarafından sağlanır; bu modül "
                          "yalnızca puanlama algoritmasını uygular."),
    }
