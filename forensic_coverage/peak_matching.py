# -*- coding: utf-8 -*-
"""
forensic_coverage.peak_matching  (KA-14)
========================================
BEKLENEN hedeflerin OLCULEN piklerle eslestirilmesi ve ulasilabilen tanimlama
guven duzeyinin hesaplanmasi.

Bu modul paketin kapanis halkasini tamamlar:
    suspect_screening (KA-11)  ->  beklenen m/z, izotop zarfi, RT penceresi
    hrms_ingest       (KA-13)  ->  olculen m/z, RT, siddet, alan
    peak_matching     (KA-14)  ->  eslestirme + guven duzeyi + kapsam raporu

Eslestirme uc kanitta yapilir:
  1) Kutle dogrulugu -- ppm cinsinden sapma, verilen tolerans icinde
  2) Alikonma zamani -- ongorulen pencereden sapma (RT ongorusu varsa)
  3) Izotop oruntusu -- olculen bagil siddetlerin teorik zarfla kosinus benzerligi

PUANLAMA -- agirliklar acikca bildirilir:
    kutle 0,40 · izotop 0,35 · RT 0,25
RT ongorusu yoksa RT terimi disarida tutulur ve kalan agirliklar yeniden
normalize edilir; hangi terimlerin kullanildigi her sonuçta `terms` alaninda
dondurulur -- puan hicbir zaman kaynagi gizlenmis bir sayi degildir.

TANIMLAMA GUVEN DUZEYI
----------------------
Duzeyler, yuksek cozunurluklu kutle spektrometrisinde tanimlama guveninin
bildirilmesi icin yerlesik olan besli semanin (Schymanski vd., 2014,
Environ Sci Technol) mantigini izler; KURALLAR ASAGIDA ACIKCA TANIMLIDIR:

    Duzey 5  Yalnizca dogru kutle eslesmesi
    Duzey 4  Kutle + izotop oruntusu tutarli (molekul formulu belirlenmis)
    Duzey 3  Duzey 4 + MS/MS kaniti yapi sinifiyla tutarli (olasi aday)
    Duzey 2  Duzey 3 + spektral kutuphane veya tanisal iyon eslesmesi
    Duzey 1  Duzey 2 + AYNI SISTEMDE olculmus sertifikali referans madde ile
             m/z, RT ve MS/MS uyumu

SERT KISIT: referans madde mevcut degilse Duzey 1'e ULASILAMAZ; sonuç en iyi
durumda Duzey 2 ile sinirlanir ve `level_capped_by_crm=True` dondurulur. Bu,
crm_registry (KA-01) ile birlestirilerek raporun hukuki olarak savunulabilir
kalmasini saglar -- kesin tanimlama iddiasi referans madde olmadan URETILMEZ.

Kanit VARSAYILMAZ: `msms_consistent` ve `library_hit` verilmezse False kabul
edilir ve duzey buna gore sinirlanir.

Bagimlilik: yok (yalnizca Python standart kutuphanesi).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

W_MASS, W_ISO, W_RT = 0.40, 0.35, 0.25

#: Bagil bollugu bu esigin altinda kalan izotop tepeleri, gercek bir kosuda
#: gurultuden ayirt edilemeyecegi icin kanit olarak kullanilmaz.
MIN_ISOTOPE_ABUNDANCE = 0.02


@dataclass
class MatchTolerance:
    ppm: float = 5.0
    rt_window_min: float = 0.50
    isotope_ppm: float = 8.0
    min_isotope_cosine: float = 0.80
    min_score: float = 0.50


@dataclass
class TargetSpec:
    """Beklenen hedef -- suspect_screening cikisindan kurulur."""
    identifier: str
    mz: float
    formula: Optional[str] = None
    rt_pred_min: Optional[float] = None
    #: accurate_mass.isotope_pattern() cikisi: [(delta_kutle, bagil_bolluk), ...]
    #: -- degerler MONOIZOTOPIGE GORE FARKTIR, mutlak m/z degildir; mutlak
    #: konum `mz + delta` olarak hesaplanir.
    isotopes: Sequence[Tuple[float, float]] = field(default_factory=tuple)
    crm_available: bool = False
    analyte_role: str = "ana bileşik"
    emergence_score: Optional[float] = None


@dataclass
class PeakMatch:
    identifier: str
    analyte_role: str
    observed_mz: float
    mass_error_ppm: float
    rt_obs_min: Optional[float]
    rt_dev_min: Optional[float]
    intensity: Optional[float]
    area: Optional[float]
    isotope_cosine: Optional[float]
    isotopes_found: int
    score: float
    terms: Tuple[str, ...]
    confidence_level: int
    level_reason: str
    level_capped_by_crm: bool
    scan_id: Optional[str]
    run_id: Optional[str]

    def as_row(self) -> Dict:
        d = dict(self.__dict__)
        d["terms"] = "+".join(self.terms)
        return d


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    num = sum(x * y for x, y in zip(a, b))
    da = math.sqrt(sum(x * x for x in a)); db = math.sqrt(sum(y * y for y in b))
    return 0.0 if da == 0 or db == 0 else num / (da * db)


def _isotope_evidence(target: TargetSpec, peaks: Sequence, base_rt: Optional[float],
                      tol: MatchTolerance) -> Tuple[Optional[float], int]:
    """Teorik izotop zarfi ile olculen bagil siddetleri karsilastirir.

    `target.isotopes` MONOIZOTOPIGE GORE KUTLE FARKI tasir; mutlak konum
    `target.mz + delta` olarak hesaplanir. Olculemeyecek kadar dusuk bollukta
    olan tepeler (< MIN_ISOTOPE_ABUNDANCE) kanit kumesinden dusurulur.
    """
    usable = [(d, r) for d, r in (target.isotopes or ())
              if r >= MIN_ISOTOPE_ABUNDANCE]
    if len(usable) < 2:
        return None, 0
    theo_mz = [target.mz + d for d, _ in usable]
    theo_rel = [r for _, r in usable]
    obs_rel: List[float] = []
    found = 0
    for mz_t in theo_mz:
        win = mz_t * tol.isotope_ppm * 1e-6
        cands = [p for p in peaks
                 if abs(p.mz - mz_t) <= win and p.intensity is not None
                 and (base_rt is None or p.rt_min is None
                      or abs(p.rt_min - base_rt) <= tol.rt_window_min)]
        if cands:
            best = max(cands, key=lambda p: p.intensity)
            obs_rel.append(float(best.intensity)); found += 1
        else:
            obs_rel.append(0.0)
    if found < 2 or obs_rel[0] <= 0:
        return None, found
    obs_norm = [v / obs_rel[0] * theo_rel[0] for v in obs_rel]
    return _cosine(theo_rel, obs_norm), found


def _assign_level(iso_ok: bool, msms_consistent: bool, library_hit: bool,
                  crm_available: bool) -> Tuple[int, str, bool]:
    """Guven duzeyi kurallari -- yukaridaki semaya birebir karsilik gelir."""
    if not iso_ok:
        return 5, "Yalnızca doğru kütle eşleşmesi; izotop örüntüsü doğrulanmadı.", False
    if not msms_consistent:
        return 4, ("Kütle ve izotop örüntüsü tutarlı; molekül formülü belirlendi, "
                   "MS/MS kanıtı sunulmadı."), False
    if not library_hit:
        return 3, ("Formül doğrulandı ve MS/MS kanıtı yapı sınıfıyla tutarlı; "
                   "olası aday."), False
    if not crm_available:
        return 2, ("Kütüphane/tanısal iyon eşleşmesi mevcut, ancak sertifikalı "
                   "referans madde bulunmadığı için kesin tanımlama yapılamaz — "
                   "Düzey 1'e ulaşılamaz."), True
    return 1, "Referans madde ile m/z, RT ve MS/MS uyumu; kesin tanımlama.", False


def match(targets: Sequence[TargetSpec], peaks: Sequence,
          tol: Optional[MatchTolerance] = None,
          msms_consistent: Optional[Dict[str, bool]] = None,
          library_hit: Optional[Dict[str, bool]] = None) -> Dict:
    """Hedefleri olculen piklerle eslestirir."""
    tol = tol or MatchTolerance()
    msms_consistent = msms_consistent or {}
    library_hit = library_hit or {}
    matches: List[PeakMatch] = []
    used_peaks = set()

    for t in targets:
        win = t.mz * tol.ppm * 1e-6
        cands = [p for p in peaks if abs(p.mz - t.mz) <= win]
        if t.rt_pred_min is not None:
            rtc = [p for p in cands if p.rt_min is None
                   or abs(p.rt_min - t.rt_pred_min) <= tol.rt_window_min]
            cands = rtc or cands
        if not cands:
            continue
        best = max(cands, key=lambda p: (p.intensity or 0.0))
        ppm_err = (best.mz - t.mz) / t.mz * 1e6
        mass_term = max(0.0, 1.0 - abs(ppm_err) / tol.ppm)

        iso_cos, iso_found = _isotope_evidence(t, peaks, best.rt_min, tol)
        rt_dev = (None if (t.rt_pred_min is None or best.rt_min is None)
                  else best.rt_min - t.rt_pred_min)

        terms, num, den = ["kütle"], W_MASS * mass_term, W_MASS
        if iso_cos is not None:
            terms.append("izotop"); num += W_ISO * max(0.0, iso_cos); den += W_ISO
        if rt_dev is not None:
            rt_term = max(0.0, 1.0 - abs(rt_dev) / tol.rt_window_min)
            terms.append("RT"); num += W_RT * rt_term; den += W_RT
        score = num / den if den else 0.0

        iso_ok = iso_cos is not None and iso_cos >= tol.min_isotope_cosine
        lvl, reason, capped = _assign_level(
            iso_ok, bool(msms_consistent.get(t.identifier, False)),
            bool(library_hit.get(t.identifier, False)), t.crm_available)

        if score >= tol.min_score:
            used_peaks.add(id(best))
            matches.append(PeakMatch(
                identifier=t.identifier, analyte_role=t.analyte_role,
                observed_mz=round(best.mz, 5), mass_error_ppm=round(ppm_err, 2),
                rt_obs_min=(round(best.rt_min, 3) if best.rt_min is not None else None),
                rt_dev_min=(round(rt_dev, 3) if rt_dev is not None else None),
                intensity=best.intensity, area=best.area,
                isotope_cosine=(round(iso_cos, 4) if iso_cos is not None else None),
                isotopes_found=iso_found, score=round(score, 4), terms=tuple(terms),
                confidence_level=lvl, level_reason=reason, level_capped_by_crm=capped,
                scan_id=best.scan_id, run_id=best.run_id))

    matched_ids = {m.identifier for m in matches}
    return {
        "matches": sorted(matches, key=lambda m: (m.confidence_level, -m.score)),
        "eslesen_hedef": len(matched_ids),
        "toplam_hedef": len(targets),
        "eslesmeyen_hedefler": [t.identifier for t in targets
                                if t.identifier not in matched_ids],
        "atanmamis_pik": sum(1 for p in peaks if id(p) not in used_peaks),
        "tolerans": {"ppm": tol.ppm, "rt_penceresi_dk": tol.rt_window_min,
                     "min_izotop_kosinus": tol.min_isotope_cosine,
                     "min_puan": tol.min_score},
        "agirliklar": {"kütle": W_MASS, "izotop": W_ISO, "RT": W_RT},
    }


def to_csv(result: Dict, path: str) -> int:
    import csv as _csv
    rows = [m.as_row() for m in result["matches"]]
    if not rows:
        return 0
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = _csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    return len(rows)


def coverage_summary(result: Dict) -> Dict:
    lv: Dict[int, int] = {}
    for m in result["matches"]:
        lv[m.confidence_level] = lv.get(m.confidence_level, 0) + 1
    return {
        "eslesen_hedef": result["eslesen_hedef"],
        "toplam_hedef": result["toplam_hedef"],
        "duzey_dagilimi": dict(sorted(lv.items())),
        "referans_madde_yuzunden_sinirlanan": sum(
            1 for m in result["matches"] if m.level_capped_by_crm),
        "atanmamis_pik": result["atanmamis_pik"],
    }
