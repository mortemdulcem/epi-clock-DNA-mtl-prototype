# -*- coding: utf-8 -*-
"""
forensic_coverage.hrms_ingest  (KA-13)
======================================
Ham HRMS kosusunun ICE ALINMASI: olculmus pik listesinin okunmasi.

Neden gerekli: paketin diger modulleri BEKLENEN degerleri (teorik m/z, ongorulen
alikonma penceresi) uretir. Bu modul, cihazdan cikan OLCULEN degerleri
(observed_mz, gercek RT, pik siddeti/alani, tarama ve kosu kimligi) sisteme
alir; boylece beklenen ile olculen eslestirilebilir hale gelir (KA-14).

Desteklenen girdi bicimleri
---------------------------
1) Pik listesi CSV/TSV -- laboratuvar yaziliminin disa aktardigi tablo. Sutun
   adlari serbesttir; `column_map` ile eslenir, verilmezse yaygin adlar
   otomatik taninir. Basliklar normalize edilir, boylece 'RT (min)',
   'rt_min' ve 'RT [minutes]' ayni alana baglanir.
2) mzML -- HUPO-PSI standart bicimi. Base64 kodlu ikili diziler zlib
   sikistirmasi ve 32/64-bit kayan nokta secenekleriyle cozulur; tarama
   baslangic zamani saniye verilmisse dakikaya cevrilir.

Bagimlilik: yok (yalnizca Python standart kutuphanesi).

SINIR -- onemli: bu modul pik AYIKLAMA (deconvolution, adduct gruplama,
izotop kumelemesi) YAPMAZ. Profil veriden basit yerel-maksimum centroidlemesi
yapabilir, ancak uretici yaziliminin centroidleme kalitesinin yerine gecmez.
Rapor edilecek olculer icin laboratuvarin kendi ayiklama cikisini kullanin.
"""
from __future__ import annotations

import base64
import csv
import struct
import zlib
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple


class IngestError(ValueError):
    """Girdi bicimi cozumlenemedi."""


@dataclass
class Peak:
    """Cihazdan olculmus tek bir pik."""
    mz: float
    rt_min: Optional[float] = None
    intensity: Optional[float] = None
    area: Optional[float] = None
    scan_id: Optional[str] = None
    run_id: Optional[str] = None
    ms_level: int = 1
    charge: Optional[int] = None
    polarity: Optional[str] = None

    def as_dict(self) -> Dict:
        return dict(self.__dict__)


DEFAULT_COLUMNS: Dict[str, Tuple[str, ...]] = {
    "mz":        ("mz", "m/z", "observed_mz", "measured_mz", "mass", "mz_obs",
                  "precursor_mz", "precursormz"),
    "rt_min":    ("rt", "rt_min", "retention_time", "rt_minutes", "rtmin",
                  "retentiontime", "rt_obs"),
    "intensity": ("intensity", "height", "int", "apex_intensity", "abundance"),
    "area":      ("area", "peak_area", "integrated_area"),
    "scan_id":   ("scan", "scan_id", "scannum", "scan_number", "spectrum_id"),
    "run_id":    ("run", "run_id", "file", "filename", "sample", "sample_id"),
    "ms_level":  ("ms_level", "mslevel", "level"),
    "charge":    ("charge", "z", "charge_state"),
    "polarity":  ("polarity", "ion_mode", "mode"),
}


def _norm(s: str) -> str:
    """Sutun adini normalize eder: kucuk harf, yalnizca harf ve rakam.

    Bu sayede 'RT (min)', 'rt_min', 'RT [minutes]' ve 'rtmin' ayni anahtara
    indirgenir -- laboratuvar yazilimlarinin birim parantezli basliklari da
    taninir.
    """
    return "".join(ch for ch in s.strip().lower() if ch.isalnum())


