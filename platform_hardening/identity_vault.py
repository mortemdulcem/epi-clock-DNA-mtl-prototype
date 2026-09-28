# -*- coding: utf-8 -*-
"""
platform_hardening.identity_vault  (B-03)
=========================================
Kimlik alanlari icin anahtarli takma adlandirma (pseudonymisation).

Cozulen problem: `patients` tablosunda first_name, last_name ve date_of_birth
sifrelenmemis kolonlar olarak tutuluyordu. Bu alanlar KVKK ve GDPR kapsaminda
korunmasi gereken kisisel veridir; havuzda gdpr_anonymization.py bulunmasina
karsin sema duzeyinde bir onlem yoktu.

KAPSAM BEYANI -- onemli: bu modul SIFRELEME YAPMAZ. Anahtarli bir ozet islevi
(HMAC-SHA256) ile GERI DONDURULEMEZ takma ad uretir. Takma adlandirma, veriyi
dogrudan kimlik tasimayan bir belirtece cevirir; ayni girdi ayni belirteci
verdigi icin kayitlar eslenebilir kalir, ancak belirtecten kimlige donulemez.
Kimligin geri alinabilmesi gerekiyorsa tersine cevrilebilir sifreleme gerekir
ve bu, standart kutuphane disinda bir kriptografi kutuphanesi ister
(ornegin `cryptography` paketinin Fernet biçimi). O gereksinim bu modulun
kapsami disindadir ve boyle bir ihtiyac varsa ayrica ele alinmalidir.

Anahtar yonetimi: anahtar ortam degiskeninden okunur, kodda saklanmaz. Anahtar
degisirse belirtecler de degisir; bu nedenle anahtarin kalici olarak
saklanmasi ve yedeklenmesi kurumun sorumlulugundadir.

Bagimlilik: yok.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import unicodedata
from dataclasses import dataclass
from typing import Dict, Optional

KEY_ENV = "EPICLOCK_PSEUDONYM_KEY"
SENSITIVE_FIELDS = ("first_name", "last_name", "date_of_birth",
                    "national_id", "address", "phone")


class VaultError(RuntimeError):
    """Takma adlandirma yapilamadi."""


MIN_KEY_LEN = 32


def _key(explicit: Optional[bytes] = None) -> bytes:
    """Anahtari getirir ve uzunlugunu DOGRULAR.

    Uzunluk denetimi her iki yol icin de uygulanir: dogrudan verilen anahtar da
    ortam degiskeninden okunan anahtar da en az MIN_KEY_LEN bayt olmalidir.
    Aksi hâlde cagirici zayif bir anahtar gecirip korundugunu sanabilir.
    """
    if explicit is not None:
        k = explicit if isinstance(explicit, (bytes, bytearray)) else str(explicit).encode("utf8")
        if len(k) < MIN_KEY_LEN:
            raise VaultError(
                f"Verilen takma adlandirma anahtari cok kisa: {len(k)} bayt, "
                f"en az {MIN_KEY_LEN} bayt olmalidir.")
        return bytes(k)
    k = os.environ.get(KEY_ENV, "")
    if not k:
        raise VaultError(
            f"{KEY_ENV} ortam degiskeni tanimli degil. Takma adlandirma anahtari "
            "kodda saklanmaz; kurulum sirasinda ayarlanmalidir.")
    if len(k.encode("utf8")) < MIN_KEY_LEN:
        raise VaultError(f"{KEY_ENV} en az {MIN_KEY_LEN} bayt olmalidir "
                         f"(su an {len(k.encode('utf8'))}).")
    return k.encode("utf8")


def _norm(v: str) -> str:
    """Belirtecin yazim farklarindan etkilenmemesi icin normalize eder."""
    s = unicodedata.normalize("NFKC", str(v)).strip().casefold()
    return " ".join(s.split())


def pseudonymise(value: str, field: str, key: Optional[bytes] = None,
                 length: int = 32) -> str:
    """Tek bir alan degeri icin geri dondurulemez, kararli belirtec uretir.

    `field` adi da ozete katilir; boylece ayni deger farkli alanlarda farkli
    belirtec verir ve alanlar arasi baglanti kurulamaz.
    """
    if value is None or str(value).strip() == "":
        raise VaultError("bos deger takma adlandirilamaz.")
    msg = (field + "\x1f" + _norm(value)).encode("utf8")
    return hmac.new(_key(key), msg, hashlib.sha256).hexdigest()[:length]


@dataclass
class VaultReport:
    replaced: Dict[str, str]
    untouched: Dict[str, object]

    def as_dict(self) -> Dict:
        return {"takma_adlandirilan": dict(self.replaced),
                "dokunulmayan": dict(self.untouched)}


def pseudonymise_record(record: Dict, fields=SENSITIVE_FIELDS,
                        key: Optional[bytes] = None) -> VaultReport:
    """Bir kaydin kimlik alanlarini belirteclerle degistirir.

    Cikti, ozgun degeri HIC tasimaz; kayit disina yalnizca belirtec verilir.
    """
    replaced, untouched = {}, {}
    for k, v in record.items():
        if k in fields and v is not None and str(v).strip() != "":
            replaced[k] = pseudonymise(v, k, key=key)
        else:
            untouched[k] = v
    return VaultReport(replaced, untouched)


def is_pseudonymised(record: Dict, fields=SENSITIVE_FIELDS) -> bool:
    """Kayitta duz metin kimlik alani kalip kalmadigini denetler."""
    for k, v in record.items():
        if k in fields and v is not None and str(v).strip():
            s = str(v)
            if not (len(s) in (32, 64) and all(c in "0123456789abcdef" for c in s)):
                return False
    return True
