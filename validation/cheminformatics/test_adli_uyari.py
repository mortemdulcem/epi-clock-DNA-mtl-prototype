# -*- coding: utf-8 -*-
"""
adli_uyari.uyari() dal testleri. Ağ erişimi gerektirmez: değerlendirme
çıktısı elle kurulur, böylece her dal tek başına denetlenir.

Denetlenen şey beyanın üslubu değil, neyin söylenmediğidir:
  - ad ile yapı uyuşmuyorsa hiçbir madde beyanı kurulmamalı,
  - listede bulunmamak "yeni madde" diye yazılmamalı,
  - yalnızca bağlanabilirlik eşleşmesi kesin denetim beyanına çevrilmemeli,
  - birden çok sınıf eşleşince tek sınıf seçilmemeli,
  - aynı cümle yinelenmemeli,
  - kimlik beyanı yalnızca analitik koşullar kayda geçtiğinde kurulmalı,
  - yenilik beyanı yalnızca bildirim veritabanları ve literatür de
    sorgulanmış ve negatif olduğunda kurulmalı,
  - zaten uygulanmış bir yöntem yeniden önerilmemeli.
"""
import os
import sys

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
# Sona ekliyoruz: basa eklenince modules/statistics.py standart
# kutuphanenin statistics modulunu golgeliyor (bkz. conftest.py).
sys.path.append(os.path.join(KOK, "modules"))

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

    TAM_ANALITIK = {
        "yontemler": ["GC-MS", "LC-HRMS", "NMR"],
        "referans_standart": "sertifika 2026-114",
        "spektral_eslesme": "alıkonma zamanı ve tam kütle spektrumu uyumlu",
        "ewa_kontrolu": "negatif", "euda_kontrolu": "negatif",
        "literatur_taramasi": "negatif",
    }

    print("\n7. analitik kanit tam: kimlik beyani kurulur")
    d = temel(referans_madde="JWH-018")
    u = au.uyari(d, [], TAM_ANALITIK)
    metin = " ".join(u["beyan"])
    denetle("tespit edilmistir yazildi", "tespit edilmiştir" in metin, "")
    denetle("kimlik duzeyi analitik",
            u["kimlik_duzeyi"].startswith("analitik"), "")
    denetle("yontemler beyanda", "GC-MS" in metin, "")

    print("\n8. dis kaynaklar negatif: yenilik beyani kurulur")
    denetle("yeni psikoaktif madde yazildi",
            "yeni bir psikoaktif madde" in metin, "")
    denetle("yenilik kapsamla sinirlandi",
            "ilk kez üretildiğini göstermez" in metin,
            "yenilik nitelemesi kapsamla sinirlandirilmali")
    denetle("EWA/EUDA bildirim onerisi var",
            any("erken uyarı sistem" in o for o in u["oneriler"]), "")

    print("\n9. eksik analitik kanit: kimlik beyani kurulmaz")
    eksik = dict(TAM_ANALITIK)
    eksik.pop("referans_standart")
    u2 = au.uyari(temel(referans_madde="JWH-018"), [], eksik)
    metin2 = " ".join(u2["beyan"])
    denetle("tespit edilmistir yazilmadi", "tespit edilmiştir" not in metin2, "")
    denetle("eksik kosul onerilerde",
            any("referans standart" in o for o in u2["oneriler"]), "")
    denetle("yenilik yine kuruldu",
            "yeni bir psikoaktif madde" in metin2,
            "yenilik kimlik kosullarindan bagimsiz olmali")

    print("\n10. dis kaynaklardan biri sorgulanmamis: yenilik kurulmaz")
    y = dict(TAM_ANALITIK)
    y["literatur_taramasi"] = "yapılmadı"
    u3 = au.uyari(temel(referans_madde="JWH-018"), [], y)
    metin3 = " ".join(u3["beyan"])
    denetle("yenilik beyani yok", "yeni bir psikoaktif madde" not in metin3, "")
    denetle("eksik sorgu onerilerde",
            any("literatür" in o for o in u3["oneriler"]), "")

    print("\n11. ad-yapi uyusmazligi analitik kanitla da kirilmaz")
    d = temel(ad_yapi_capraz_kontrolu={"durum": "uyumsuz", "aciklama": ""},
              referans_madde="JWH-018")
    u4 = au.uyari(d, [], TAM_ANALITIK)
    denetle("kimlik beyani bastirildi",
            "tespit edilmiştir" not in " ".join(u4["beyan"]),
            "uyusmazlikta analitik kanit kimlik beyani kurmamali")

    print("\n12a. ad dogrulanmamissa kimlik beyani kurulmaz")
    for durum in ("kapsam dışı", "bilinmiyor", ""):
        d = temel(ad_yapi_capraz_kontrolu={"durum": durum},
                  referans_madde="Morfin")
        uu = au.uyari(d, [], TAM_ANALITIK)
        denetle("durum=%-12r kimlik beyani yok" % (durum or "-"),
                "tespit edilmiştir" not in " ".join(uu["beyan"]),
                "ad yapiyla karsilastirilmadan madde adiyla anilmamali")

    print("\n12b. UYUMSUZ buyuk harfle de kisa devre yapar")
    d = temel(ad_yapi_capraz_kontrolu={"durum": "UYUMSUZ", "aciklama": ""},
              referans_madde="Morfin")
    uu = au.uyari(d, [{"rule_id": "SYNTHETIC_CANNABINOID"}], TAM_ANALITIK)
    denetle("kanit duzeyi belirsiz", uu["kanit_duzeyi"] == au.DUZEY_BELIRSIZ,
            "degerlendirme modulu bu alani buyuk harfle donduruyor")
    denetle("sinif beyani bastirildi",
            "kannabinoid" not in " ".join(uu["beyan"]),
            "uyusmazlikta sinif beyani kurulmamali")

    print("\n12. uygulanmis yontem yeniden onerilmez")
    denetle("NMR tekrar onerilmedi",
            not any(o.startswith("Tam yapı aydınlatması") for o in u["oneriler"]),
            "NMR ve HRMS uygulanmisken yeniden onerilmemeli")

    print()
    if hata:
        print("BASARISIZ:")
        for h in hata:
            print("  -", h)
        return 1
    print("tum dallar gecti")
    return 0


def test_hepsi_gecti():
    """pytest girisi. Bu paket ag erisimi gerektirmez."""
    assert main() == 0, "denetimler basarisiz"


if __name__ == "__main__":
    sys.exit(main())
