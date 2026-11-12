# -*- coding: utf-8 -*-
"""
Tek yapısı olmayan kontrol kayıtları: bitkisel materyaller ve preparatlar.

Sarı Liste'nin 177 maddesinden 37'si tek bir kimyasal yapıya karşılık
gelmez. Kenevir, kenevir reçinesi, koka yaprağı ve afyon bitkisel
materyaldir; haşhaş sapı konsantresinin dereceleri ise preparat ve bildirim
kategorileridir. Yapı tabanlı hiçbir hat (SMILES -> PubChem -> CAS) bunları
eşleştiremez, çünkü eşleştirilecek tek yapı yoktur. Bu modül o kayıtlar için
yapısal olmayan bir tanıma yolu sağlar.

Modülün söylediği şey sınırlıdır ve bilerek sınırlıdır:

  1. Belirteç bileşiğin bulunması materyalin teşhisi DEĞİLDİR. Numunede
     morfin bulunması numunenin afyon olduğunu göstermez; farmasötik morfin
     de morfindir. Materyali gösteren şey tek belirteç değil, beklenen
     alkaloit/kannabinoit profilinin bütünüdür.
  2. Bitkisel materyalin teşhisi botanik incelemeye dayanır (makroskopik ve
     mikroskopik). Bunu kod yapamaz; modül gerekliliği bildirir.
  3. Bildirim kategorileri (brüt ağırlık, susuz alkaloit karşılıkları ve
     bunların toplamları) INCB tahmin ve istatistik sistemine aittir.
     Laboratuvarın teşhis edeceği materyaller değildir ve teşhis hedefi
     olarak sunulmazlar.

Belirteç CAS numaraları PubChem'den doğrulanmıştır; her birinin CID'si
kayıtlıdır ve saklama hanesi geçerlidir. Sorgu tarihi: 2026-11-12.
"""
import re

TUR_BITKISEL = "bitkisel materyal"
TUR_PREPARAT = "preparat / ara hammadde"
TUR_BILDIRIM = "bildirim kategorisi"

# ---------------------------------------------------------------------------
# Belirteç bileşikler. Materyalin teşhisini tek başına kurmazlar; beklenen
# profilin ne kadarının bulunduğunu ölçmeye yararlar.
# ---------------------------------------------------------------------------
BELIRTEC = {
    # kenevir
    "1972-08-3": {"ad": "delta-9-tetrahidrokannabinol (THC)", "cid": 16078},
    "37347-91-4": {"ad": "tetrahidrokannabinolik asit (THCA)", "cid": 3082459},
    "13956-29-1": {"ad": "kannabidiol (CBD)", "cid": 644019},
    "521-35-7": {"ad": "kannabinol (CBN)", "cid": 2543},
    # koka
    "50-36-2": {"ad": "kokain", "cid": 446220},
    "481-37-8": {"ad": "ekgonin", "cid": 91460},
    "521-67-5": {"ad": "sinnamoilkokain", "cid": 6440936},
    # afyon
    "57-27-2": {"ad": "morfin", "cid": 5288826},
    "76-57-3": {"ad": "kodein", "cid": 5284371},
    "115-37-7": {"ad": "tebain", "cid": 5324289},
    "58-74-2": {"ad": "papaverin", "cid": 4680},
    "128-62-1": {"ad": "noskapin", "cid": 275196},
    "467-04-9": {"ad": "oripavin", "cid": 5462306},
}

