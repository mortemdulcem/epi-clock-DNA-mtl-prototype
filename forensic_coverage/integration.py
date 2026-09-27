# -*- coding: utf-8 -*-
"""
forensic_coverage.integration
=============================
EPiClock platformunun MEVCUT modulleriyle koprü. Katkisal tasarim ilkesi:
bu paket mevcut modulleri DEGISTIRMEZ, ICE AKTARMAYI ZORUNLU KILMAZ ve
bulamadiginda HATA VERMEZ -- kendi yoluna devam eder.

Koprünün isi: Markush kural motorunun urettigi varyantlari bu paketin
VariantInput bicimine cevirmek ve anomali toplulugunun isaretledigi
tanimlanmamis oruntuleri suheli tarama listesine baglamak.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence

from .suspect_screening import VariantInput
from .emergence_prior import VariantEvidence


def _try_import(name: str):
    """Mevcut platform modulunu istege bagli ice aktarir; yoksa None."""
    for path in (f"modules.{name}", name):
        try:
            mod = __import__(path, fromlist=["*"])
            return mod
        except Exception:
            continue
    return None


def platform_available() -> Dict[str, bool]:
    """Hangi mevcut modullerin erisilebilir oldugunu bildirir."""
    names = ["substance_detection", "substance_usage_inference", "molecular_gnn",
             "unknown_substance_detection", "nps_derivatives", "nps_analytical_library",
             "universal_pharmacology_database", "pharmacophore_library"]
    return {n: _try_import(n) is not None for n in names}


def from_markush_variants(variants: Iterable[Dict[str, Any]],
                          id_key: str = "identifier",
                          formula_key: str = "formula",
                          smiles_key: str = "smiles") -> List[VariantInput]:
    """Markush motorunun sozluk ciktisini VariantInput listesine cevirir.

    Beklenen en az alan: formul. Kimlik yoksa sira numarasi uretilir.
    Belirme olasiligi girdileri varsa (synthetic_steps vb.) tasinir; yoksa
    VariantEvidence eksik girdilerle olusturulur ve skor "dusuk guven" doner.
    """
    out: List[VariantInput] = []
    for i, v in enumerate(variants, 1):
        fm = str(v.get(formula_key) or "").strip()
        if not fm:
            continue
        ident = str(v.get(id_key) or f"MARKUSH-{i:05d}")
        ev = VariantEvidence(
            identifier=ident, formula=fm,
            synthetic_steps=v.get("synthetic_steps"),
            precursor_controlled=v.get("precursor_controlled"),
            structural_distance_to_scheduled=v.get("structural_distance_to_scheduled"),
            predicted_potency_norm=v.get("predicted_potency_norm"),
            scaffold_seizure_count=v.get("scaffold_seizure_count"))
        out.append(VariantInput(identifier=ident, formula=fm,
                                smiles=str(v.get(smiles_key) or ""), evidence=ev))
    return out


def anomaly_to_followup(anomaly_result: Any,
                        candidate_variants: Sequence[VariantInput]) -> Dict[str, Any]:
    """Anomali toplulugu ciktisini suheli tarama onerisine baglar.

    Kurgu: anomali toplulugu "burada tanimlanmamis bir maruziyet var" der;
    bu fonksiyon o isarete karsilik taranacak aday yapi listesini dondurur.
    Anomali nesnesinden yalnizca varsa okunan alanlar kullanilir; bicimi
    taninmazsa aday liste oldugu gibi gecirilir.
    """
    score = getattr(anomaly_result, "anomaly_score", None)
    is_anom = getattr(anomaly_result, "is_anomaly", None)
    cpgs = getattr(anomaly_result, "affected_cpgs", None) or []
    return {
        "anomaly_detected": is_anom,
        "anomaly_score": score,
        "affected_cpg_count": len(cpgs),
        "recommendation": ("Tanimlanmamis oruntu isaretlendi: asagidaki aday yapilar "
                           "icin hedefli HRMS suheli taramasi yapilmalidir."
                           if is_anom else
                           "Anomali isareti yok; rutin panel yeterlidir."),
        "candidates": [v.identifier for v in candidate_variants],
        "candidate_count": len(candidate_variants),
    }
