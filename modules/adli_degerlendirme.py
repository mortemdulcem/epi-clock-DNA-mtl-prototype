"""
Adli kimyasal ön değerlendirme modülü.

Kurulum:
    pip install rdkit

Kullanım:
    python adli_modul.py numune.json

Bu program:
- Yalnızca kullanıcı tarafından sağlanan yapıyı inceler.
- Yeni yapı veya sentez yöntemi üretmez.
- Girilen analitik kanıtları doğrulamış gibi davranmaz.
"""

import json
import sys
from pathlib import Path

from rdkit import Chem


KATEGORILER = {
    "izotopik_farklilik": "İzotopik farklılık",
    "rasemizasyon": "Rasemizasyon iddiası",
    "epimerizasyon": "Epimerizasyon iddiası",
    "stereoizomerlik": "Diğer stereoizomerlik",
    "geometrik_izomerlik": "Geometrik izomerlik",
    "konstitusyonel_izomerlik": "Konstitüsyonel izomerlik",
    "tautomerlesme": "Tautomerleşme",
    "element_ikamesi": "Element bileşimi / ikame farklılığı",
    "fonksiyonel_grup_donusumu": "Fonksiyonel grup dönüşümü",
    "oksidasyon_indirgenme": "Oksidasyon / indirgenme",
    "hidroliz": "Hidroliz",
    "kondenzasyon": "Kondenzasyon",
    "katilma": "Katılma",
    "eliminasyon": "Eliminasyon",
    "substitusyon": "Sübstitüsyon",
    "halka_acilmasi": "Halka açılması",
    "halka_kapanmasi": "Halka kapanması",
    "parcalanma": "Parçalanma",
    "oligomerlesme_polimerlesme": "Oligomerleşme / polimerleşme",
    "protonlanma": "Protonlanma durumu",
    "tuz_olusumu": "Tuz oluşumu",
    "solvat_hidrat": "Solvat / hidrat",
    "bozunma": "Bozunma",
    "konformasyon": "Konformasyon farklılığı",
    "polimorfizm": "Polimorfizm",
    "amorf_kristalin": "Amorf / kristalin durum",
    "analitik_artefakt": "Analitik artefakt olasılığı",
}

KATI_HAL_KATEGORILERI = {
    "polimorfizm",
    "amorf_kristalin",
    "solvat_hidrat",
}


def metin_kontrolu(deger, alan):
    if not isinstance(deger, str) or not deger.strip():
        raise ValueError(f"{alan}: boş olmayan metin gerekli.")
    return deger.strip()


def yapidan_ozellikler(smiles):
    molekul = Chem.MolFromSmiles(smiles)

    if molekul is None:
        raise ValueError("SMILES çözümlenemedi; yapı doğrulanmalıdır.")

    merkezler = Chem.FindMolChiralCenters(
        molekul,
        includeUnassigned=True,
        useLegacyImplementation=False,
    )

    return {
        "olasi_tetrahedral_stereomerkez_sayisi": len(merkezler),
        "stereomerkez_atom_indeksleri": [
            atom_indeksi for atom_indeksi, _ in merkezler
        ],
        "atanmamis_stereomerkez_sayisi": sum(
            1 for _, etiket in merkezler if etiket == "?"
        ),
    }


def _referans_kumesi():
    """Referans yapı koleksiyonunu yükler; yoksa None döner."""
    import importlib.util
    import os
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "cheminformatics.py")
    try:
        spec = importlib.util.spec_from_file_location("_chem", yol)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.KNOWN_SUBSTANCE_SMILES
    except Exception:
        return None


