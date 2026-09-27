# -*- coding: utf-8 -*-
"""
forensic_coverage.crm_registry  (KA-01)
=======================================
Sertifikali referans madde (CRM) bulunabilirlik kaydi.

Neden en yuksek oncelikli: dogrulayici analizin hukuki gecerliligi CRM'e
baglidir. CRM'i olmayan bir varyant, HRMS ile dogru kutle ve parcalanma
uzerinden ISARETLENEBILIR ancak en iyi durumda "olasi tanimlama" olarak
raporlanabilir; kesin tanimlama icin standart gerekir. Bu modul, hangi
varyantlar icin standart SATIN ALINMASI gerektigini belirler -- yani panel
kapsamini genisletmek icin alinacak eylem listesini uretir.

Tasarim: cevrimdisi calisir. Kayit, kurumunuzun kendi envanteri ve uretici
katalog dokumleri ile beslenir (CSV). Ag erisimi gerektirmez.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List, Optional


class CRMStatus(str, Enum):
    IN_HOUSE = "kurum envanterinde"
    PURCHASABLE = "satin alinabilir"
    NOT_AVAILABLE = "standart yok"
    UNKNOWN = "bilinmiyor"


class ConfirmationLevel(str, Enum):
    CONFIRMED = "kesin tanimlama yapilabilir"
    PRESUMPTIVE = "olasi tanimlama (dogrulama standardi gerekli)"
    SCREENING_ONLY = "yalnizca tarama isareti"


@dataclass
class CRMRecord:
    identifier: str                 # varyant kimligi veya bilesik adi
    formula: str = ""
    status: CRMStatus = CRMStatus.UNKNOWN
    supplier: str = ""
    catalog_no: str = ""
    lot_expiry: str = ""
    note: str = ""

    @property
    def confirmation(self) -> ConfirmationLevel:
        if self.status is CRMStatus.IN_HOUSE:
            return ConfirmationLevel.CONFIRMED
        if self.status is CRMStatus.PURCHASABLE:
            return ConfirmationLevel.PRESUMPTIVE
        return ConfirmationLevel.SCREENING_ONLY

    @property
    def action(self) -> str:
        """Panel kapsamini genisletmek icin gereken eylem."""
        return {
            CRMStatus.IN_HOUSE: "eylem gerekmiyor",
            CRMStatus.PURCHASABLE: f"standart satin al ({self.supplier} {self.catalog_no})".strip(),
            CRMStatus.NOT_AVAILABLE: "sentez/ismarlama standart veya HRMS kitaplik kaydi ile ilerle",
            CRMStatus.UNKNOWN: "uretici kataloglarinda arastir",
        }[self.status]

    def as_row(self) -> Dict[str, object]:
        return {"identifier": self.identifier, "formula": self.formula,
                "status": self.status.value, "supplier": self.supplier,
                "catalog_no": self.catalog_no, "lot_expiry": self.lot_expiry,
                "confirmation": self.confirmation.value, "action": self.action,
                "note": self.note}


class CRMRegistry:
    """CRM kaydi. CSV'den yuklenir, sorgulanir, eksik listesi uretir."""

    def __init__(self, records: Optional[Iterable[CRMRecord]] = None):
        self._by_id: Dict[str, CRMRecord] = {}
        for r in records or []:
            self.add(r)

    def add(self, rec: CRMRecord) -> None:
        self._by_id[rec.identifier.strip().upper()] = rec

    def get(self, identifier: str) -> CRMRecord:
        key = identifier.strip().upper()
        return self._by_id.get(key, CRMRecord(identifier=identifier,
                                              status=CRMStatus.UNKNOWN))

    def __len__(self) -> int:
        return len(self._by_id)

    @classmethod
    def from_csv(cls, path: str) -> "CRMRegistry":
        """Sutunlar: identifier, formula, status, supplier, catalog_no, lot_expiry, note
        status degerleri: in_house | purchasable | not_available | unknown
        """
        m = {"in_house": CRMStatus.IN_HOUSE, "purchasable": CRMStatus.PURCHASABLE,
             "not_available": CRMStatus.NOT_AVAILABLE, "unknown": CRMStatus.UNKNOWN}
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        out = cls()
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                out.add(CRMRecord(
                    identifier=(row.get("identifier") or "").strip(),
                    formula=(row.get("formula") or "").strip(),
                    status=m.get((row.get("status") or "unknown").strip().lower(),
                                 CRMStatus.UNKNOWN),
                    supplier=(row.get("supplier") or "").strip(),
                    catalog_no=(row.get("catalog_no") or "").strip(),
                    lot_expiry=(row.get("lot_expiry") or "").strip(),
                    note=(row.get("note") or "").strip()))
        return out

    def procurement_list(self, identifiers: Iterable[str]) -> List[Dict[str, object]]:
        """Verilen varyantlar icin SATIN ALINACAKLAR listesi.

        Cikti, kapsam genisletme eylem planidir: hangi standardin alinmasi,
        hangisinin ismarlama sentezlenmesi gerektigini siralar.
        """
        order = {CRMStatus.PURCHASABLE: 0, CRMStatus.UNKNOWN: 1,
                 CRMStatus.NOT_AVAILABLE: 2, CRMStatus.IN_HOUSE: 3}
        recs = [self.get(i) for i in identifiers]
        recs.sort(key=lambda r: order[r.status])
        return [r.as_row() for r in recs if r.status is not CRMStatus.IN_HOUSE]

    def coverage_summary(self, identifiers: Iterable[str]) -> Dict[str, int]:
        ids = list(identifiers)
        c = {s.value: 0 for s in CRMStatus}
        for i in ids:
            c[self.get(i).status.value] += 1
        c["toplam"] = len(ids)
        return c
