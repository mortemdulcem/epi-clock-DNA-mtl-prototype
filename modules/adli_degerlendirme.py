"""
Adli kimyasal ön değerlendirme modülü.

Numune bulgularını JSON'dan okur, kanıt düzeyini belirtir ve doğrulama
gerektiren durumları işaretler. Kanıtlanmamış üretim yolu veya "yeni madde"
sonucu üretmez.

Stereojenik merkez sayısı, bildirilen alandan değil referans yapıdan
hesaplanır (modules/forensic_checks.py). Bildirilen değer yapıdan hesaplanandan
farklıysa bu, kendi başına bir bulgu olarak raporlanır: tek bir rakam hatası
rasemizasyon değerlendirmesini tersine çevirebildiği için, sayının elle
girilmesine güvenilmez. Referans yapı çözülemezse bildirilen değer kullanılır
ve çıktıda bunun doğrulanmadığı belirtilir.
"""
import json
import os
import sys
from pathlib import Path

_BURASI = os.path.dirname(os.path.abspath(__file__))


def _yukle(ad, dosya):
    import importlib.util
    yol = os.path.join(_BURASI, dosya)
    spec = importlib.util.spec_from_file_location(ad, yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


try:
    _fc = _yukle('_fc', 'forensic_checks.py')
    _chem = _yukle('_chem', 'cheminformatics.py')
except Exception:                                    # pragma: no cover
    _fc = _chem = None


def referans_yapiyi_coz(veri):
    """
    Referans maddenin yapısını bulur: önce numunede verilen SMILES, sonra
    referans kümesindeki ad veya görünen ad. Bulunamazsa None döner.
    """
    smi = veri.get('referans_yapi')
    if smi:
        return smi, 'numune dosyasında verilen yapı'
    if _chem is None:
        return None, None
    ad = veri['referans_madde'].strip().lower()
    for anahtar, (yapi, cid, gorunen) in _chem.KNOWN_SUBSTANCE_SMILES.items():
        if ad == anahtar.lower() or ad == gorunen.split(' (')[0].lower():
            return yapi, f'referans kümesi kaydı: {anahtar}'
    return None, None


def stereojenik_merkez_dogrula(veri):
    """
    Stereojenik merkez sayısını yapıdan hesaplar ve bildirilen değerle
    karşılaştırır. Döner: (kullanilacak_sayi, kaynak, tutarsizlik_notu).
    """
    bildirilen = veri['stereojenik_merkez_sayisi']
    yapi, nereden = referans_yapiyi_coz(veri)
    if yapi is None or _fc is None:
        return bildirilen, 'bildirilen değer (yapıdan doğrulanmadı)', None
    try:
        hesaplanan = _fc.stereocentres(yapi)
    except Exception:
        return bildirilen, 'bildirilen değer (yapı okunamadı)', None
    if hesaplanan == bildirilen:
        return hesaplanan, f'yapıdan hesaplandı ({nereden})', None
    return hesaplanan, f'yapıdan hesaplandı ({nereden})', {
        'kategori': 'Girdi tutarsızlığı',
        'durum': 'Bildirilen stereojenik merkez sayısı yapıyla uyuşmuyor',
        'aciklama': (
            f'Numune dosyasında {bildirilen} bildirilmiş, referans yapıdan '
            f'{hesaplanan} hesaplanmıştır. Değerlendirme hesaplanan değerle '
            'yapılmıştır. Madde kimliği ve girdi kontrol edilmelidir.'
        ),
    }


GEREKLI_ALANLAR = {
    "numune_kodu": str,
    "referans_madde": str,
    "stereojenik_merkez_sayisi": int,
    "kimlik_dogrulandi": bool,
    "bulgular": dict,
    "kaynaklar": list,
}

BILINEN_BULGULAR = {
    "izotop_farki",
    "enantiyomer_orani_farki",
    "yapisal_izomer_kaniti",
    "bozunma_kaniti",
    "analitik_artefakt_olasiligi",
    "uretim_kaydiyla_bagimsiz_dogrulama",
}


def veri_dogrula(veri):
    if not isinstance(veri, dict):
        raise ValueError("Dosyanın kök öğesi bir JSON nesnesi olmalıdır.")

    for alan, beklenen_tur in GEREKLI_ALANLAR.items():
        if alan not in veri:
            raise ValueError(f"Zorunlu alan eksik: {alan}")

        if type(veri[alan]) is not beklenen_tur:
            raise ValueError(
                f"{alan} alanının türü {beklenen_tur.__name__} olmalıdır."
            )

    if not veri["numune_kodu"].strip():
        raise ValueError("Numune kodu boş olamaz.")

    if not veri["referans_madde"].strip():
        raise ValueError("Referans madde boş olamaz.")

    if veri["stereojenik_merkez_sayisi"] < 0:
        raise ValueError("Stereojenik merkez sayısı negatif olamaz.")

    for ad, deger in veri["bulgular"].items():
        if ad not in BILINEN_BULGULAR:
            raise ValueError(f"Tanınmayan bulgu alanı: {ad}")
        if type(deger) is not bool:
            raise ValueError(f"{ad} alanı true veya false olmalıdır.")

    for kaynak in veri["kaynaklar"]:
        if not isinstance(kaynak, str):
            raise ValueError("Kaynakların her biri metin olmalıdır.")

    return veri


def bulgu_var(veri, ad):
    return veri["bulgular"].get(ad, False)


def degerlendir(veri):
    sonuclar = []
    uyarilar = []

    merkez, merkez_kaynagi, tutarsizlik = stereojenik_merkez_dogrula(veri)
    if tutarsizlik:
        sonuclar.append(tutarsizlik)
    if 'doğrulanmadı' in merkez_kaynagi or 'okunamadı' in merkez_kaynagi:
        uyarilar.append(
            'Stereojenik merkez sayısı referans yapıdan doğrulanamamıştır; '
            'bildirilen değer kullanılmıştır. Numuneye referans yapı (SMILES) '
            'eklenmesi önerilir.'
        )

    if not veri["kimlik_dogrulandi"]:
        uyarilar.append(
            "Referansla kimlik eşleşmesi doğrulanmamıştır. "
            "Dönüşüm değerlendirmeleri ön bulgu niteliğindedir."
        )

    if bulgu_var(veri, "izotop_farki"):
        sonuclar.append({
            "kategori": "İzotopik farklılık",
            "durum": "Gözlenen fark; neden belirlenemiyor",
            "aciklama": (
                "Bildirilen izotopik fark ayrıca doğrulanmalıdır. "
                "Bu bulgu tek başına üretim yöntemi göstermez."
            ),
        })

    if bulgu_var(veri, "enantiyomer_orani_farki"):
        if merkez == 0:
            sonuclar.append({
                "kategori": "Rasemizasyon iddiası",
                "durum": "Girilen yapısal bilgiyle uyumsuz",
                "aciklama": (
                    "Referans yapıda stereojenik merkez bulunmamaktadır; "
                    "rasemizasyon bu yapı için geçerli bir açıklama değildir. "
                    "Madde kimliği ve stereokimyasal tanım kontrol edilmelidir."
                ),
            })
        else:
            sonuclar.append({
                "kategori": "Stereokimyasal farklılık",
                "durum": "Enantiyomer oranı farkı bildirildi",
                "aciklama": (
                    "Oran farkı rasemizasyonla uyumlu olabilir; ancak "
                    "tek başına rasemizasyonu veya üretim yolunu kanıtlamaz. "
                    "Numune geçmişi ve alternatif açıklamalar incelenmelidir."
                ),
            })

    if bulgu_var(veri, "yapisal_izomer_kaniti"):
        sonuclar.append({
            "kategori": "Yapısal izomerlik",
            "durum": "İzomerlik yönünde bulgu bildirildi",
            "aciklama": (
                "İzomerin kesin kimliği ve referanstan ayrımı, "
                "kullanılan yöntemlerin seçiciliğine göre değerlendirilmelidir."
            ),
        })

    if bulgu_var(veri, "bozunma_kaniti"):
        sonuclar.append({
            "kategori": "Bozunma",
            "durum": "Bozunma yönünde bulgu bildirildi",
            "aciklama": (
                "Saklama, taşıma ve numune hazırlama süreçlerinin "
                "bulguya etkisi araştırılmalıdır."
            ),
        })

    if bulgu_var(veri, "analitik_artefakt_olasiligi"):
        uyarilar.append(
            "Analitik artefakt olasılığı bildirilmiştir. "
            "İlgili sinyal, bağımsız bir madde olarak kaydedilmeden "
            "önce uygun kontrollerle değerlendirilmelidir."
        )

    if bulgu_var(veri, "uretim_kaydiyla_bagimsiz_dogrulama"):
        uretim_kokeni = (
            "Bağımsız üretim kaydı bulunduğu bildirildi. "
            "Kaydın numuneyle bağlantısı ve doğruluğu uzman tarafından "
            "ayrıca incelenmelidir."
        )
    else:
        uretim_kokeni = (
            "Üretim yolu belirlenemiyor. Analitik farklılıklar "
            "tek başına belirli bir üretim yöntemini kanıtlamaz."
        )

    if not sonuclar:
        uyarilar.append(
            "Değerlendirilebilir bir farklılık bildirilmemiştir. "
            "Bu sonuç, numunede farklılık bulunmadığını kanıtlamaz."
        )

    if not veri["kaynaklar"]:
        uyarilar.append(
            "Kaynak sağlanmadı. Literatür taraması yapıldığı veya "
            "maddenin yeni olduğu iddia edilmemelidir."
        )

    uyarilar.append(
        "Bu çıktı karar desteğidir; nihai adli kanaat, yetkili uzmanın "
        "doğrulanmış verilerle yapacağı değerlendirmeye bağlıdır."
    )

    return {
        "numune_kodu": veri["numune_kodu"],
        "referans_madde": veri["referans_madde"],
        "stereojenik_merkez_sayisi": merkez,
        "stereojenik_merkez_kaynagi": merkez_kaynagi,
        "kimlik_durumu": (
            "Doğrulandığı bildirildi"
            if veri["kimlik_dogrulandi"]
            else "Doğrulanmadı"
        ),
        "degerlendirmeler": sonuclar,
        "uretim_kokeni": uretim_kokeni,
        "uyarilar": uyarilar,
        "kaynaklar": veri["kaynaklar"],
    }


def rapor_yazdir(rapor):
    print("\nADLİ KİMYASAL ÖN DEĞERLENDİRME")
    print("=" * 42)
    print("Numune:", rapor["numune_kodu"])
    print("Referans:", rapor["referans_madde"])
    print("Kimlik durumu:", rapor["kimlik_durumu"])
    print("Stereojenik merkez:", rapor["stereojenik_merkez_sayisi"],
          "(%s)" % rapor["stereojenik_merkez_kaynagi"])

    print("\nDEĞERLENDİRMELER")
    for sonuc in rapor["degerlendirmeler"]:
        print(f"\n- {sonuc['kategori']}")
        print("  Durum:", sonuc["durum"])
        print("  Açıklama:", sonuc["aciklama"])

    print("\nÜRETİM KÖKENİ")
    print(rapor["uretim_kokeni"])

    print("\nUYARILAR")
    for uyari in rapor["uyarilar"]:
        print("-", uyari)

    print("\nKAYNAKLAR")
    for kaynak in rapor["kaynaklar"]:
        print("-", kaynak)


def main():
    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] != "--json"):
        print("Kullanım: python adli_degerlendirme.py numune.json [--json]")
        sys.exit(1)

    try:
        dosya = Path(sys.argv[1])
        veri = json.loads(dosya.read_text(encoding="utf-8"))
        veri_dogrula(veri)
        rapor = degerlendir(veri)
        if len(sys.argv) == 3:
            print(json.dumps(rapor, ensure_ascii=False, indent=2))
        else:
            rapor_yazdir(rapor)

    except (OSError, json.JSONDecodeError, ValueError) as hata:
        print("HATA:", hata, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()