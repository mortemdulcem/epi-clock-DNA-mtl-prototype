# -*- coding: utf-8 -*-
"""
forensic_coverage.method_export  (KA-15)
========================================
Hedef listesinin CIHAZ YONTEMINE AKTARILABILIR bicime cevrilmesi ve
gorev-dongusu (duty cycle) kisitina uyan ZAMAN DILIMLI cizelgenin kurulmasi.

KAPSAM BEYANI -- onemli: bu modul cihazi SURMEZ. Cihaz denetimi, veri toplama
baslatma ya da geri-okuma YAPMAZ; uretici yaziliminin ice aktarabilecegi bir
dahil etme listesi (inclusion list) DOSYASI uretir. Cihaz yontemine aktarma
islemi laboratuvar operatoru tarafindan yapilir. Bu sinir raporlarda ve
istemlerde aynen korunmalidir.

Cozulen teknik problem: zamanlanmis bir dahil etme listesinde, herhangi bir
anda es zamanli izlenen hedef sayisi cihazin dongu suresi butcesini asarsa,
tepe basina toplanan nokta sayisi duser ve pik bicimi bozulur. Bu modul
hedefleri RT pencerelerine gore zaman dilimlerine boler ve dilim basina es
zamanli hedef sayisini verilen ust sinirin altinda tutar; sinir asilirsa
hedefler belirme olasiligi puanina gore onceliklendirilir -- yani kesilen
hedef, en dusuk oncelikli olandir.

Bagimlilik: yok (yalnizca Python standart kutuphanesi).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple


@dataclass
class AcquisitionBudget:
    """Cihazin dongu suresi butcesi."""
    cycle_time_s: float = 1.0
    ms2_time_ms: float = 40.0
    survey_time_ms: float = 100.0
    min_points_per_peak: int = 10
    typical_peak_width_s: float = 12.0

    @property
    def max_concurrent(self) -> int:
        """Dongu suresi butcesinin izin verdigi es zamanli hedef sayisi."""
        avail = self.cycle_time_s * 1000.0 - self.survey_time_ms
        return max(1, int(avail // self.ms2_time_ms))

    @property
    def points_per_peak(self) -> float:
        return self.typical_peak_width_s / self.cycle_time_s


@dataclass
class InclusionEntry:
    identifier: str
    mz: float
    charge: int
    polarity: str
    rt_start_min: float
    rt_end_min: float
    collision_energy: Optional[float]
    segment: int
    priority: Optional[float]
    note: str


def _windows(targets: Sequence, half_width_min: float) -> List[Tuple[float, float]]:
    out = []
    for t in targets:
        rt = getattr(t, "rt_pred_min", None)
        out.append((0.0, 0.0) if rt is None
                   else (max(0.0, rt - half_width_min), rt + half_width_min))
    return out


def build_inclusion_list(targets: Sequence, budget: Optional[AcquisitionBudget] = None,
                         rt_half_width_min: float = 0.5, polarity: str = "+",
                         charge: int = 1,
                         collision_energy: Optional[Dict[str, float]] = None) -> Dict:
    """Zamanlanmis dahil etme listesi kurar ve gorev-dongusu kisitini uygular.

    RT ongorusu olmayan hedefler zamanlanamaz; bunlar ayri bir listede
    `zamanlanamayan` olarak dondurulur ve cizelgeye KONULMAZ -- sessizce tum
    kosuya yayilmalari, es zamanli hedef sayisini gercek disi sisirir.
    """
    budget = budget or AcquisitionBudget()
    ce = collision_energy or {}
    cap = budget.max_concurrent

    sched = [t for t in targets if getattr(t, "rt_pred_min", None) is not None]
    unsched = [getattr(t, "identifier", "?") for t in targets
               if getattr(t, "rt_pred_min", None) is None]
    wins = _windows(sched, rt_half_width_min)

    edges = sorted({w for lohi in wins for w in lohi})
    entries: List[InclusionEntry] = []
    dropped: List[Dict] = []
    seg_load: List[Dict] = []

    for si in range(len(edges) - 1):
        lo, hi = edges[si], edges[si + 1]
        if hi <= lo:
            continue
        mid = (lo + hi) / 2.0
        active = [(t, w) for t, w in zip(sched, wins) if w[0] <= mid <= w[1]]
        active.sort(key=lambda tw: -(getattr(tw[0], "emergence_score", None) or 0.0))
        keep, cut = active[:cap], active[cap:]
        seg_load.append({"dilim": si + 1, "aralik_dk": (round(lo, 3), round(hi, 3)),
                         "istenen": len(active), "alinan": len(keep),
                         "dusurulen": len(cut)})
        for t, _w in keep:
            entries.append(InclusionEntry(
                identifier=t.identifier, mz=round(t.mz, 5), charge=charge,
                polarity=polarity, rt_start_min=round(lo, 3), rt_end_min=round(hi, 3),
                collision_energy=ce.get(t.identifier), segment=si + 1,
                priority=getattr(t, "emergence_score", None),
                note=getattr(t, "analyte_role", "")))
        for t, _w in cut:
            dropped.append({"identifier": t.identifier, "dilim": si + 1,
                            "sebep": "döngü süresi bütçesi (eş zamanlı hedef üst sınırı)",
                            "oncelik": getattr(t, "emergence_score", None)})

    return {
        "entries": entries,
        "zamanlanamayan": unsched,
        "dusurulen": dropped,
        "dilim_yuku": seg_load,
        "butce": {
            "dongu_suresi_s": budget.cycle_time_s,
            "es_zamanli_ust_sinir": cap,
            "tepe_basina_nokta": round(budget.points_per_peak, 1),
            "nokta_yeterli_mi": budget.points_per_peak >= budget.min_points_per_peak,
        },
        "kapsam_beyani": ("Bu çıktı bir DOSYADIR; cihaz denetimi yapılmaz. "
                          "Cihaz yöntemine aktarma işlemi operatöre aittir."),
    }


def to_csv(result: Dict, path: str) -> int:
    rows = [e.__dict__ for e in result["entries"]]
    if not rows:
        return 0
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    return len(rows)


def feasibility_report(result: Dict) -> Dict:
    b = result["butce"]
    over = [s for s in result["dilim_yuku"] if s["dusurulen"] > 0]
    return {
        "girdi_hedef": len(result["entries"]) + len(result["dusurulen"])
                       + len(result["zamanlanamayan"]),
        "listeye_giren": len(result["entries"]),
        "butce_yuzunden_dusen": len(result["dusurulen"]),
        "rt_ongorusu_olmadigi_icin_zamanlanamayan": len(result["zamanlanamayan"]),
        "dilim_sayisi": len(result["dilim_yuku"]),
        "asiri_yuklu_dilim": len(over),
        "es_zamanli_ust_sinir": b["es_zamanli_ust_sinir"],
        "tepe_basina_nokta": b["tepe_basina_nokta"],
        "pik_bicimi_yeterli": b["nokta_yeterli_mi"],
    }
