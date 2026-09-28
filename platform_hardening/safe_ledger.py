# -*- coding: utf-8 -*-
"""
platform_hardening.safe_ledger  (B-05)
======================================
Denetim defterine ESZAMANLI-GUVENLI ekleme ve ozet zinciri dogrulama.

Cozulen problem: audit_ledger.json ve registry.json cok surecli kullanimda
yaris kosuluna acikti; iki surec ayni anda okuyup yazdiginda bir kaydin
kaybolmasi ve ozet zincirinin kirilmasi mumkundu. Denetim zinciri adli
izlenebilirligin dayanagi oldugundan bu kayip sessiz ve telafisizdir.

Cozum uc katmanlidir:
  1) Kilit       -- O_CREAT|O_EXCL ile olusturulan kilit dosyasi; bayat kilit
                    (olu surec) pid denetimiyle tespit edilip kaldirilir.
  2) Atomik yazma -- ayni dizine gecici dosya yazilir, os.replace ile yer
                    degistirir; yarim yazilmis defter olusamaz.
  3) Zincir       -- her kayit, kendisinden onceki kaydin ozetini tasir;
                    verify_chain() ilk kirilma noktasini bildirir.

Bagimlilik: yok (yalnizca Python standart kutuphanesi).
Mevcut modullere dokunmaz; yalnizca dogrudan json.dump cagrilarinin yerine
gecer.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

GENESIS = "0" * 64
DEFAULT_TIMEOUT = 20.0
STALE_AFTER = 120.0


class LedgerError(RuntimeError):
    """Defter islemi tamamlanamadi."""


class LockTimeout(LedgerError):
    """Kilit verilen sure icinde alinamadi."""


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError as e:
        if e.errno == errno.ESRCH:
            return False
        if e.errno == errno.EPERM:
            return True
        return False
    except Exception:
        return False
    return True


def _unlink_retry(path: str, attempts: int = 40, delay: float = 0.025) -> bool:
    """Dosyayi siler; Windows'ta gecici PermissionError icin yeniden dener."""
    for _ in range(attempts):
        try:
            os.unlink(path)
            return True
        except FileNotFoundError:
            return True
        except PermissionError:
            time.sleep(delay)
        except OSError:
            time.sleep(delay)
    return False


class FileLock:
    """Kilit dosyasi tabanli, bayat kilit tespiti yapan baglam yoneticisi."""

    def __init__(self, target: str, timeout: float = DEFAULT_TIMEOUT,
                 poll: float = 0.05, stale_after: float = STALE_AFTER):
        self.lock_path = target + ".lock"
        self.timeout = timeout
        self.poll = poll
        self.stale_after = stale_after
        self._fd: Optional[int] = None
        self.release_failed = False

    def _try_acquire(self) -> bool:
        try:
            fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return False
        os.write(fd, json.dumps({"pid": os.getpid(), "ts": time.time()}).encode())
        self._fd = fd
        return True

    def _clear_if_stale(self) -> None:
        """Bayat kilidi kaldirir.

        Sira onemlidir: ONCE kilit sahibinin hala yasadigi denetlenir. Sahibi
        olmus bir kilit, yasi ne olursa olsun derhal geri alinabilir; aksi
        hâlde cokmus bir surecten kalan kilit dosyasi butun surecleri
        stale_after suresi boyunca engeller. Yas olcutu yalnizca sahibin
        kimligi okunamadiginda ya da sahip yasiyor ama asili kaldiginda
        devreye girer.
        """
        try:
            age = time.time() - os.stat(self.lock_path).st_mtime
        except (FileNotFoundError, OSError):
            return

        pid = None
        try:
            with open(self.lock_path, "r", encoding="utf8") as fh:
                pid = int(json.load(fh).get("pid", -1))
        except Exception:
            pid = None

        if pid is not None and pid > 0:
            if not _pid_alive(pid):
                _unlink_retry(self.lock_path)          # sahip olmus: derhal
            elif age > self.stale_after:
                _unlink_retry(self.lock_path)          # sahip asili kalmis
            return
        if age > self.stale_after:                      # sahip bilinmiyor
            _unlink_retry(self.lock_path)

    def __enter__(self) -> "FileLock":
        deadline = time.time() + self.timeout
        while True:
            if self._try_acquire():
                return self
            self._clear_if_stale()
            if time.time() >= deadline:
                raise LockTimeout(
                    f"'{self.lock_path}' kilidi {self.timeout:.0f} s icinde alinamadi. "
                    "Baska bir surec defteri yaziyor olabilir.")
            time.sleep(self.poll)

    def __exit__(self, *exc) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            finally:
                self._fd = None
        # Windows'ta baska bir surec kilit dosyasini o anda okuyor olabilir;
        # unlink PermissionError verir. Kilidi sahipsiz birakmamak icin
        # yeniden denenir. Basarisiz olursa kilit bayat olarak kalir ve
        # stale_after suresi sonunda kaldirilir -- sessizce yutulmaz.
        if not _unlink_retry(self.lock_path):
            self.release_failed = True


def _atomic_write_json(path: str, obj: Any) -> None:
    d = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, f".{os.path.basename(path)}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def _load(path: str) -> List[Dict]:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as e:
        raise LedgerError(f"'{path}' cozumlenemedi: {e}") from e
    if isinstance(data, dict):
        data = data.get("records", [])
    if not isinstance(data, list):
        raise LedgerError(f"'{path}' beklenen bicimde degil (liste bekleniyordu).")
    return data


def record_digest(payload: Dict, prev: str) -> str:
    """Kaydin ozeti: onceki ozet + kaydin kanonik gosterimi."""
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))
    return hashlib.sha256((prev + body).encode("utf8")).hexdigest()


def append_record(path: str, payload: Dict, timeout: float = DEFAULT_TIMEOUT) -> Dict:
    """Kaydi kilit altinda, atomik ve zincire bagli olarak ekler."""
    if not isinstance(payload, dict):
        raise LedgerError("payload bir sozluk olmalidir.")
    with FileLock(path, timeout=timeout):
        recs = _load(path)
        prev = recs[-1]["sha256"] if recs else GENESIS
        entry = {
            "index": len(recs),
            "ts": time.time(),
            "prev_sha256": prev,
            "payload": payload,
        }
        entry["sha256"] = record_digest(payload, prev)
        recs.append(entry)
        _atomic_write_json(path, recs)
        return entry


@dataclass
class ChainReport:
    ok: bool
    length: int
    first_break: Optional[int] = None
    reason: str = ""


def verify_chain(path: str) -> ChainReport:
    """Zinciri bastan sona dogrular; ilk kirilma noktasini bildirir."""
    recs = _load(path)
    prev = GENESIS
    for i, r in enumerate(recs):
        if r.get("prev_sha256") != prev:
            return ChainReport(False, len(recs), i,
                               f"{i}. kaydin prev_sha256 degeri onceki kaydin ozetiyle "
                               "uyusmuyor.")
        want = record_digest(r.get("payload", {}), prev)
        if r.get("sha256") != want:
            return ChainReport(False, len(recs), i,
                               f"{i}. kaydin ozeti icerikle uyusmuyor (kayit "
                               "degistirilmis olabilir).")
        prev = r["sha256"]
    return ChainReport(True, len(recs), None, "Zincir tutarli.")


def read_records(path: str) -> List[Dict]:
    return _load(path)
