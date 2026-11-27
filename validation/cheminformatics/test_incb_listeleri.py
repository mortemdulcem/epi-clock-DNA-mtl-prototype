# -*- coding: utf-8 -*-
"""
INCB liste ayrıştırıcılarının doğrulaması. Ağ erişimi gerektirmez: yalnızca
depodaki PDF'ler üzerinden çalışır.

Denetlenenler:
  1. Kayıt sayıları ve çizelge dağılımları, ayrıştırıcıların doğrulandığı
     baskılarla aynı mı.
  2. Her CAS numarasının saklama hanesi geçerli mi. Bu bağımsız bir
     denetimdir: yanlış ayrıştırılmış ya da dipnot rakamı yapışmış bir
     numara saklama hanesinde yakalanır.
  3. Bilinen maddeler doğru listede ve doğru çizelgede bulunuyor mu.
  4. Denetim altında olmayan maddeler eşleşme üretmiyor mu (negatif kontrol).
     Bu, listelerin her şeyi eşleştiren gevşek bir arama yapmadığını gösterir.
"""
import os
import sys

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
# Sona ekliyoruz: basa eklenince modules/statistics.py standart
# kutuphanenin statistics modulunu golgeliyor (bkz. conftest.py).
sys.path.append(os.path.join(KOK, "modules"))

import incb_listeleri as il                                    # noqa: E402

BEKLENEN_DAGILIM = {
    "yellow": {"I": 167, "II": 10, "IV": 18},
    "green": {"I": 33, "II": 65, "III": 9, "IV": 69},
    "red": {"I": 43, "II": 8},
    "new": {"II": 1, "IV": 1},
}

# (CAS, beklenen liste, beklenen çizelge, madde adı)
POZITIF = [
    ("57-27-2", "yellow", "I", "morfin"),
    ("76-57-3", "yellow", "II", "kodein"),      # 1961 Sözleşmesi Çizelge II
    ("209414-07-3", "green", "II", "JWH-018"),
    ("299-42-3", "red", "I", "efedrin"),
    ("67-64-1", "red", "II", "aseton"),
    ("110-89-4", "red", "II", "piperidin"),
]

# Denetim altında olmayan maddeler: eşleşme beklenmez
NEGATIF = [
    ("58-08-2", "kafein"),
    ("50-78-2", "asetilsalisilik asit"),
    ("103-90-2", "parasetamol"),
    ("1912-24-9", "atrazin"),
]


def main():
    hata = []

    # 1. kayıt sayıları ve çizelge dağılımı
    for ad in BEKLENEN_DAGILIM:
        try:
            kayitlar, _ = il.oku(ad)
        except FileNotFoundError as e:
            hata.append("%s: belge yok (%s)" % (ad, e))
            continue
        from collections import Counter
        var = dict(Counter(k.get("cizelge") or "?" for k in kayitlar))
        if var != BEKLENEN_DAGILIM[ad]:
            hata.append("%s: çizelge dağılımı %s, beklenen %s"
                        % (ad, var, BEKLENEN_DAGILIM[ad]))
        bos = sum(1 for k in kayitlar if not (k.get("ad") or "").strip())
        if bos:
            hata.append("%s: %d kayıtta ad boş" % (ad, bos))
        print("%-7s %3d kayit  cizelge=%s" % (ad, len(kayitlar), var))

    # 2. CAS saklama hanesi
    tum = il.tum_kayitlar()
    cas = [k["cas"] for k in tum if k.get("cas")]
    gecersiz = [c for c in cas if not il.cas_gecerli(c)]
    if gecersiz:
        hata.append("saklama hanesi gecersiz CAS: %s" % gecersiz)
    print("\nCAS numarasi: %d, saklama hanesi gecerli: %d"
          % (len(cas), len(cas) - len(gecersiz)))
    dogrulanamayan = [k.get("cas_ham") for k in tum if k.get("cas_ham")]
    if dogrulanamayan:
        print("saklama hanesi dogrulanamadigi icin kullanilmayan ham deger: %d %s"
              % (len(dogrulanamayan), dogrulanamayan))

    # 3. pozitif kontroller
    print("\npozitif kontroller:")
    for c, liste, cizelge, ad in POZITIF:
        bulunan = il.cas_ile(c)
        uygun = [b for b in bulunan
                 if b["liste"] == liste and b.get("cizelge") == cizelge]
        if not uygun:
            hata.append("%s (%s): %s/%s bekleniyordu, bulunan %s"
                        % (ad, c, liste, cizelge,
                           [(b["liste"], b.get("cizelge")) for b in bulunan]))
        print("  %-22s %-12s -> %s" % (ad, c, "tamam" if uygun else "BASARISIZ"))

    # 4. negatif kontroller
    print("\nnegatif kontroller (eslesme beklenmez):")
    for c, ad in NEGATIF:
        bulunan = il.cas_ile(c)
        if bulunan:
            hata.append("%s (%s): eslesme beklenmezdi, bulunan %s"
                        % (ad, c, [(b["liste"], b.get("cizelge")) for b in bulunan]))
        print("  %-22s %-12s -> %s" % (ad, c, "tamam" if not bulunan else "BASARISIZ"))

    # 5. modülün kendi denetimi
    sorunlar = il.dogrula()
    if sorunlar:
        hata.extend("dogrula(): " + s for s in sorunlar)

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
