# -*- coding: utf-8 -*-
"""
adli_uyari.uyari() dal testleri. Ağ erişimi gerektirmez: değerlendirme
çıktısı elle kurulur, böylece her dal tek başına denetlenir.

Denetlenen şey beyanın üslubu değil, neyin söylenmediğidir:
  - ad ile yapı uyuşmuyorsa hiçbir madde beyanı kurulmamalı,
  - listede bulunmamak "yeni madde" diye yazılmamalı,
  - yalnızca bağlanabilirlik eşleşmesi kesin denetim beyanına çevrilmemeli,
  - birden çok sınıf eşleşince tek sınıf seçilmemeli,
  - aynı cümle yinelenmemeli.
"""
import os
import sys

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
sys.path.insert(0, os.path.join(KOK, "modules"))

import adli_uyari as au                                        # noqa: E402

LISTELER = [
    {"liste": "green", "kaynak": "INCB Green List", "baski": "36th edition, 2025"},
    {"liste": "red", "kaynak": "INCB Red List", "baski": "23rd edition, July 2025"},
]


def temel(**ek):
    d = {
        "numune_kodu": "T-1",
        "rapor_durumu": "Uzman incelemesi gerektiren ön değerlendirme",
        "ad_yapi_capraz_kontrolu": {"durum": "uyumlu"},
        "yapidan_hesaplanan_ozellikler": {"atanmamis_stereomerkez_sayisi": 0},
        "kontrol_statusu": {
            "cas_numaralari": ["1-1-1"],
            "kontrol_ifadeleri": [],
            "elle_kontrol_gerekenler": [],
            "incb": {"eslesmeler": [], "sorgulanan_listeler": LISTELER},
        },
    }
    d.update(ek)
    return d


def main():
    hata = []

    def denetle(ad, kosul, aciklama):
        if not kosul:
            hata.append("%s: %s" % (ad, aciklama))
        print("  %-34s %s" % (ad, "tamam" if kosul else "BASARISIZ"))

    print("1. ad ile yapi uyusmuyor")
    d = temel(ad_yapi_capraz_kontrolu={"durum": "uyumsuz", "aciklama": ""})
    u = au.uyari(d, [{"rule_id": "SYNTHETIC_CANNABINOID"}])
    metin = " ".join(u["beyan"])
    denetle("kanit duzeyi belirsiz", u["kanit_duzeyi"] == au.DUZEY_BELIRSIZ,
            "uyusmazlikta kanit duzeyi belirsiz olmali")
    denetle("sinif beyani kurulmadi", "kannabinoid" not in metin,
            "uyusmazlikta sinif beyani kurulmamali")
    denetle("denetim beyani kurulmadi", "denetim altinda" not in metin.lower()
            and "denetim altında" not in metin,
            "uyusmazlikta denetim beyani kurulmamali")

    print("\n2. listelerde kayit yok")
    u = au.uyari(temel(), [])
    metin = " ".join(u["beyan"])
    denetle("kanit duzeyi: eslesme yok", u["kanit_duzeyi"] == au.DUZEY_YOK, "")
    denetle("'yeni madde' denmedi", "yeni madde" not in metin.lower(),
            "listede bulunmamak yenilik olarak yazilmamali")
    denetle("baskilar adiyla yazildi",
            "36th edition, 2025" in metin and "23rd edition, July 2025" in metin,
            "hangi baskilarda bakildigi yazilmali")
    denetle("yanlis yorumu uyarisi var",
            "denetimsiz olduğunu göstermez" in metin, "")

    print("\n3. yalnizca ayni baglanabilirlik eslesmesi")
    inc = {"eslesmeler": [], "sorgulanan_listeler": LISTELER,
           "baglanabilirlik_eslesmeleri": [
               {"liste": "red", "kaynak": "INCB Red List", "cizelge": "I",
                "baski": "23rd edition, July 2025", "eslesme_yolu": "ayni_baglanabilirlik"},
               {"liste": "red", "kaynak": "INCB Red List", "cizelge": "I",
                "baski": "23rd edition, July 2025", "eslesme_yolu": "ayni_baglanabilirlik"}]}
    d = temel()
    d["kontrol_statusu"]["incb"] = inc
    u = au.uyari(d, [])
    metin = " ".join(u["beyan"])
    denetle("kanit duzeyi: yakin", u["kanit_duzeyi"] == au.DUZEY_YAKIN, "")
    denetle("kesin denetim beyani yok",
            "denetim altındadır" not in metin,
            "baglanabilirlik eslesmesi kesin beyana cevrilmemeli")
    denetle("hukuki belirleme ayrildi",
            "hukuki bir belirlemedir" in metin, "")
    denetle("ayni cumle yinelenmedi",
            len(u["beyan"]) == len(set(u["beyan"])), "")
    denetle("referans standart onerisi var",
            any("referans standard" in o for o in u["oneriler"]), "")

    print("\n4. birden cok sinif eslesmesi")
    u = au.uyari(temel(), [{"rule_id": "SYNTHETIC_CANNABINOID"},
                           {"rule_id": "TRYPTAMINE"}])
    metin = " ".join(u["beyan"])
    denetle("tek sinif secilmedi",
            "tek başına belirleyici değildir" in metin, "")
    denetle("sinif kodu okunur yazildi",
            "sentetik kannabinoid" in metin and "SYNTHETIC" not in metin, "")

    print("\n5. atanmamis stereomerkez")
    d = temel(yapidan_hesaplanan_ozellikler={"atanmamis_stereomerkez_sayisi": 2})
    u = au.uyari(d, [])
    denetle("stereokimya cekincesi onerilerde",
            any("stereomerkez" in o for o in u["oneriler"]), "")

    print("\n6. tam eslesme, ad uzerinden")
    d = temel()
    d["kontrol_statusu"]["incb"] = {
        "eslesmeler": [{"liste": "green", "kaynak": "INCB Green List",
                        "cizelge": "IV", "baski": "36th edition, 2025",
                        "sozlesme": "1971 Convention", "eslesme_yolu": "ad"}],
        "sorgulanan_listeler": LISTELER}
    u = au.uyari(d, [{"rule_id": "BENZODIAZEPINE"}])
    denetle("kanit duzeyi: tam", u["kanit_duzeyi"] == au.DUZEY_TAM, "")
    denetle("ad eslemesi cekincesi var",
            any("ad eşlemesi" in c for c in u["cekinceler"]),
            "ad uzerinden eslesme zayifligi bildirilmeli")

    print()
    if hata:
        print("BASARISIZ:")
        for h in hata:
            print("  -", h)
        return 1
    print("tum dallar gecti")
    return 0


if __name__ == "__main__":
    sys.exit(main())
