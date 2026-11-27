# -*- coding: utf-8 -*-
"""
Ayrıştırılan her CAS numarasını PubChem'e karşı denetler.

Her kayıt için CAS numarası PubChem'de aranır ve dönen bileşiğin eş anlamlı
adları arasında kaydın kendi adı var mı diye bakılır. Amaç, saklama hanesi
testinin yakalayamadığı hataları yakalamaktır: yanlış ayrıştırılmış ama
geçerli bir başka maddeye denk gelen bir numara saklama hanesini geçer,
ancak adı tutmaz.

Çıktı: incb_cas_audit.csv
"""
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
# Sona ekliyoruz: basa eklenince modules/statistics.py standart
# kutuphanenin statistics modulunu golgeliyor (bkz. conftest.py).
sys.path.append(os.path.join(KOK, "modules"))

import incb_listeleri as il                                    # noqa: E402
import dogal_materyal as dm                                    # noqa: E402

PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound"
BEKLE = 0.22


def _getir(url):
    istek = urllib.request.Request(url, headers={"User-Agent": "epiclock-audit/1.0"})
    with urllib.request.urlopen(istek, timeout=45) as y:
        return json.loads(y.read().decode("utf-8"))


def _sade(s):
    """Ad karşılaştırması için sadeleştirir: harf ve rakam dışını atar."""
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def main():
    kayitlar = [k for k in il.tum_kayitlar() if k.get("cas")]
    print("denetlenecek kayit: %d" % len(kayitlar))
    satirlar = []
    sayac = {"uyumlu": 0, "ad_tutmadi": 0, "cid_yok": 0, "hata": 0}

    for i, k in enumerate(kayitlar, 1):
        cas = k["cas"]
        adaylar = [k.get("ad"), k.get("inn"), k.get("diger_adlar")]
        # çoklu adlar virgül ya da noktalı virgülle ayrılmış olabilir
        parcali = []
        for a in adaylar:
            if a:
                parcali.extend(re.split(r"[;,/]\s*", a))
        sade_adlar = {_sade(a) for a in parcali if _sade(a)}

        # Bitkisel materyal ve bildirim kategorilerinde PubChem'de bileşik
        # karşılığı bulunmaması beklenir: kayıt tek yapıya karşılık gelmez.
        if not dm.yapisal_eslesme_beklenir_mi(k.get("ids_kodu", ""),
                                              k.get("kimyasal_ad", "")):
            satirlar.append({
                "liste": k["liste"], "ids_kodu": k.get("ids_kodu", ""),
                "ad": k.get("ad", ""), "cizelge": k.get("cizelge", ""),
                "cas": cas, "pubchem_cid": "",
                "durum": "yapisal_eslesme_beklenmez",
                "pubchem_adlari": dm.kayit_turu(k.get("ids_kodu", ""),
                                                k.get("kimyasal_ad", "")) or "",
            })
            sayac["yapisal_eslesme_beklenmez"] = sayac.get(
                "yapisal_eslesme_beklenmez", 0) + 1
            continue

        cid, durum, pubchem_ad = "", "", ""
        try:
            d = _getir("%s/name/%s/cids/JSON" % (PUBCHEM, urllib.parse.quote(cas)))
            cidler = d.get("IdentifierList", {}).get("CID", [])
            if not cidler:
                durum, sayac["cid_yok"] = "cid_yok", sayac["cid_yok"] + 1
            else:
                cid = cidler[0]
                time.sleep(BEKLE)
                s = _getir("%s/cid/%d/synonyms/JSON" % (PUBCHEM, cid))
                syn = (s.get("InformationList", {}).get("Information") or [{}])[0] \
                    .get("Synonym", [])
                sade_syn = {_sade(x) for x in syn}
                # kaydın adı eş anlamlılar arasında geçiyor mu
                if sade_adlar & sade_syn:
                    durum, sayac["uyumlu"] = "uyumlu", sayac["uyumlu"] + 1
                else:
                    # kısmi içerme de kabul: liste adı kısaltılmış olabilir
                    kismi = any(a and any(a in x or x in a for x in sade_syn if x)
                                for a in sade_adlar)
                    if kismi:
                        durum, sayac["uyumlu"] = "uyumlu_kismi", sayac["uyumlu"] + 1
                    else:
                        durum = "ad_tutmadi"
                        sayac["ad_tutmadi"] += 1
                    pubchem_ad = "; ".join(syn[:3])
        except urllib.error.HTTPError as e:
            durum = "cid_yok" if e.code == 404 else "hata_%d" % e.code
            sayac["cid_yok" if e.code == 404 else "hata"] += 1
        except Exception as e:
            durum, sayac["hata"] = "hata: %s" % e, sayac["hata"] + 1

        satirlar.append({
            "liste": k["liste"], "ids_kodu": k.get("ids_kodu", ""),
            "ad": k.get("ad", ""), "cizelge": k.get("cizelge", ""),
            "cas": cas, "pubchem_cid": cid, "durum": durum,
            "pubchem_adlari": pubchem_ad,
        })
        time.sleep(BEKLE)
        if i % 50 == 0:
            print("  %d/%d" % (i, len(kayitlar)))

    yol = os.path.join(BURASI, "incb_cas_audit.csv")
    with open(yol, "w", newline="", encoding="utf-8") as f:
        y = csv.DictWriter(f, fieldnames=list(satirlar[0].keys()))
        y.writeheader()
        y.writerows(satirlar)

    print("\nsonuc:", json.dumps(sayac, ensure_ascii=False))
    print("yazildi:", yol)
    tutmayan = [s for s in satirlar if s["durum"] == "ad_tutmadi"]
    if tutmayan:
        print("\nadi tutmayan kayitlar (%d):" % len(tutmayan))
        for s in tutmayan:
            print("  %-7s %-9s %-28s %-14s cid=%s" % (
                s["liste"], s["ids_kodu"], s["ad"][:28], s["cas"], s["pubchem_cid"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
