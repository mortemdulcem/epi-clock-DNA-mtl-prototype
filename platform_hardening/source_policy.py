# -*- coding: utf-8 -*-
"""
platform_hardening.source_policy  (B-07, B-08)
==============================================
Dis kaynaklarin lisans ve erisim durumunun kayda baglanmasi ve lisans
gerektiren uc noktalara cagrinin KAPIYA baglanmasi.

Cozulen iki problem:

B-07 (uyum) -- api.drugbank.com ve go.drugbank.com iki modulde
referanslaniyordu. DrugBank API erisimi lisans sozlesmesine baglidir; akademik
kullanim icin ayrica izin gerekir. Lisans dogrulanmadan yapilan bir cagri,
yalnizca teknik degil hukuki bir uyum sorunudur.

B-08 -- UK Biobank, onayli proje basvurusu olmadan programli olarak
erisilemez; kodda erisim denemesi daima basarisiz olur. Kaynagin "planlanan
dogrulama kohortu" olarak acikca isaretlenmesi, basarisiz cagriyi bir hata
gibi gostermek yerine durumu dogru tanimlar.

Kapi mantigi: lisans gerektiren bir kaynaga cagri, ilgili lisans beyani ortam
degiskeniyle ACIKCA verilmedikce LicenseRequired yukseltir ve yerine
kullanilabilecek acik kaynaklari bildirir.

Bagimlilik: yok.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from urllib.parse import urlsplit

OPEN = "acik"
LICENSE = "lisansli"
APPLICATION = "basvuru_gerekli"


class SourcePolicyError(RuntimeError):
    """Kaynak politikasi ihlali."""


class LicenseRequired(SourcePolicyError):
    """Kaynak lisans sozlesmesine bagli; beyan verilmemis."""


class AccessByApplication(SourcePolicyError):
    """Kaynak yalnizca onayli proje basvurusuyla erisilebilir."""


@dataclass
class Source:
    key: str
    hosts: List[str]
    status: str
    note: str
    attest_env: Optional[str] = None
    substitutes: List[str] = field(default_factory=list)


REGISTRY: Dict[str, Source] = {
    "drugbank": Source(
        "drugbank", ["api.drugbank.com", "go.drugbank.com", "www.drugbank.ca"],
        LICENSE,
        "DrugBank API erisimi lisans sozlesmesine baglidir; akademik kullanim "
        "icin ayri izin gerekir. Lisans dogrulanana kadar uc nokta devre disi.",
        attest_env="EPICLOCK_DRUGBANK_LICENSE",
        substitutes=["pharmgkb (api.pharmgkb.org)", "cpic (cpicpgx.org)"]),
    "ukbiobank": Source(
        "ukbiobank", ["www.ukbiobank.ac.uk", "ukbiobank.ac.uk"],
        APPLICATION,
        "Onayli proje basvurusu olmadan veri alinamaz. Kaynak, PLANLANAN "
        "dogrulama kohortu olarak isaretlenmistir; bildirilen sonuclarin "
        "uretiminde kullanilmamistir.",
        substitutes=[]),
    "pharmgkb":  Source("pharmgkb", ["api.pharmgkb.org"], OPEN, "Acik erisim."),
    "cpic":      Source("cpic", ["cpicpgx.org", "api.cpicpgx.org"], OPEN, "Acik erisim."),
    "ncbi":      Source("ncbi", ["eutils.ncbi.nlm.nih.gov", "www.ncbi.nlm.nih.gov",
                                 "ftp.ncbi.nlm.nih.gov"], OPEN,
                        "Acik erisim; anahtarli kullanimda 10 istek/s siniri."),
    "pubchem":   Source("pubchem", ["pubchem.ncbi.nlm.nih.gov"], OPEN, "Acik erisim."),
    "ewascatalog": Source("ewascatalog", ["ewascatalog.org", "www.ewascatalog.org"],
                          OPEN, "Acik erisim."),
}

_BY_HOST = {h: s for s in REGISTRY.values() for h in s.hosts}


def _attested(src: Source, env: Optional[Dict[str, str]] = None) -> bool:
    if not src.attest_env:
        return False
    e = os.environ if env is None else env
    return str(e.get(src.attest_env, "")).strip().lower() in ("1", "true", "yes", "evet")


def classify(url_or_host: str) -> Optional[Source]:
    """URL veya ana makine adindan kaynak kaydini bulur."""
    h = url_or_host
    if "//" in url_or_host:
        h = urlsplit(url_or_host).hostname or url_or_host
    h = (h or "").lower().lstrip(".")
    if h in _BY_HOST:
        return _BY_HOST[h]
    for host, s in _BY_HOST.items():
        if h.endswith("." + host) or host.endswith("." + h):
            return s
    return None


def assert_allowed(url: str, env: Optional[Dict[str, str]] = None) -> Source:
    """Cagri oncesi kapi. Izinli degilse ACIKLAYICI istisna yukseltir."""
    src = classify(url)
    if src is None:
        return Source("bilinmeyen", [], OPEN, "Kayitta yok; politika tanimlanmamis.")
    if src.status == OPEN:
        return src
    if src.status == APPLICATION:
        raise AccessByApplication(
            f"'{src.key}' programli olarak erisilemez. {src.note}")
    if src.status == LICENSE:
        if _attested(src, env):
            return src
        alt = ("Yerine kullanilabilir acik kaynaklar: " + ", ".join(src.substitutes)
               if src.substitutes else "")
        raise LicenseRequired(
            f"'{src.key}' lisans gerektiriyor ve lisans beyani verilmemis. "
            f"{src.note} Lisansiniz varsa {src.attest_env}=1 ayarlayin. {alt}".strip())
    return src


def policy_table(env: Optional[Dict[str, str]] = None) -> List[Dict]:
    """Butun kaynaklarin guncel politika durumu -- rapora eklenebilir."""
    out = []
    for s in REGISTRY.values():
        out.append({"kaynak": s.key, "durum": s.status,
                    "ana_makineler": ", ".join(s.hosts),
                    "lisans_beyani": (_attested(s, env) if s.attest_env else "—"),
                    "ikame": ", ".join(s.substitutes) or "—",
                    "not": s.note})
    return out