# ---------------------------------------------------------------------------
# Materyal kayıtları. "tanim" alanı kaynak belgenin kendi tanımıdır.
# "ayirici" alanı, profil bulunsa bile materyali diğer olasılıklardan
# ayırmak için gerekeni söyler.
# ---------------------------------------------------------------------------
MATERYAL = {
    "NC001": {
        "cizelge": "I",
        "sozlesme": "1961 Single Convention on Narcotic Drugs",
        "ad": "Cannabis",
        "tur": TUR_BITKISEL,
        "tanim": ("kenevir bitkisinin çiçekli ya da meyveli tepe kısımları "
                  "(reçinesi çıkarılmamış)"),
        "botanik": "Cannabis sativa L.",
        "belirtecler": ["1972-08-3", "37347-91-4", "13956-29-1", "521-35-7"],
        "asgari_belirtec": 2,
        "inceleme": ("makroskopik ve mikroskopik botanik inceleme (kistolitik "
                     "ve salgı tüyleri) ile kannabinoit profilinin birlikte "
                     "değerlendirilmesi"),
        "ayirici": ("Kannabinoit profili tek başına bitkisel materyali reçine "
                    "ya da ekstrelerden ayırmaz; ayrım botanik inceleme ve "
                    "numunenin fiziksel biçimiyle kurulur. THC'nin tek başına "
                    "bulunması sentetik THC ya da ruhsatlı müstahzar "
                    "olasılığını dışlamaz."),
    },
    "NC008": {
        "cizelge": "I",
        "sozlesme": "1961 Single Convention on Narcotic Drugs",
        "ad": "Cannabis resin, extracts and tinctures",
        "tur": TUR_BITKISEL,
        "tanim": ("kenevir bitkisinden elde edilen, ayrılmış ham ya da "
                  "saflaştırılmış reçine"),
        "botanik": "Cannabis sativa L.",
        "belirtecler": ["1972-08-3", "37347-91-4", "13956-29-1", "521-35-7"],
        "asgari_belirtec": 2,
        "inceleme": ("numunenin fiziksel biçiminin saptanması ve kannabinoit "
                     "profili; bitkisel doku varlığı için mikroskopik inceleme"),
        "ayirici": ("Bu kaydın liste CAS numarası (6465-30-1) PubChem'de "
                    "delta-9-THC ile ilişkilendirilmiştir; numara materyali "
                    "değil kannabinoidi işaret ettiğinden CAS üzerinden "
                    "materyal eşlemesi yapılmamalıdır."),
    },
    "NC003": {
        "cizelge": "I",
        "sozlesme": "1961 Single Convention on Narcotic Drugs",
        "ad": "Coca leaf",
        "tur": TUR_BITKISEL,
        "tanim": ("koka çalısının yaprağı; ekgonin, kokain ve diğer ekgonin "
                  "alkaloitlerinin tamamı uzaklaştırılmış yaprak hariç"),
        "botanik": "Erythroxylum coca Lam. ve ilgili türler",
        "belirtecler": ["50-36-2", "481-37-8", "521-67-5"],
        "asgari_belirtec": 2,
        "inceleme": ("botanik inceleme ile yaprak morfolojisinin saptanması ve "
                     "alkaloit profili"),
        "ayirici": ("Alkaloitlerinin tamamı uzaklaştırılmış yaprak kapsam "
                    "dışıdır; bu nedenle negatif alkaloit bulgusu kaydın "
                    "kapsamı bakımından belirleyicidir. Sinnamoilkokain gibi "
                    "yan alkaloitlerin varlığı, saflaştırılmış kokainden "
                    "ayrımda yardımcıdır."),
    },
    "NO001": {
        "cizelge": "I",
        "sozlesme": "1961 Single Convention on Narcotic Drugs",
        "ad": "Opium",
        "tur": TUR_BITKISEL,
        "tanim": "afyon haşhaşının pıhtılaşmış sütü",
        "botanik": "Papaver somniferum L.",
        "belirtecler": ["57-27-2", "76-57-3", "115-37-7", "58-74-2",
                        "128-62-1", "467-04-9"],
        "asgari_belirtec": 3,
        "inceleme": ("makroskopik inceleme ile numunenin fiziksel biçiminin "
                     "saptanması (pıhtılaşmış süt görünümü) ve botanik kalıntı "
                     "varlığının mikroskopik olarak araştırılması, alkaloit "
                     "profilinin bütün olarak tayiniyle birlikte"),
        "ayirici": ("Tek başına morfin bulunması afyonu göstermez; farmasötik "
                    "morfin de aynı bulguyu verir. Afyonu işaret eden şey "
                    "morfin, kodein, tebain, papaverin ve noskapinin birlikte "
                    "bulunduğu profildir. Papaverin ve noskapinin yokluğu "
                    "saflaştırılmış alkaloit lehine yorumlanır."),
    },
    "NC020": {
        "cizelge": "I",
        "sozlesme": "1961 Single Convention on Narcotic Drugs",
        "ad": "Concentrate of poppy straw",
        "tur": TUR_PREPARAT,
        "tanim": ("haşhaş sapı konsantresi; kaynakta 'Intermediate Opiate Raw "
                  "Materials' bölümüne atıfla tanımlanır"),
        "botanik": "Papaver somniferum L.",
        "belirtecler": ["57-27-2", "76-57-3", "115-37-7", "128-62-1",
                        "467-04-9"],
        "asgari_belirtec": 2,
        "inceleme": ("baskın alkaloidin tayini; derece ataması baskın alkaloide "
                     "göre yapılır"),
        "ayirici": ("Derece (morfin, tebain, oripavin, kodein, noskapin "
                    "bakımından zengin) baskın alkaloide göre belirlenir."),
    },
}