def _build_map(header: Sequence[str],
               column_map: Optional[Dict[str, str]]) -> Dict[str, int]:
    low = {_norm(h): i for i, h in enumerate(header)}
    out: Dict[str, int] = {}
    if column_map:
        for field_name, col in column_map.items():
            key = _norm(col)
            if key not in low:
                raise IngestError(f"'{col}' sutunu dosyada yok. Basliklar: {list(header)}")
            out[field_name] = low[key]
        if "mz" not in out:
            raise IngestError("column_map 'mz' alanini icermek zorundadir.")
        return out
    for field_name, aliases in DEFAULT_COLUMNS.items():
        for a in aliases:
            if _norm(a) in low:
                out[field_name] = low[_norm(a)]
                break
    if "mz" not in out:
        raise IngestError(
            "m/z sutunu taninamadi. Basliklar: %s. `column_map={'mz': '<sutun>'}` "
            "ile acikca belirtin." % list(header))
    return out


def _num(v: Optional[str]) -> Optional[float]:
    v = (v or "").strip().replace(",", ".")
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def read_peaklist(path: str, column_map: Optional[Dict[str, str]] = None,
                  delimiter: Optional[str] = None,
                  default_run_id: Optional[str] = None) -> List[Peak]:
    """Pik listesi CSV/TSV dosyasini okur ve Peak nesnelerine cevirir."""
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        sample = fh.read(4096); fh.seek(0)
        if delimiter is None:
            delimiter = "\t" if sample.count("\t") > sample.count(",") else ","
        rdr = csv.reader(fh, delimiter=delimiter)
        try:
            header = next(rdr)
        except StopIteration:
            raise IngestError("Dosya bos.")
        cmap = _build_map(header, column_map)
        peaks: List[Peak] = []
        for row in rdr:
            if not row or len(row) <= cmap["mz"]:
                continue
            mz = _num(row[cmap["mz"]])
            if mz is None or mz <= 0:
                continue

            def g(f: str) -> Optional[str]:
                i = cmap.get(f)
                return row[i] if (i is not None and i < len(row)) else None

            lvl = _num(g("ms_level")); chg = _num(g("charge"))
            peaks.append(Peak(
                mz=mz, rt_min=_num(g("rt_min")), intensity=_num(g("intensity")),
                area=_num(g("area")), scan_id=(g("scan_id") or None),
                run_id=(g("run_id") or default_run_id),
                ms_level=int(lvl) if lvl else 1,
                charge=int(chg) if chg else None,
                polarity=(g("polarity") or None)))
    if not peaks:
        raise IngestError("Gecerli pik bulunamadi.")
    return peaks


_ACC = {
    "mz_array": "MS:1000514", "int_array": "MS:1000515",
    "f64": "MS:1000523", "f32": "MS:1000521",
    "zlib": "MS:1000574", "no_comp": "MS:1000576",
    "ms_level": "MS:1000511", "scan_start": "MS:1000016",
    "pos_scan": "MS:1000130", "neg_scan": "MS:1000129",
    "prec_mz": "MS:1000744", "charge": "MS:1000041",
}


