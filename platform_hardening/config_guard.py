# -*- coding: utf-8 -*-
"""
platform_hardening.config_guard  (B-01)
=======================================
Baslangicta zorunlu yapilandirma denetimi (fail-fast).

Cozulen problem: DATABASE_URL tanimli degilse kalicilik katmani `engine = None`
atayip hata VERMEDEN yukleniyordu. Uretimde eksik ortam degiskeni, hasta ve
analiz kayitlarinin hic yazilmamasina -- yani sessiz veri kaybina -- yol acar.
Sessiz kayip, bir sure sonra fark edildiginde telafi edilemez.

Cozum: kalicilik ya ACIKCA istenir ve yapilandirmasi eksiksizdir, ya da ACIKCA
devre disi birakilir. Ucuncu bir hâl (istendi ama sessizce calismiyor) mumkun
degildir.

Bagimlilik: yok.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

NO_PERSIST_FLAG = "EPICLOCK_NO_PERSIST"


class ConfigError(RuntimeError):
    """Zorunlu yapilandirma eksik veya tutarsiz."""


@dataclass
class ConfigReport:
    persist_enabled: bool
    explicitly_disabled: bool
    missing: List[str] = field(default_factory=list)
    present: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict:
        return {"kalicilik_etkin": self.persist_enabled,
                "acikca_devre_disi": self.explicitly_disabled,
                "eksik": list(self.missing), "mevcut": list(self.present),
                "notlar": list(self.notes)}


def check_config(required: Optional[List[str]] = None,
                 env: Optional[Dict[str, str]] = None,
                 strict: bool = True) -> ConfigReport:
    """Yapilandirmayi denetler. strict=True ise eksiklikte ConfigError yukseltir.

    `EPICLOCK_NO_PERSIST=1` verildiginde kalicilik acikca kapatilmis sayilir ve
    eksik DATABASE_URL hata olusturmaz -- ama rapor bunu acikca bildirir.
    """
    e = os.environ if env is None else env
    required = list(required or ["DATABASE_URL"])
    disabled = str(e.get(NO_PERSIST_FLAG, "")).strip().lower() in ("1", "true", "yes", "evet")

    present = [k for k in required if str(e.get(k, "")).strip()]
    missing = [k for k in required if k not in present]

    rep = ConfigReport(persist_enabled=(not disabled and not missing),
                       explicitly_disabled=disabled,
                       missing=missing, present=present)
    if disabled:
        rep.notes.append(
            f"{NO_PERSIST_FLAG} ayarli: kalicilik katmani bilinerek devre disi. "
            "Bu koşuda uretilen kayitlar diske yazilmayacaktir.")
        return rep
    if missing:
        msg = ("Kalicilik katmani icin zorunlu yapilandirma eksik: "
               + ", ".join(missing)
               + f". Kaliciligi bilerek kapatmak istiyorsaniz {NO_PERSIST_FLAG}=1 "
                 "ayarlayin; aksi hâlde kayitlar sessizce yazilmayacaktir.")
        rep.notes.append(msg)
        if strict:
            raise ConfigError(msg)
        return rep
    rep.notes.append("Yapilandirma eksiksiz; kalicilik katmani etkin.")
    return rep
