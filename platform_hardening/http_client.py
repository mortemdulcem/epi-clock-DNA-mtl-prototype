# -*- coding: utf-8 -*-
"""
platform_hardening.http_client  (B-04, B-06, B-09)
==================================================
Ortak HTTP istemcisi: ustel geri cekilme ile yeniden deneme, onbellek yaslanma
politikasi ve yanit sinirinda hafif sema dogrulamasi.

Cozulen uc problem:

B-04 -- 14 modul uzak API cagiriyordu, ancak yeniden deneme/geri cekilme
mantigi yalnizca tek bir dosyada vardi. Gecici bir ag hatasinda ETL akisi tek
istekte kirilir ve kismi veriyle devam etme riski dogar.

B-06 -- data/bulk_downloads/*.json onbellegi elle yenileniyordu; yas esigi
tanimli degildi, dolayisiyla bayat bir PubChem/GWAS yaniti sessizce
kullanilabiliyordu. Bu modul her onbellek kaydina `fetched_at` yazar ve
okurken yas esigini uygular.

B-09 -- yanitlar icin sema dogrulamasi yoktu; kaynak semasi degistiginde hata,
veri isleme sirasinda beklenmedik bir yerde ortaya cikiyordu. `require_fields`
ile yanit sinirinda dogrulama yapilir.

Yalnizca GUVENLI (idempotent) yontemler yeniden denenir. Kaynak politikasi
(source_policy) her cagri oncesi uygulanir.

Bagimlilik: yok.
"""
from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, Optional

from .source_policy import assert_allowed

IDEMPOTENT = ("GET", "HEAD")
RETRY_STATUS = (408, 425, 429, 500, 502, 503, 504)
DEFAULT_TTL = 30 * 24 * 3600.0


class HttpError(RuntimeError):
    """Istek, yeniden denemelere karsin tamamlanamadi."""


class SchemaError(ValueError):
    """Yanit beklenen semayi karsilamiyor."""


class StaleCache(RuntimeError):
    """Onbellek kaydi yas esigini asmis."""


@dataclass
class Attempt:
    n: int
    status: Optional[int]
    error: str
    slept: float


def _sleep_for(i: int, base: float, cap: float, retry_after: Optional[str]) -> float:
    if retry_after:
        try:
            return min(cap, float(retry_after))
        except ValueError:
            pass
    return min(cap, base * (2 ** i)) * (0.5 + random.random() / 2.0)


def request_json(url: str, *, method: str = "GET", headers: Optional[Dict] = None,
                 data: Optional[bytes] = None, retries: int = 4,
                 backoff_base: float = 0.5, backoff_cap: float = 30.0,
                 timeout: float = 30.0, require_fields: Iterable[str] = (),
                 env: Optional[Dict[str, str]] = None) -> Dict:
    """JSON yaniti getirir; gecici hatalarda ustel geri cekilmeyle yeniden dener.

    Yeniden deneme yalnizca idempotent yontemlerde yapilir; POST/PUT/DELETE tek
    denemede kalir, cunku yeniden gonderim yan etkiyi tekrarlar.
    """
    assert_allowed(url, env=env)
    method = method.upper()
    can_retry = method in IDEMPOTENT
    attempts = []
    last = ""
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=dict(headers or {}),
                                         data=data, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf8", "replace")
            obj = json.loads(raw) if raw.strip() else {}
            if require_fields:
                missing = [f for f in require_fields
                           if not (isinstance(obj, dict) and f in obj)]
                if missing:
                    raise SchemaError(
                        f"Yanit beklenen alanlari tasimiyor: {missing}. "
                        "Kaynak semasi degismis olabilir.")
            return obj
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            retryable = can_retry and e.code in RETRY_STATUS
            ra = e.headers.get("Retry-After") if e.headers else None
            if not retryable or i == retries:
                raise HttpError(f"{url} -> {last} ({i+1} deneme)") from e
            s = _sleep_for(i, backoff_base, backoff_cap, ra)
            attempts.append(Attempt(i + 1, e.code, last, s)); time.sleep(s)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = f"{type(e).__name__}: {e}"
            if not can_retry or i == retries:
                raise HttpError(f"{url} -> {last} ({i+1} deneme)") from e
            s = _sleep_for(i, backoff_base, backoff_cap, None)
            attempts.append(Attempt(i + 1, None, last, s)); time.sleep(s)
        except json.JSONDecodeError as e:
            raise SchemaError(f"{url} yaniti JSON degil: {e}") from e
    raise HttpError(f"{url} -> {last}")


def cache_write(path: str, payload: Any, source: str = "") -> Dict:
    """Onbellek kaydini `fetched_at` damgasiyla yazar."""
    rec = {"fetched_at": time.time(), "source": source, "payload": payload}
    d = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f".{os.path.basename(path)}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf8") as fh:
        json.dump(rec, fh, ensure_ascii=False)
    os.replace(tmp, path)
    return rec


def cache_read(path: str, ttl: float = DEFAULT_TTL, allow_stale: bool = False) -> Any:
    """Onbellekten okur; yas esigi asilmissa StaleCache yukseltir.

    `fetched_at` alani bulunmayan eski kayitlar yasi BILINMEYEN sayilir ve
    allow_stale verilmedikce reddedilir -- bayat veriyi sessizce kullanmamak
    icin bilincli bir secim.
    """
    with open(path, "r", encoding="utf8") as fh:
        rec = json.load(fh)
    if not isinstance(rec, dict) or "fetched_at" not in rec:
        if allow_stale:
            return rec
        raise StaleCache(
            f"'{path}' kaydinda fetched_at yok; yasi bilinmiyor. Yenilemeyi "
            "tercih edin veya allow_stale=True ile bilinerek kullanin.")
    age = time.time() - float(rec["fetched_at"])
    if age > ttl and not allow_stale:
        raise StaleCache(
            f"'{path}' onbellegi {age/86400:.1f} gun once alinmis; esik "
            f"{ttl/86400:.1f} gun. Yenileyin veya allow_stale=True verin.")
    return rec.get("payload")


def cache_age_days(path: str) -> Optional[float]:
    try:
        with open(path, "r", encoding="utf8") as fh:
            rec = json.load(fh)
        return (time.time() - float(rec["fetched_at"])) / 86400.0
    except Exception:
        return None
