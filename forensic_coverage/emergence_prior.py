# -*- coding: utf-8 -*-
"""
forensic_coverage.emergence_prior  (KA-10)
==========================================
PIYASADA BELIRME OLASILIGI siralamasi.

Sorun: Markush kural motoru "kural icinde ama kayit disinda" -- yani HENUZ VAR
OLMAYAN -- binlerce varyant uretir (or. sentetik kannabinoid kuralinda 4.608).
Laboratuvar bunlarin hepsini taramaya alamaz; belki 20-50 tanesini alabilir.

Bu modul o listeyi SIRALAR: hangi varyantin once var olacagini kestirir. Cikti,
sinirli tarama butcesiyle panele eklenecek oncelikli analit listesidir.

Ne hesaplamaz: bir bilesigin saptanamaz olma olasiligini hesaplamaz. Olculen
buyukluk, bilesigin piyasada BELIRME olasiligidir -- yani neyin taranacagina
karar vermek icin gereken buyukluk.

Model: log-dogrusal, capraz bilesenli. Agirliklar YAPILANDIRILABILIR onsel
degerlerdir; cikti bir SIRALAMA oldugundan agirliklarin olcegine karsi
dayaniklidir. Mutlak olasilik olarak degil, goreli oncelik skoru olarak
yorumlanmalidir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence


@dataclass
class EmergenceWeights:
    """Bilesen agirliklari (onsel; yapilandirilabilir)."""
    synthetic_accessibility: float = 1.0
    precursor_availability: float = 1.0
    proximity_to_scheduled: float = 1.2
    predicted_potency: float = 1.0
    scaffold_precedent: float = 1.3

    def as_dict(self) -> Dict[str, float]:
        return dict(self.__dict__)


@dataclass
class VariantEvidence:
    """Tek varyant icin belirme olasiligini besleyen girdiler.

    Tum girdiler istege baglidir; eksik girdi notr (0,5) kabul edilir ve
    `missing` alaninda bildirilir -- boylece skorun ne kadar bilgiye dayandigi
    gorunur kalir.
    """
    identifier: str
    formula: str = ""
    synthetic_steps: Optional[int] = None            # az adim -> yuksek erisilebilirlik
    precursor_controlled: Optional[bool] = None      # denetimli oncu -> dusuk
    structural_distance_to_scheduled: Optional[float] = None  # 0-1; kucuk -> yakin -> yuksek
    predicted_potency_norm: Optional[float] = None   # 0-1; QSAR cikti
    scaffold_seizure_count: Optional[int] = None     # gecmis ele gecirme sikligi


@dataclass
class EmergenceScore:
    identifier: str
    formula: str
    score: float                  # 0-1 arasi goreli oncelik
    rank: int = 0
    components: Dict[str, float] = field(default_factory=dict)
    missing: List[str] = field(default_factory=list)
    confidence: str = ""
    rationale: str = ""

    def as_row(self) -> Dict[str, object]:
        return {"rank": self.rank, "identifier": self.identifier,
                "formula": self.formula, "score": round(self.score, 4),
                "confidence": self.confidence,
                "missing_inputs": ";".join(self.missing),
                **{f"c_{k}": round(v, 3) for k, v in self.components.items()},
                "rationale": self.rationale}


def _clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _c_synth(steps: Optional[int]) -> Optional[float]:
    """Sentez adim sayisi -> erisilebilirlik (az adim yuksek puan)."""
    if steps is None:
        return None
    return _clamp01(math.exp(-0.25 * max(0, steps - 1)))


def _c_precursor(controlled: Optional[bool]) -> Optional[float]:
    if controlled is None:
        return None
    return 0.25 if controlled else 1.0


def _c_proximity(dist: Optional[float]) -> Optional[float]:
    """Denetimli bilesige yapisal yakinlik.

    Gizli uretici genellikle ASGARI yapisal degisiklikle mevzuat bosluğu arar;
    bu nedenle denetimli bir bilesige YAKIN varyantlar daha olasidir.
    """
    if dist is None:
        return None
    return _clamp01(1.0 - dist)


def _c_potency(p: Optional[float]) -> Optional[float]:
    if p is None:
        return None
    return _clamp01(p)


def _c_precedent(n: Optional[int]) -> Optional[float]:
    """Iskeletin gecmis ele gecirme sikligi -> onsel olasilik."""
    if n is None:
        return None
    return _clamp01(math.log1p(max(0, n)) / math.log1p(50.0))


_COMPONENTS = (
    ("synthetic_accessibility", _c_synth, "synthetic_steps"),
    ("precursor_availability", _c_precursor, "precursor_controlled"),
    ("proximity_to_scheduled", _c_proximity, "structural_distance_to_scheduled"),
    ("predicted_potency", _c_potency, "predicted_potency_norm"),
    ("scaffold_precedent", _c_precedent, "scaffold_seizure_count"),
)


def score_variant(ev: VariantEvidence,
                  w: Optional[EmergenceWeights] = None) -> EmergenceScore:
    """Tek varyant icin goreli belirme oncelik skoru."""
    w = w or EmergenceWeights()
    wd = w.as_dict()
    comps: Dict[str, float] = {}
    missing: List[str] = []
    num = den = 0.0
    for name, fn, attr in _COMPONENTS:
        v = fn(getattr(ev, attr))
        if v is None:
            missing.append(attr)
            v = 0.5
        comps[name] = v
        wt = wd[name]
        num += wt * math.log(max(v, 1e-6))
        den += wt
    score = math.exp(num / den) if den else 0.0

    known = len(_COMPONENTS) - len(missing)
    conf = "yuksek" if known >= 4 else ("orta" if known >= 2 else "dusuk")
    top = sorted(comps.items(), key=lambda kv: -kv[1])[:2]
    rationale = "belirleyici bilesenler: " + ", ".join(f"{k}={v:.2f}" for k, v in top)
    if missing:
        rationale += f" | {len(missing)} girdi eksik (notr kabul edildi)"
    return EmergenceScore(identifier=ev.identifier, formula=ev.formula,
                          score=score, components=comps, missing=missing,
                          confidence=conf, rationale=rationale)


def rank_variants(evidence: Sequence[VariantEvidence],
                  w: Optional[EmergenceWeights] = None,
                  top: Optional[int] = None) -> List[EmergenceScore]:
    """Varyant listesini belirme olasiligina gore siralar.

    Cikti: panele eklenecek oncelikli analit listesi (en olasi en ustte).
    """
    out = [score_variant(e, w) for e in evidence]
    out.sort(key=lambda s: -s.score)
    for i, s in enumerate(out, 1):
        s.rank = i
    return out[:top] if top else out


def screening_shortlist(evidence: Sequence[VariantEvidence], budget: int = 30,
                        w: Optional[EmergenceWeights] = None,
                        min_confidence: str = "dusuk") -> List[Dict[str, object]]:
    """Tarama butcesine gore kesin kisa liste.

    budget: panele eklenebilecek analit sayisi.
    min_confidence: 'dusuk' | 'orta' | 'yuksek' -- yeterli girdisi olmayan
    varyantlari disarida birakmak icin.
    """
    levels = {"dusuk": 0, "orta": 1, "yuksek": 2}
    need = levels.get(min_confidence, 0)
    ranked = rank_variants(evidence, w)
    kept = [s for s in ranked if levels[s.confidence] >= need]
    for i, s in enumerate(kept, 1):
        s.rank = i
    return [s.as_row() for s in kept[:budget]]