def ad_yapi_capraz_kontrol(referans_madde, referans_smiles):
    """
    Bildirilen madde adı referans kümesinde varsa, girilen yapının o maddeye
    ait olup olmadığını InChIKey bağlanma katmanı üzerinden karşılaştırır.

    Modül kendi uyarısında yanlış yapı girilmesi riskini belirtiyor; bu
    kontrol, ad bilindiğinde o riski ortadan kaldırır. Ad referans kümesinde
    yoksa karşılaştırma yapılamaz ve bu da raporlanır.
    """
    kume = _referans_kumesi()
    if kume is None:
        return {"durum": "yapılamadı", "aciklama":
                "Referans koleksiyonu yüklenemedi; ad ile yapı "
                "karşılaştırılamadı."}
    ad = (referans_madde or "").strip().lower()
    beklenen = None
    for anahtar, (yapi, _cid, gorunen) in kume.items():
        if ad == anahtar.lower() or ad == gorunen.split(" (")[0].lower():
            beklenen = (anahtar, yapi)
            break
    if beklenen is None:
        return {"durum": "kapsam dışı", "aciklama":
                "Bildirilen madde adı referans koleksiyonunda yok; girilen "
                "yapı ad ile karşılaştırılamadı. Bu, maddenin yeni olduğunu "
                "göstermez."}
    try:
        a = Chem.MolToInchiKey(Chem.MolFromSmiles(beklenen[1]))
        b = Chem.MolToInchiKey(Chem.MolFromSmiles(referans_smiles))
    except Exception:
        return {"durum": "yapılamadı", "aciklama":
                "Yapılar karşılaştırılamadı."}
    if a.split("-")[0] == b.split("-")[0]:
        return {"durum": "uyumlu", "aciklama":
                "Girilen yapı, bildirilen madde adının referans kaydıyla "
                "uyumludur."}
    return {"durum": "UYUMSUZ", "aciklama":
            "Girilen yapı, bildirilen madde adının referans kaydıyla "
            "uyuşmuyor. Yapısal kontroller girilen yapıya uygulanmıştır; "
            "madde kimliği ve girdi doğrulanana kadar bu rapordaki "
            "değerlendirmeler kullanılmamalıdır."}


def girdi_dogrula(veri):
    if not isinstance(veri, dict):
        raise ValueError("JSON kökü bir nesne olmalıdır.")

    for alan in ("numune_kodu", "referans_madde", "referans_smiles"):
        metin_kontrolu(veri.get(alan), alan)

    if not isinstance(veri.get("kimlik_dogrulandi"), bool):
        raise ValueError("kimlik_dogrulandi true/false olmalıdır.")

    if not isinstance(veri.get("bulgular"), list):
        raise ValueError("bulgular bir liste olmalıdır.")

    if not isinstance(veri.get("kaynaklar"), list):
        raise ValueError("kaynaklar bir liste olmalıdır.")

    for kaynak in veri["kaynaklar"]:
        metin_kontrolu(kaynak, "kaynak")

    for sira, bulgu in enumerate(veri["bulgular"], start=1):
        if not isinstance(bulgu, dict):
            raise ValueError(f"{sira}. bulgu nesne olmalıdır.")

        kategori = metin_kontrolu(
            bulgu.get("kategori"),
            f"{sira}. bulgu kategorisi",
        )

        if kategori not in KATEGORILER:
            raise ValueError(
                f"{sira}. bulguda bilinmeyen kategori: {kategori}"
            )

        metin_kontrolu(
            bulgu.get("gozlem"),
            f"{sira}. bulgu gözlemi",
        )

        metin_kontrolu(
            bulgu.get("yontem"),
            f"{sira}. bulgu analiz yöntemi",
        )

        metin_kontrolu(
            bulgu.get("veri_referansi"),
            f"{sira}. bulgu veri referansı",
        )

    return veri


