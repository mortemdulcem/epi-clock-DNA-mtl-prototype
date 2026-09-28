# -*- coding: utf-8 -*-
"""platform_hardening paketinin sinamalari.

Her sinama, karsilik geldigi muhendislik bulgusunu (B-xx) adiyla anar.
Calistirma:  python -m pytest tests/test_platform_hardening.py -v
             python tests/test_platform_hardening.py        (pytest olmadan)
"""
import json, os, subprocess, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from platform_hardening import (config_guard as CG, identity_vault as IV,
                                source_policy as SP, http_client as HC,
                                safe_ledger as SL)

KEY = (b"k" * 40)


# ---------------- B-05: eszamanli yazma ----------------
_WORKER = """import os, sys
sys.path.insert(0, sys.argv[4])
from platform_hardening.safe_ledger import append_record
for i in range(int(sys.argv[2])):
    append_record(sys.argv[1], {"worker": sys.argv[3], "seq": i})
"""


def test_b05_concurrent_append_loses_nothing():
    """8 surec x 25 kayit: tek kayit kaybi olmamali, zincir tutarli kalmali."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "ledger.json")
        w = os.path.join(d, "w.py")
        open(w, "w", encoding="utf8").write(_WORKER)
        ps = [subprocess.Popen([sys.executable, w, path, "25", f"w{k}", root])
              for k in range(8)]
        for p in ps:
            assert p.wait(timeout=180) == 0
        recs = json.load(open(path, encoding="utf8"))
        assert len(recs) == 200, f"kayit kaybi: {len(recs)}/200"
        rep = SL.verify_chain(path)
        assert rep.ok and rep.length == 200


def test_b05_tampering_is_detected():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "l.json")
        for i in range(10):
            SL.append_record(path, {"seq": i})
        recs = json.load(open(path, encoding="utf8"))
        recs[4]["payload"]["seq"] = 999
        json.dump(recs, open(path, "w", encoding="utf8"))
        rep = SL.verify_chain(path)
        assert not rep.ok and rep.first_break == 4


def test_b05_dead_lock_is_reclaimed_immediately():
    """Sahibi olmus kilit, stale_after beklenmeden geri alinmali."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "l.json")
        json.dump({"pid": 999999, "ts": time.time()},
                  open(path + ".lock", "w", encoding="utf8"))
        t0 = time.time()
        SL.append_record(path, {"op": "x"}, timeout=10)
        assert time.time() - t0 < 5


# ---------------- B-01: fail-fast yapilandirma ----------------
def test_b01_missing_config_raises():
    try:
        CG.check_config(env={})
    except CG.ConfigError:
        return
    raise AssertionError("eksik DATABASE_URL sessiz gecti")


def test_b01_explicit_opt_out_is_allowed_and_reported():
    r = CG.check_config(env={"EPICLOCK_NO_PERSIST": "1"})
    assert r.explicitly_disabled and not r.persist_enabled and r.notes


# ---------------- B-03: takma adlandirma ----------------
def test_b03_identity_fields_are_replaced_and_stable():
    rec = {"patient_id": "P-1", "first_name": "Ayse", "last_name": "Yilmaz",
           "date_of_birth": "1988-04-02", "analysis_date": "2026-09-28"}
    vr = IV.pseudonymise_record(rec, key=KEY)
    assert set(vr.replaced) == {"first_name", "last_name", "date_of_birth"}
    assert set(vr.untouched) == {"patient_id", "analysis_date"}
    assert "Ayse" not in json.dumps(vr.as_dict())
    assert IV.pseudonymise("Ayse", "first_name", key=KEY) == \
           IV.pseudonymise("  AYSE ", "first_name", key=KEY)
    assert IV.pseudonymise("Ayse", "first_name", key=KEY) != \
           IV.pseudonymise("Ayse", "last_name", key=KEY)


def test_b03_short_or_missing_key_refused():
    for k in (b"kisa", None):
        try:
            IV.pseudonymise("x", "f", key=k)
        except IV.VaultError:
            continue
        if k is None and os.environ.get(IV.KEY_ENV):
            continue
        raise AssertionError(f"zayif anahtar kabul edildi: {k!r}")


# ---------------- B-07 / B-08: kaynak politikasi ----------------
def test_b07_license_source_is_gated():
    try:
        SP.assert_allowed("https://api.drugbank.com/v1/drugs", env={})
    except SP.LicenseRequired as e:
        assert "pharmgkb" in str(e).lower()
        return
    raise AssertionError("lisansli uc nokta acik gecti")


def test_b07_license_attestation_opens_the_gate():
    s = SP.assert_allowed("https://api.drugbank.com/v1/drugs",
                          env={"EPICLOCK_DRUGBANK_LICENSE": "1"})
    assert s.status == SP.LICENSE


def test_b08_application_only_source_is_marked():
    try:
        SP.assert_allowed("https://www.ukbiobank.ac.uk/data", env={})
    except SP.AccessByApplication:
        return
    raise AssertionError("basvuru gerektiren kaynak acik gecti")


def test_open_sources_pass():
    for u in ("https://api.pharmgkb.org/v1", "https://eutils.ncbi.nlm.nih.gov/x",
              "https://pubchem.ncbi.nlm.nih.gov/rest/pug"):
        assert SP.assert_allowed(u, env={}).status == SP.OPEN


# ---------------- B-06: onbellek yaslanmasi ----------------
def test_b06_fresh_cache_reads_and_stale_refuses():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "c.json")
        HC.cache_write(p, {"cids": [1, 2]}, source="pubchem")
        assert HC.cache_read(p, ttl=3600) == {"cids": [1, 2]}
        rec = json.load(open(p, encoding="utf8"))
        rec["fetched_at"] -= 60 * 86400
        json.dump(rec, open(p, "w", encoding="utf8"))
        try:
            HC.cache_read(p, ttl=30 * 86400)
        except HC.StaleCache:
            assert HC.cache_read(p, ttl=30 * 86400, allow_stale=True) == {"cids": [1, 2]}
            return
        raise AssertionError("bayat onbellek sessizce kullanildi")


def test_b06_cache_without_timestamp_is_refused():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "c.json")
        json.dump({"payload": {"x": 1}}, open(p, "w", encoding="utf8"))
        try:
            HC.cache_read(p)
        except HC.StaleCache:
            return
        raise AssertionError("yasi bilinmeyen kayit kabul edildi")


# ---------------- B-04 / B-09: istemci sozlesmesi ----------------
def test_b04_only_idempotent_methods_retry():
    assert HC.IDEMPOTENT == ("GET", "HEAD")
    assert 429 in HC.RETRY_STATUS and 500 in HC.RETRY_STATUS


def test_b09_client_respects_source_policy_before_network():
    try:
        HC.request_json("https://api.drugbank.com/v1/drugs", env={})
    except SP.LicenseRequired:
        return
    raise AssertionError("istemci politikayi atladi")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    ok = 0
    for f in fns:
        try:
            f(); ok += 1; print(f"  PASS  {f.__name__}")
        except Exception as e:
            print(f"  FAIL  {f.__name__}: {type(e).__name__}: {e}")
    print(f"\n{ok}/{len(fns)} sinama gecti")
    sys.exit(0 if ok == len(fns) else 1)
