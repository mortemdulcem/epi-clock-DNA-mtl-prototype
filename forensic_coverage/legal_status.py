# -*- coding: utf-8 -*-
"""
forensic_coverage.legal_status  (KA-09)
=======================================
Varyant basina yasal statu eslemesi. Raporlama yukumlulugunu belirler ve
jenerik/analog mevzuatin hangi yapilari kapsadigini gosterir.

Veri kaynagi: ulusal denetimli madde listeleri ve UNODC/EMCDDA siniflandirma
kayitlari, CSV ile yuklenir. Modul hukuki yorum URETMEZ; yalnizca yuklenen
listeyle eslestirir ve eslesme yoksa "listede bulunamadi" der.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Iterable, List, Optional


class LegalStatus(str, Enum):
    SCHEDULED = "denetimli (ada gore listede)"
    GENERIC_COVERED = "jenerik/analog tanim kapsaminda"
    NOT_LISTED = "listede bulunamadi"
    UNKNOWN = "bilinmiyor"


@dataclass
class LegalRecord:
    identifier: str
    status: LegalStatus
    schedule: str = ""
    jurisdiction: str = ""
    generic_rule: str = ""
    source: str = ""
    effective_date: str = ""

    def as_row(self) -> Dict[str, object]:
        d = self.__dict__.copy(); d["status"] = self.status.value
        d["reporting_obligation"] = self.reporting_obligation
        return d

    @property
    def reporting_obligation(self) -> str:
        if self.status in (LegalStatus.SCHEDULED, LegalStatus.GENERIC_COVERED):
            return "adli rapora denetimli madde olarak yazilir"
        if self.status is LegalStatus.NOT_LISTED:
            return ("denetimli listede degil; bulgu teknik tanimlama olarak "
                    "raporlanir, hukuki nitelendirme yetkili mercie birakilir")
        return "yasal statu dogrulanmali"


class LegalRegistry:
    def __init__(self, records: Optional[Iterable[LegalRecord]] = None):
        self._m: Dict[str, LegalRecord] = {}
        for r in records or []:
            self._m[r.identifier.strip().upper()] = r

    @classmethod
    def from_csv(cls, path: str) -> "LegalRegistry":
        """Sutunlar: identifier, status, schedule, jurisdiction, generic_rule,
        source, effective_date
        status: scheduled | generic_covered | not_listed | unknown
        """
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        m = {"scheduled": LegalStatus.SCHEDULED,
             "generic_covered": LegalStatus.GENERIC_COVERED,
             "not_listed": LegalStatus.NOT_LISTED, "unknown": LegalStatus.UNKNOWN}
        out = cls()
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                rec = LegalRecord(
                    identifier=(row.get("identifier") or "").strip(),
                    status=m.get((row.get("status") or "unknown").strip().lower(),
                                 LegalStatus.UNKNOWN),
                    schedule=(row.get("schedule") or "").strip(),
                    jurisdiction=(row.get("jurisdiction") or "").strip(),
                    generic_rule=(row.get("generic_rule") or "").strip(),
                    source=(row.get("source") or "").strip(),
                    effective_date=(row.get("effective_date") or "").strip())
                out._m[rec.identifier.upper()] = rec
        return out

    def get(self, identifier: str) -> LegalRecord:
        return self._m.get(identifier.strip().upper(),
                           LegalRecord(identifier=identifier, status=LegalStatus.UNKNOWN))

    def report(self, identifiers: Iterable[str]) -> List[Dict[str, object]]:
        return [self.get(i).as_row() for i in identifiers]