def kategori_degerlendir(bulgu, ozellikler):
    kategori = bulgu["kategori"]
    merkez_sayisi = ozellikler[
        "olasi_tetrahedral_stereomerkez_sayisi"
    ]

    durum = "Analitik bulgu bildirildi; dönüşüm doğrulanmadı."
    uyari = (
        "Gözlem, analitik yöntem ve veri referansı kullanıcı tarafından "
        "bildirilmiştir; program ham veriyi bağımsız olarak doğrulamaz."
    )

    if kategori == "rasemizasyon":
        if merkez_sayisi == 0:
            durum = (
                "Girilen referans yapıda tetrahedral rasemizasyon "
                "ön koşulu gösterilemedi."
            )
            uyari = (
                "Olası tetrahedral stereomerkez hesaplanmadı. "
                "Madde kimliği, SMILES doğruluğu ve tetrahedral olmayan "
                "stereojenite ayrıca incelenmelidir. Enantiyomer oranı "
                "iddiası doğrudan kabul edilmemelidir."
            )
        else:
            durum = (
                "Yapısal ön koşul mevcut; rasemizasyon kanıtlanmadı."
            )
            uyari = (
                "Olası stereomerkez bulunması veya farklı enantiyomer "
                "oranı gözlenmesi, rasemizasyonun gerçekleştiğini ya da "
                "üretim yolunu tek başına kanıtlamaz."
            )

    elif kategori == "epimerizasyon":
        if merkez_sayisi < 2:
            durum = (
                "Girilen referans yapıda epimerizasyon için gerekli "
                "çoklu tetrahedral merkez ön koşulu gösterilemedi."
            )
        else:
            durum = (
                "Yapısal ön koşul mevcut; epimerizasyon kanıtlanmadı."
            )

        uyari = (
            "Epimerizasyon iddiası için ilgili merkezlerdeki "
            "stereokimyasal farkın ayrıca gösterilmesi gerekir. "
            "Tetrahedral olmayan stereojenite bu kontrolde kapsanmaz."
        )

    elif kategori == "stereoizomerlik":
        if merkez_sayisi == 0:
            durum = (
                "Tetrahedral stereomerkez hesaplanmadı; diğer "
                "stereojenite türleri dışlanamaz."
            )
        else:
            durum = (
                "Tetrahedral stereojenite olasılığı mevcut; "
                "örnekler arası fark doğrulanmadı."
            )

    elif kategori == "analitik_artefakt":
        durum = "Artefakt olasılığı bildirildi; bağımsız madde kaydı askıda."
        uyari = (
            "Addukt, kaynak içi parçalanma ve numune hazırlama etkileri "
            "kontrol edilmeden sinyal ayrı bir bileşik sayılmamalıdır."
        )

    elif kategori in KATI_HAL_KATEGORILERI:
        durum = (
            "Katı hâl / bileşim farklılığı iddiası; "
            "yeni kovalent yapı sonucuna varılamaz."
        )
        uyari = (
            "Katı hâl farklılığı, tek başına yeni bir molekül "
            "veya belirli bir üretim yolu göstermez."
        )

    elif kategori == "konformasyon":
        durum = "Konformasyon farklılığı iddiası; yeni bağ yapısı gösterilmedi."
        uyari = (
            "Konformerler ile ayrılabilir, kararlı atropizomerler "
            "gerektiğinde ayrıca değerlendirilmelidir."
        )

    elif kategori in {"protonlanma", "tuz_olusumu"}:
        durum = (
            "Yük durumu / karşı iyon farklılığı iddiası; "
            "yeni kovalent yapı gösterilmedi."
        )

    return {
        "kategori": KATEGORILER[kategori],
        "gozlem": bulgu["gozlem"],
        "analiz_yontemi": bulgu["yontem"],
        "veri_referansi": bulgu["veri_referansi"],
        "durum": durum,
        "uyari": uyari,
    }


def _kontrol_statusu(smiles, calistir):
    """Kontrol statüsü sorgusu; ağ yoksa veya kapalıysa bunu bildirir."""
    if not calistir:
        return {"durum": "sorgulanmadı",
                "aciklama": "Kontrol kaydı sorgusu bu çalıştırmada kapalıydı."}
    try:
        import importlib.util
        import os
        yol = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "kontrol_statusu.py")
        spec = importlib.util.spec_from_file_location("_ks", yol)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.kontrol_statusu(smiles)
    except Exception as hata:
        return {"durum": "sorgulanamadı", "aciklama": str(hata),
                "yorum_kurali": "Sorgu yapılamaması, maddenin kontrolsüz "
                                "olduğunu göstermez."}


def _modul(ad):
    """modules dizinindeki bir kardeş modülü içe aktarır.

    Bu dosya paket içinden de, doğrudan dosya yolundan da yüklenebildiği
    için göreli içe aktarma her zaman çalışmaz.
    """
    import importlib
    import os
    import sys
    burasi = os.path.dirname(os.path.abspath(__file__))
    if burasi not in sys.path:
        sys.path.insert(0, burasi)
    return importlib.import_module(ad)


