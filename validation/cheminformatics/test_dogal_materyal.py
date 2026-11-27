# -*- coding: utf-8 -*-
"""
Tek yapıya karşılık gelmeyen kontrol kayıtlarının tanınması. Ağ gerektirmez.

Denetlenen asıl şey, modülün belirteç bulgusunu teşhise çevirmemesidir:
  - tek belirteç materyali göstermeye yetmemeli,
  - profil tamamlandığında bile bitkisel materyalde botanik inceleme
    gerekliliği bildirilmeli,
  - profili tamamlanmış materyal bir kontrol bulgusu sayılmalı ve
    "eşleşme yok" ile yenilik beyanını bastırmalı,
  - bildirim kategorileri teşhis hedefi olarak sunulmamalı.
"""
import os
import sys

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
# Sona ekliyoruz: basa eklenince modules/statistics.py standart
# kutuphanenin statistics modulunu golgeliyor (bkz. conftest.py).
sys.path.append(os.path.join(KOK, "modules"))

import adli_uyari as au                                        # noqa: E402
import dogal_materyal as dm                                    # noqa: E402
import incb_listeleri as il                                    # noqa: E402

AFYON_PROFILI = ["57-27-2", "76-57-3", "115-37-7", "58-74-2", "128-62-1"]
KENEVIR_PROFILI = ["1972-08-3", "13956-29-1"]
LISTELER = [{"liste": "yellow", "kaynak": "INCB Yellow List",
             "baski": "65th edition, July 2026"}]


def kur(cas):
    return {
        "numune_kodu": "T-1", "referans_madde": "numune",
        "rapor_durumu": "ön değerlendirme",
        "ad_yapi_capraz_kontrolu": {"durum": "bilinmiyor"},
        "yapidan_hesaplanan_ozellikler": {"atanmamis_stereomerkez_sayisi": 0},
        "kontrol_statusu": {
            "cas_numaralari": cas, "kontrol_ifadeleri": [],
            "elle_kontrol_gerekenler": [],
            "incb": {"eslesmeler": [], "sorgulanan_listeler": LISTELER},
            "dogal_materyal_isaretleri": dm.belirtec_ile(cas)},
    }