# Bildirim kategorilerinin kod desenleri. Bunlar madde değil, INCB tahmin ve
# istatistik sisteminin ölçüm birimleridir: GW brüt ağırlık, AMA/ACA/ATA/AOA
# susuz morfin/kodein/tebain/oripavin alkaloit karşılığı, NX ise tüm
# türler üzerinden toplam.
BILDIRIM_DESENI = re.compile(r"^(NC0[2-6]\d|NX0\d0)$")
BILDIRIM_METNI = re.compile(r"gross weight|anhydrous .*alkaloid|^total ",
                            re.IGNORECASE)


def kayit_turu(ids_kodu, aciklama=""):
    """
    Bir liste kaydının türünü döner: bitkisel materyal, preparat, bildirim
    kategorisi ya da None (tek yapılı sıradan madde).
    """
    if ids_kodu in MATERYAL:
        return MATERYAL[ids_kodu]["tur"]
    if BILDIRIM_DESENI.match(ids_kodu or "") or BILDIRIM_METNI.search(aciklama or ""):
        return TUR_BILDIRIM
    return None


def yapisal_eslesme_beklenir_mi(ids_kodu, aciklama=""):
    """
    Bu kayıt için CAS/yapı eşlemesi anlamlı mı. Bitkisel materyal ve
    bildirim kategorilerinde değildir; bu kayıtların PubChem'de bileşik
    karşılığı bulunmaması bir ayrıştırma hatası değil, kaydın doğasıdır.
    """
    return kayit_turu(ids_kodu, aciklama) is None


def belirtec_ile(cas_listesi):
    """
    Bulunan bileşiklerin CAS numaralarından hangi materyallerin işaret
    edildiğini döner.

    Dönen her kayıt, beklenen profilin ne kadarının bulunduğunu taşır.
    Bu bir teşhis değil, işarettir: "profil_tam" alanı asgari belirteç
    sayısına ulaşıldığını söyler, materyalin teşhis edildiğini söylemez.
    """
    bulunan = {c.strip() for c in cas_listesi or () if c}
    sonuc = []
    for kod, m in MATERYAL.items():
        kesisim = [c for c in m["belirtecler"] if c in bulunan]
        if not kesisim:
            continue
        sonuc.append({
            "ids_kodu": kod,
            "ad": m["ad"],
            "tur": m["tur"],
            "cizelge": m["cizelge"],
            "sozlesme": m["sozlesme"],
            "tanim": m["tanim"],
            "botanik": m["botanik"],
            "bulunan_belirtecler": [
                dict(BELIRTEC[c], cas=c) for c in kesisim],
            "beklenen_belirtec_sayisi": len(m["belirtecler"]),
            "bulunan_belirtec_sayisi": len(kesisim),
            "asgari_belirtec": m["asgari_belirtec"],
            "profil_tam": len(kesisim) >= m["asgari_belirtec"],
            "gereken_inceleme": m["inceleme"],
            "ayirici_degerlendirme": m["ayirici"],
        })
    # profilin en çok karşılandığı materyal başta
    sonuc.sort(key=lambda x: (-x["bulunan_belirtec_sayisi"], x["ids_kodu"]))
    return sonuc


def ozet():
    return {
        "materyal_kaydi": len(MATERYAL),
        "belirtec_bilesik": len(BELIRTEC),
        "turler": sorted({m["tur"] for m in MATERYAL.values()}),
    }