def degerlendir(veri, kontrol_sorgusu=True, analitik=None):
    ozellikler = yapidan_ozellikler(veri["referans_smiles"])
    kontrol = _kontrol_statusu(veri["referans_smiles"], kontrol_sorgusu)
    capraz = ad_yapi_capraz_kontrol(veri["referans_madde"],
                                    veri["referans_smiles"])

    sonuclar = []
    for bulgu in veri["bulgular"]:
        sonuclar.append(kategori_degerlendir(bulgu, ozellikler))

    genel_uyarilar = [
        (
            "RDKit yalnızca sağlanan SMILES yapısını değerlendirir. "
            "Yanlış yapı girilirse yapısal kontrol de yanlış yapıya "
            "uygulanır; referans kimliği ayrıca doğrulanmalıdır."
        ),
        (
            "Stereomerkez hesabı, bütün stereojenite biçimlerini veya "
            "bir merkezin deney koşullarında rasemize olup olmayacağını "
            "belirlemez."
        ),
        (
            "Bildirilen analitik bulgular bağımsız olarak doğrulanmadı. "
            "Bir kimyasal farklılık, üretim yolu veya yeni madde "
            "tespitini tek başına kanıtlamaz."
        ),
    ]

    if kontrol.get("durum") == "kontrol kaydı bulundu":
        genel_uyarilar.append(
            "Yapı, sorgulanan düzenleyici kayıtta kontrol altında "
            "bildirilmiştir; numunenin bulunduğu ülkenin mevzuatı ayrıca "
            "kontrol edilmelidir."
        )
    elif kontrol.get("durum") == "sorgulanan kaynaklarda kayıt bulunamadı":
        genel_uyarilar.append(
            "Sorgulanan kayıtlarda kontrol beyanı bulunamadı. Bu bulgu "
            "maddenin yeni veya kontrolsüz olduğunu GÖSTERMEZ; elle kontrol "
            "gerektiren kayıtlar (EUDA/EU Erken Uyarı Sistemi, INCB listeleri, "
            "UNODC EWA ve ulusal mevzuat) ayrıca taranmalıdır."
        )

    if capraz["durum"] == "UYUMSUZ":
        genel_uyarilar.insert(0, "AD / YAPI UYUMSUZLUĞU — " + capraz["aciklama"])
    elif capraz["durum"] != "uyumlu":
        genel_uyarilar.append(capraz["aciklama"])

    if not veri["kimlik_dogrulandi"]:
        genel_uyarilar.append(
            "Referans madde kimliği doğrulanmış olarak bildirilmedi."
        )

    if not veri["kaynaklar"]:
        genel_uyarilar.append(
            "Kaynak sağlanmadı; literatür veya patent yeniliği "
            "hakkında sonuç çıkarılamaz."
        )

    if not veri["bulgular"]:
        genel_uyarilar.append(
            "Değerlendirilecek analitik bulgu sağlanmadı."
        )

    rapor = {
        "numune_kodu": veri["numune_kodu"],
        "referans_madde": veri["referans_madde"],
        "referans_smiles": veri["referans_smiles"],
        "kimlik_durumu": (
            "Doğrulandığı bildirildi"
            if veri["kimlik_dogrulandi"]
            else "Doğrulanmadı"
        ),
        "yapidan_hesaplanan_ozellikler": ozellikler,
        "ad_yapi_capraz_kontrolu": capraz,
        "kontrol_statusu": kontrol,
        "bulgu_degerlendirmeleri": sonuclar,
        "uretim_kokeni": (
            "Bu girdilerle belirlenemiyor. Ayrı ve doğrulanabilir "
            "köken kanıtları gerekir."
        ),
        "genel_uyarilar": genel_uyarilar,
        "kaynaklar": veri["kaynaklar"],
        "rapor_durumu": ("Girdi tutarsız — kullanılmamalıdır"
                         if capraz["durum"] == "UYUMSUZ"
                         else "Uzman incelemesi gerektiren ön değerlendirme"),
    }

    # Sınıf ataması ve rapora yazılacak beyan. İkisi de burada üretilir ki
    # çağıranın ayrı modülleri elle sıralaması gerekmesin: tek girişten tek
    # beyana. Sınıf atanamazsa beyan sınıfsız kurulur, hata vermez.
    try:
        siniflar = _modul("markush_matcher_patch").classify(
            veri["referans_smiles"])
    except Exception as hata:
        siniflar = None
        rapor.setdefault("modul_uyarilari", []).append(
            "Sınıf ataması yapılamadı: %s" % hata)

    try:
        uyari_modulu = _modul("adli_uyari")
        rapor["beyan"] = uyari_modulu.uyari(rapor, siniflar, analitik)
        rapor["beyan_metni"] = uyari_modulu.metin(rapor["beyan"])
    except Exception as hata:
        rapor.setdefault("modul_uyarilari", []).append(
            "Beyan üretilemedi: %s" % hata)

    return rapor


def main():
    if len(sys.argv) != 2:
        print("Kullanım: python adli_modul.py numune.json")
        sys.exit(1)

    try:
        dosya = Path(sys.argv[1])
        veri = json.loads(dosya.read_text(encoding="utf-8"))
        girdi_dogrula(veri)
        # Analitik kanıt girdi dosyasının isteğe bağlı "analitik" alanından
        # alınır; verilmezse beyan yapı uyumu düzeyinde kalır ve eksik
        # koşullar ileri tetkik olarak yazılır.
        rapor = degerlendir(veri, analitik=veri.get("analitik"))
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
        if rapor.get("beyan_metni"):
            print("\n" + "-" * 68, file=sys.stderr)
            print(rapor["beyan_metni"], file=sys.stderr)

    except (OSError, ValueError, json.JSONDecodeError) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()