def main():
    hata = []

    def denetle(ad, kosul, aciklama=""):
        if not kosul:
            hata.append("%s: %s" % (ad, aciklama or "beklenti karsilanmadi"))
        print("  %-38s %s" % (ad, "tamam" if kosul else "BASARISIZ"))

    print("1. belirtec CAS numaralari")
    denetle("saklama hanesi gecerli",
            all(il.cas_gecerli(c) for c in dm.BELIRTEC),
            "belirtec CAS numaralari dogrulanabilir olmali")
    denetle("her belirtecin CID'si var",
            all(b.get("cid") for b in dm.BELIRTEC.values()))

    print("\n2. kayit turu siniflandirmasi")
    denetle("kenevir yapisal eslesme beklemez",
            not dm.yapisal_eslesme_beklenir_mi("NC001"))
    denetle("afyon yapisal eslesme beklemez",
            not dm.yapisal_eslesme_beklenir_mi("NO001"))
    denetle("CPS derecesi bildirim kategorisi",
            dm.kayit_turu("NC032", "Gross weight of concentrate")
            == dm.TUR_BILDIRIM)
    denetle("NX toplami bildirim kategorisi",
            dm.kayit_turu("NX010", "Total anhydrous morphine alkaloid")
            == dm.TUR_BILDIRIM)
    denetle("morfin siradan madde",
            dm.yapisal_eslesme_beklenir_mi("NM009", "morphine"),
            "tek yapili madde yapisal eslesme beklemeli")
    denetle("tur sabiti iki modulde ayni",
            dm.TUR_BITKISEL == au.TUR_BITKISEL,
            "adli_uyari sabiti yinelediginden ayrisma testle tutulmali")
    denetle("bildirim kategorisi materyal kaydi degil",
            "NC032" not in dm.MATERYAL and "NX010" not in dm.MATERYAL,
            "bildirim kategorileri teshis hedefi olarak sunulmamali")

    print("\n3. tek belirtec materyali gostermez")
    tek = dm.belirtec_ile(["57-27-2"])
    denetle("afyon isaret edildi", any(m["ids_kodu"] == "NO001" for m in tek))
    denetle("profil tamamlanmadi", all(not m["profil_tam"] for m in tek),
            "tek belirtecle profil tam sayilmamali")

    print("\n4. tam profil")
    tam = dm.belirtec_ile(AFYON_PROFILI)
    afyon = [m for m in tam if m["ids_kodu"] == "NO001"][0]
    denetle("afyon profili tam", afyon["profil_tam"])
    denetle("bulunan belirtec sayisi 5", afyon["bulunan_belirtec_sayisi"] == 5)
    denetle("ayirici degerlendirme var", bool(afyon["ayirici_degerlendirme"]))

    print("\n5. beyan: tam profil, botanik inceleme yok")
    u = au.uyari(kur(AFYON_PROFILI), [], {"yontemler": ["GC-MS"]})
    metin = " ".join(u["beyan"])
    denetle("kontrol duzeyi materyal",
            u["kontrol_duzeyi"] == au.DUZEY_MATERYAL)
    denetle("denetim altinda beyani kuruldu", "denetim altındadır" in metin)
    denetle("eslesme yok beyani bastirildi",
            "kayıtlı değildir" not in metin,
            "materyal eslesmesi varken eslesme yok denmemeli")
    denetle("yenilik beyani bastirildi",
            "yeni bir psikoaktif madde" not in metin,
            "afyon yeni madde olarak nitelenmemeli")
    denetle("botanik inceleme gerekliligi bildirildi",
            "botanik incelemeye dayandığı" in metin)
    denetle("gereken inceleme onerilerde",
            any("botanik" in o for o in u["oneriler"]))

    print("\n6. beyan: tam profil, botanik inceleme var")
    u2 = au.uyari(kur(AFYON_PROFILI), [],
                  {"yontemler": ["GC-MS"], "referans_standart": "std",
                   "spektral_eslesme": "uyumlu",
                   "botanik_inceleme": "pıhtılaşmış süt görünümü"})
    metin2 = " ".join(u2["beyan"])
    denetle("botanik bulguyla uyum beyani",
            "botanik inceleme bulguları" in metin2)
    denetle("ayirici degerlendirme beyanda",
            "Ayırıcı değerlendirme" in metin2)

    print("\n7. kenevir profili")
    u3 = au.uyari(kur(KENEVIR_PROFILI), [], {"yontemler": ["GC-MS"]})
    metin3 = " ".join(u3["beyan"])
    denetle("kenevir kaydi isaret edildi", "Cannabis" in metin3)
    denetle("kontrol duzeyi materyal",
            u3["kontrol_duzeyi"] == au.DUZEY_MATERYAL)

    print("\n8. eksik profil: materyal kontrol bulgusu saymaz")
    u4 = au.uyari(kur(["57-27-2"]), [], {"yontemler": ["GC-MS"]})
    metin4 = " ".join(u4["beyan"])
    denetle("yetmez ifadesi var", "yetmez" in metin4)
    denetle("kontrol duzeyi materyal degil",
            u4["kontrol_duzeyi"] != au.DUZEY_MATERYAL,
            "eksik profil kontrol bulgusu sayilmamali")

    print()
    if hata:
        print("BASARISIZ:")
        for h in hata:
            print("  -", h)
        return 1
    print("tum denetimler gecti")
    return 0


def test_hepsi_gecti():
    """pytest girisi. Bu paket ag erisimi gerektirmez."""
    assert main() == 0, "denetimler basarisiz"


if __name__ == "__main__":
    sys.exit(main())
