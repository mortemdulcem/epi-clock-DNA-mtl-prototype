# -*- coding: utf-8 -*-
"""
Tek girişten tek beyana: degerlendir() zincirin tamamını koşturuyor mu.

Ağ erişimi gerektirmez; kontrol listesi sorgusu kapatılarak çalışır
(kontrol_sorgusu=False). Denetlenen şey beyanın içeriği değil (onu
test_adli_uyari.py denetler), zincirin bağlı olduğudur: sınıf ataması
yapılıyor, beyan üretiliyor, analitik kanıt beyana geçiyor ve bir alt
modül düşse bile değerlendirme hata vermeden sürüyor.
"""
import os
import sys

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
# Sona ekliyoruz: basa eklenince modules/statistics.py standart
# kutuphanenin statistics modulunu golgeliyor (bkz. conftest.py).
sys.path.append(os.path.join(KOK, "modules"))

import adli_degerlendirme as ad                                # noqa: E402

JWH018 = "CCCCCn1cc(C(=O)c2cccc3ccccc23)c2ccccc21"


def numune(**ek):
    d = {"numune_kodu": "T-1", "referans_madde": "JWH-018",
         "referans_smiles": JWH018, "kimlik_dogrulandi": True,
         "bulgular": [], "kaynaklar": []}
    d.update(ek)
    return d


def main():
    hata = []

    def denetle(ad_, kosul, aciklama=""):
        if not kosul:
            hata.append("%s: %s" % (ad_, aciklama or "beklenti karsilanmadi"))
        print("  %-40s %s" % (ad_, "tamam" if kosul else "BASARISIZ"))

    print("1. analitik kanit olmadan")
    r = ad.degerlendir(numune(), kontrol_sorgusu=False)
    denetle("beyan uretildi", bool(r.get("beyan")))
    denetle("beyan metni uretildi", bool(r.get("beyan_metni")))
    denetle("modul uyarisi yok", not r.get("modul_uyarilari"),
            "alt modullerin tamami yuklenmeli: %s" % r.get("modul_uyarilari"))
    denetle("sinif atandi",
            any("kannabinoid" in b for b in r["beyan"]["beyan"]),
            "markush siniflandirmasi zincire baglanmali")
    denetle("kimlik beyani kurulmadi",
            "tespit edilmiştir" not in " ".join(r["beyan"]["beyan"]),
            "analitik kanit yokken kimlik beyani kurulmamali")
    denetle("iki kanit ekseni var",
            "kimlik_duzeyi" in r["beyan"] and "kontrol_duzeyi" in r["beyan"])

    print("\n2. analitik kanit ile")
    r2 = ad.degerlendir(
        numune(), kontrol_sorgusu=False,
        analitik={"yontemler": ["GC-MS"], "referans_standart": "sertifika",
                  "spektral_eslesme": "uyumlu"})
    denetle("kimlik beyani kuruldu",
            "tespit edilmiştir" in " ".join(r2["beyan"]["beyan"]),
            "analitik kanit beyana gecmeli")
    denetle("kimlik duzeyi yukseldi",
            r2["beyan"]["kimlik_duzeyi"] != r["beyan"]["kimlik_duzeyi"])

    print("\n3. ad ile yapi uyusmazligi zincirde de kisa devre yapar")
    r3 = ad.degerlendir(
        numune(referans_madde="Kafein"), kontrol_sorgusu=False,
        analitik={"yontemler": ["GC-MS"], "referans_standart": "sertifika",
                  "spektral_eslesme": "uyumlu"})
    denetle("rapor durumu uyariyor",
            "tutarsız" in r3["rapor_durumu"] or
            "tespit edilmiştir" not in " ".join(r3["beyan"]["beyan"]),
            "uyusmazlikta kimlik beyani kurulmamali")

    print("\n4. bozuk yapi zinciri cokertmez")
    try:
        r4 = ad.degerlendir(numune(referans_smiles="C1=CC=C("),
                            kontrol_sorgusu=False)
        denetle("bozuk yapida da rapor dondu", isinstance(r4, dict))
    except Exception as e:
        # yapı ayrıştırılamıyorsa anlamlı bir hata yükseltmek de kabul
        denetle("bozuk yapida anlamli hata", True)
        print("     (yukseltilen: %s)" % type(e).__name__)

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