def _decode_binary(b64: str, is64: bool, zipped: bool) -> Tuple[float, ...]:
    raw = base64.b64decode(b64)
    if zipped:
        raw = zlib.decompress(raw)
    fmt = "<%dd" % (len(raw) // 8) if is64 else "<%df" % (len(raw) // 4)
    return struct.unpack(fmt, raw)


def _local_maxima(mzs: Sequence[float], ints: Sequence[float],
                  min_intensity: float, max_peaks: int) -> List[int]:
    idx: List[int] = []
    n = len(ints)
    for i in range(1, n - 1):
        v = ints[i]
        if v >= min_intensity and v >= ints[i - 1] and v >= ints[i + 1]:
            idx.append(i)
    if n and n <= 2:
        idx = [i for i in range(n) if ints[i] >= min_intensity]
    idx.sort(key=lambda i: -ints[i])
    return sorted(idx[:max_peaks])


def read_mzml(path: str, ms_level: Optional[int] = 1,
              min_intensity: float = 0.0, max_peaks_per_scan: int = 400,
              centroid_profile: bool = True) -> List[Peak]:
    """mzML dosyasindan pik listesi cikarir.

    `ms_level=None` verilirse tum seviyeler okunur. `centroid_profile=True` ise
    profil veride yerel maksimumlar alinir; dosya zaten centroid ise esigin
    ustundeki tum noktalar korunur.
    """
    import xml.etree.ElementTree as ET

    peaks: List[Peak] = []
    run_id = None
    for ev, el in ET.iterparse(path, events=("start", "end")):
        tag = el.tag.rsplit("}", 1)[-1]
        if ev == "start" and tag == "run":
            run_id = el.get("id")
        elif ev == "end" and tag == "spectrum":
            lvl, rt, pol, chg = 1, None, None, None
            arrays: List[Dict] = []
            for cv in el.iter():
                if cv.tag.rsplit("}", 1)[-1] != "cvParam":
                    continue
                acc = cv.get("accession")
                if acc == _ACC["ms_level"]:
                    lvl = int(float(cv.get("value", 1)))
                elif acc == _ACC["scan_start"]:
                    v = float(cv.get("value", "nan"))
                    unit = (cv.get("unitName") or "minute").lower()
                    rt = v / 60.0 if unit.startswith("sec") else v
                elif acc == _ACC["pos_scan"]:
                    pol = "+"
                elif acc == _ACC["neg_scan"]:
                    pol = "-"
                elif acc == _ACC["charge"]:
                    chg = int(float(cv.get("value")))
            if ms_level is None or lvl == ms_level:
                for bda in el.iter():
                    if bda.tag.rsplit("}", 1)[-1] != "binaryDataArray":
                        continue
                    accs = {cv.get("accession") for cv in bda.iter()
                            if cv.tag.rsplit("}", 1)[-1] == "cvParam"}
                    b64el = None
                    for ch in bda.iter():
                        if ch.tag.rsplit("}", 1)[-1] == "binary":
                            b64el = ch; break
                    if b64el is None or not (b64el.text or "").strip():
                        continue
                    kind = ("mz" if _ACC["mz_array"] in accs else
                            "int" if _ACC["int_array"] in accs else None)
                    if kind is None:
                        continue
                    arrays.append({"kind": kind,
                                   "vals": _decode_binary(b64el.text.strip(),
                                                          _ACC["f64"] in accs,
                                                          _ACC["zlib"] in accs)})
                mzs = next((a["vals"] for a in arrays if a["kind"] == "mz"), None)
                ints = next((a["vals"] for a in arrays if a["kind"] == "int"), None)
                if mzs and ints and len(mzs) == len(ints):
                    keep = (_local_maxima(mzs, ints, min_intensity, max_peaks_per_scan)
                            if centroid_profile else
                            [i for i, v in enumerate(ints)
                             if v >= min_intensity][:max_peaks_per_scan])
                    sid = el.get("id")
                    for i in keep:
                        peaks.append(Peak(mz=mzs[i], rt_min=rt, intensity=ints[i],
                                          scan_id=sid, run_id=run_id, ms_level=lvl,
                                          charge=chg, polarity=pol))
            el.clear()
    if not peaks:
        raise IngestError("mzML dosyasindan pik cikarilamadi "
                          "(ms_level/min_intensity filtrelerini kontrol edin).")
    return peaks


def summarize(peaks: Sequence[Peak]) -> Dict:
    """Ice alinan pik listesinin ozeti -- ayiklamanin dogru okundugunu dogrular."""
    rts = [p.rt_min for p in peaks if p.rt_min is not None]
    ints = [p.intensity for p in peaks if p.intensity is not None]
    return {
        "pik_sayisi": len(peaks),
        "kosu_sayisi": len({p.run_id for p in peaks if p.run_id}),
        "ms_seviyeleri": sorted({p.ms_level for p in peaks}),
        "mz_araligi": (round(min(p.mz for p in peaks), 4),
                       round(max(p.mz for p in peaks), 4)),
        "rt_araligi_dk": (round(min(rts), 3), round(max(rts), 3)) if rts else None,
        "rt_tasiyan_pik": len(rts),
        "siddet_tasiyan_pik": len(ints),
        "alan_tasiyan_pik": sum(1 for p in peaks if p.area is not None),
    }


def rt_slice(peaks: Sequence[Peak], lo_min: float, hi_min: float) -> List[Peak]:
    return [p for p in peaks if p.rt_min is not None and lo_min <= p.rt_min <= hi_min]


def mz_window(peaks: Sequence[Peak], center: float, ppm: float) -> List[Peak]:
    tol = center * ppm * 1e-6
    return [p for p in peaks if abs(p.mz - center) <= tol]
