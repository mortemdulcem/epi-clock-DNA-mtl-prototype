# -*- coding: utf-8 -*-
"""
INCB kontrol listelerini yayımlanmış PDF'lerinden okur.

Dört belge ayrıştırılır:

  sarı (yellow)  1961 Tek Sözleşme — narkotik maddeler
  yeşil (green)  1971 Sözleşme — psikotrop maddeler
  kırmızı (red)  1988 Sözleşme Tablo I ve II — öncül kimyasallar
  yeni (new)     CND 68. dönem (2025) kararıyla eklenen maddeler

Kazıma yapılmaz: belgeler kurumun kendi dağıttığı biçimde indirilir ve
yerel olarak ayrıştırılır. Böylece her kayıt hangi baskıdan geldiğiyle
birlikte atıf verilebilir ve modül çevrimdışı çalışır.

Modülün kapsamı kontrol statüsü sorgusudur. Kayıtlar yalnızca bir maddenin
uluslararası denetim altında olup olmadığını ve hangi çizelgede yer aldığını
söyler; sentez, tedarik ya da dönüşüm bilgisi içermez.

Eşleşme bulunamaması maddenin denetimsiz olduğunu göstermez. Ulusal
mevzuat (Türkiye'de TUBİM/UYAP ve ilgili Bakanlık kararları) bu listelerden
geniş olabilir ve yeni maddeler listeye girmeden piyasada görülür. Bulgu
"bu listelerin bu baskılarında yok" biçiminde yorumlanmalıdır.
"""
import json
import os
import re
import subprocess
from collections import Counter

BURASI = os.path.dirname(os.path.abspath(__file__))
VERI = os.path.join(os.path.dirname(BURASI), "data", "incb")

# Beklenen kayıt sayıları ayrıştırıcıların doğrulandığı baskılardan gelir.
# Yeni bir baskı konulduğunda sayılar değişir; dogrula() bunu sessiz
# bozulma yerine açık bir uyuşmazlık olarak bildirir.
KAYNAKLAR = {
    "yellow": {
        "dosya": "yellow_65_EN.pdf",
        "ad": "INCB Yellow List — List of Narcotic Drugs under International Control",
        "baski": "65th edition, July 2026",
        "sozlesme": "1961 Single Convention on Narcotic Drugs",
        "url": "https://www.incb.org/incb/en/narcotic-drugs/Yellowlist/yellow-list.html",
        "beklenen": {"kayit": 195, "benzersiz": 177},
    },
    "green": {
        "dosya": "green_36_EN.pdf",
        "ad": "INCB Green List — List of Psychotropic Substances under International Control",
        "baski": "36th edition, 2025",
        "sozlesme": "1971 Convention on Psychotropic Substances",
        "url": "https://www.incb.org/incb/en/psychotropics/green-list.html",
        "beklenen": {"kayit": 176, "cizelge": {"I": 33, "II": 65, "III": 9, "IV": 69}},
    },
    "red": {
        "dosya": "red_23_EN.pdf",
        "ad": ("INCB Red List — List of Precursors and Chemicals Frequently Used in "
               "the Illicit Manufacture of Narcotic Drugs and Psychotropic Substances"),
        "baski": "23rd edition, July 2025",
        "sozlesme": "1988 Convention, Tables I and II",
        "url": "https://www.incb.org/incb/en/precursors/Red_Forms/red-list.html",
        "beklenen": {"kayit": 51, "cizelge": {"I": 43, "II": 8}},
    },
    "new": {
        "dosya": "psy_new_substances_2025_EN.pdf",
        "ad": "INCB New Substances 2025 (CND 68th Session)",
        "baski": "2025",
        "sozlesme": "1971 Convention on Psychotropic Substances",
        "url": "https://www.incb.org/incb/en/psychotropics/green-list.html",
        "beklenen": {"kayit": 2},
    },
}


# ---------------------------------------------------------------------------
# Kaynak belgedeki basım hatalarının denetlenebilir düzeltmeleri.
#
# Bir değeri elle düzeltmek, ayrıştırıcının tahmin yürütmesinden farklıdır:
# düzeltme burada, gerekçesiyle ve hangi kaynaktan doğrulandığıyla yazılıdır,
# ve kayda "cas_duzeltildi" alanı eklenir, böylece raporda görünür. Kayıt
# kaynaktaki ham değeri de taşımaya devam eder.
#
# Buraya yalnızca bağımsız olarak doğrulanmış değerler girer. Saklama hanesi
# tek başına yeterli değildir: birden çok okuma onu geçebiliyor.
# ---------------------------------------------------------------------------
KAYNAK_DUZELTMELERI = {
    ("green", "PC016"): {
        "alan": "cas",
        "kaynakta": "33887-0-4",
        "deger": "33887-02-4",
        "gerekce": ("Kaynakta CAS numarasının orta grubu tek hane basılmış. "
                    "Saklama hanesi üç okumayı birden geçtiği için "
                    "(33887-02-4, 33887-10-4, 33887-60-4) numara "
                    "hesaplamayla belirlenemiyor."),
        "dogrulama": ("PubChem CID 12317881 (clonazolam): tek CAS eş anlamlısı "
                      "33887-02-4 ve PubChem'in sistematik adı "
                      "'6-(2-chlorophenyl)-1-methyl-8-nitro-4H-[1,2,4]triazolo"
                      "[4,3-a][1,4]benzodiazepine', Yeşil Liste'nin kimyasal ad "
                      "alanıyla birebir uyuşuyor; yalnız ad değil yapı kimliği "
                      "de teyitli. 2026-11-12 tarihinde sorgulandı."),
    },
}


def _duzeltmeleri_uygula(liste, kayitlar):
    for k in kayitlar:
        d = KAYNAK_DUZELTMELERI.get((liste, k.get("ids_kodu")))
        if not d or d["alan"] != "cas":
            continue
        # düzeltme yalnızca kaynaktaki değer beklenenle aynıysa uygulanır:
        # yeni bir baskıda hata düzeltilmişse üzerine yazılmaması gerekir
        mevcut = k.get("cas_ham") or k.get("cas") or ""
        if d["kaynakta"] not in str(mevcut):
            continue
        k["cas"] = d["deger"]
        k["cas_kaynakta"] = d["kaynakta"]
        k["cas_duzeltildi"] = {"gerekce": d["gerekce"],
                               "dogrulama": d["dogrulama"]}
        k.pop("cas_ham", None)
    return kayitlar


def _metin(yol):
    return subprocess.run(["pdftotext", "-layout", yol, "-"],
                          capture_output=True, text=True, check=True).stdout


def _bosluk(s):
    return re.sub(r"\s+", " ", s or "").strip()


# --------------------------------------------------------------------------
# Sarı Liste (1961 Sözleşme — narkotik maddeler)
# --------------------------------------------------------------------------
_Y_BASLIK = re.compile(r"Narcotic Drugs Included in Schedule (IV|III|II|I) of the 1961")
_Y_SUTUN = re.compile(r"IDS CODE\s+CAS NO\.\s+NARCOTIC DRUG\s+CHEMICAL NAME")
_Y_IDS = re.compile(r"^\s*(N[A-Z] ?\d{3})\b")
_SAYFA = re.compile(r"^\s*\d{1,3}\s*$")


def _y_konumlar(satir):
    """Sütun konumları her başlık satırından yeniden okunur; başlıklar
    sayfadan sayfaya kayabiliyor."""
    k = {"ids": satir.find("IDS CODE"), "cas": satir.find("CAS NO."),
         "ad": satir.find("NARCOTIC DRUG")}
    kim = max(satir.find("CHEMICAL NAME / DESCRIPTION"),
              satir.find("CHEMICAL NAME/DESCRIPTION"))
    if kim >= 0:
        k["kimyasal"] = kim
    return {a: p for a, p in k.items() if p >= 0}


def _oku_yellow(metin):
    cizelge = k = None
    kayitlar, son = [], None
    for satir in metin.split("\n"):
        b = _Y_BASLIK.search(satir)
        if b:
            cizelge, son = b.group(1), None
            continue
        if _Y_SUTUN.search(satir):
            k = _y_konumlar(satir)
            continue
        if not cizelge or not k:
            continue
        ham = satir.rstrip()
        if not ham.strip() or _SAYFA.match(ham):
            continue
        m = _Y_IDS.match(ham)
        if m and m.start(1) <= 40:
            kalan = ham[m.end():]
            cas = None
            mc = re.match(r"\s+(\d{2,7}-\d{2}-\d)\b", kalan)
            if mc:
                cas, kalan = mc.group(1), kalan[mc.end():]
            parcalar = re.split(r"\s{3,}", kalan.strip(), maxsplit=1)
            son = {"ids_kodu": re.sub(r"\s+", "", m.group(1)), "cas": cas,
                   "cizelge": cizelge, "ad": parcalar[0].strip(),
                   "kimyasal_ad": parcalar[1].strip() if len(parcalar) > 1 else ""}
            kayitlar.append(son)
            continue
        if son is None or ham.lstrip().startswith(("_", "IDS", "Part ")):
            continue
        girinti = len(ham) - len(ham.lstrip())
        if not son["ad"] and girinti <= 40:
            # kod tek başına bir satırdaydı; ad izleyen satırdan alınır
            parcalar = re.split(r"\s{3,}", ham.strip(), maxsplit=1)
            son["ad"] = parcalar[0].strip()
            if len(parcalar) > 1:
                son["kimyasal_ad"] = _bosluk(son["kimyasal_ad"] + " " + parcalar[1])
        elif girinti >= k.get("ad", 20):
            son["kimyasal_ad"] = _bosluk(son["kimyasal_ad"] + " " + ham.strip())

    for x in kayitlar:
        x["ad"], x["kimyasal_ad"] = _bosluk(x["ad"]), _bosluk(x["kimyasal_ad"])
        if x["cas"] and not re.match(r"^\d{2,7}-\d{2}-\d$", x["cas"]):
            x["cas"] = None

    # Aynı madde birden çok sayfada ve birden çok çizelgede geçer: 1961
    # Sözleşmesi'nde Çizelge IV, Çizelge I'in bir alt kümesidir. Bu yüzden
    # tekilleştirme koda değil kod+çizelge çiftine göre yapılır, yoksa
    # çizelge ataması kaybolur.
    en_iyi = {}
    for x in kayitlar:
        anahtar = (x["ids_kodu"], x["cizelge"])
        dolu = bool(x["ad"]) + bool(x["kimyasal_ad"]) + bool(x["cas"])
        if anahtar not in en_iyi or dolu > en_iyi[anahtar][0]:
            en_iyi[anahtar] = (dolu, x)
    sonuc = [v[1] for v in en_iyi.values()]
    hepsi = {}
    for x in sonuc:
        hepsi.setdefault(x["ids_kodu"], set()).add(x["cizelge"])
    for x in sonuc:
        x["cizelgeler"] = sorted(hepsi[x["ids_kodu"]])
    return sonuc


# --------------------------------------------------------------------------
# Yeşil Liste (1971 Sözleşme — psikotrop maddeler)
# --------------------------------------------------------------------------
_G_BASLIK = re.compile(r"Substances in Schedule (IV|III|II|I)\s*$")
_G_IDS = re.compile(r"^(P[A-Z] ?\d{3})\b")
_G_ALAN = {"kimyasal": "kimyasal_ad", "diger": "diger_adlar", "inn": "inn"}


def _g_konumlar(satirlar, i):
    """Sütun konumlarını başlık bloğundan okur. Başlık iki ya da üç satıra
    bölünebildiği için ('International' bir satırda, 'non-proprietary name'
    bir altında) blok bütün olarak taranır ve her etiketin en soldaki
    konumu alınır."""
    for j in range(i, min(i + 8, len(satirlar))):
        if "IDS Codes" not in satirlar[j]:
            continue
        k = {}
        etiketler = [("IDS Codes", "ids"), ("CAS Number", "cas"),
                     ("International", "inn"), ("non-proprietary name", "inn"),
                     ("Other", "diger"), ("or trivial names", "diger"),
                     ("Chemical name", "kimyasal")]
        for s in satirlar[max(i, j - 3):j + 1]:
            for etiket, ad in etiketler:
                p = s.find(etiket)
                if p >= 0 and (ad not in k or p < k[ad]):
                    k[ad] = p
        # 'non-proprietary name' hem INN hem 'Other non-proprietary' içinde
        # geçtiği için INN sütunu 'diger'in solunda kalmak zorundadır
        if "diger" in k and "inn" in k and k["inn"] >= k["diger"]:
            del k["inn"]
        return k
    return None


def _kes(satir, k, ad, sirali):
    if ad not in k:
        return ""
    i = sirali.index(ad)
    son = k[sirali[i + 1]] if i + 1 < len(sirali) else len(satir)
    return satir[k[ad]:son].strip()


def _parcalar(satir):
    """Satırı iki ya da daha çok boşluktan ayırır; her parçayı başlangıç
    konumuyla birlikte döner."""
    return [(m.start(), m.group().strip())
            for m in re.finditer(r"\S+(?: \S+)*", satir) if m.group().strip()]


def _kolona_ata(satir, k, sirali):
    """
    Her parçayı başlangıç konumuna göre bir kolona atar.

    Sabit konumdan dilimleme kullanılmaz: Yeşil Liste'de başlık etiketlerinin
    konumu veri kolonlarından on karaktere kadar kayıyor ve dilimleme CAS
    numarasının ilk hanesini ("209414-07-3" yerine "09414-07-3") ve adların
    sonunu kesiyordu. Parçanın başlangıcından küçük ya da ona iki karakter
    kadar büyük olan en sağdaki kolon başlığı seçilir.

    Bilinen sınırlılık: ad ile kimyasal adı tek boşluk ayıran satırlarda
    (örn. "HEXAHYDROCANNA 6,6,9-trimethyl-...") ikisi tek parça sayılır ve
    aynı alana düşer. Parça ortadan bölünmez, çünkü uzun bir adı bölmekle
    kaynaşmış iki alanı bölmeyi konumdan ayırt etmek güvenilir değil ve
    bölme denemesi adları kırpıyordu ("JWH-018, AM-678" yerine "JWH-018,").
    Kaynaşma arama için zararsızdır, kırpma bilgi kaybıdır. Etkilenen kayıt
    sayısı dogrula() tarafından bildirilir.
    """
    cikti = {ad: [] for ad in sirali}

    def kolon_bul(bas):
        hedef = None
        for ad in sirali:
            if k[ad] <= bas + 2:
                hedef = ad
            else:
                break
        return hedef or sirali[0]

    for bas, metin in _parcalar(satir):
        cikti[kolon_bul(bas)].append(metin)
    return {ad: " ".join(v).strip() for ad, v in cikti.items()}


def cas_gecerli(cas):
    """
    CAS numarasının son hanesi saklama (kontrol) hanesidir: soldan sağa
    hane sırası ağırlıklı toplamın 10'a göre kalanına eşittir. Yanlış
    ayrıştırılmış ya da dipnot rakamı yapışmış numaraları yakalar.
    """
    if not cas or not re.match(r"^\d{2,7}-\d{2}-\d$", cas):
        return False
    hane = cas.replace("-", "")
    toplam = sum(int(d) * (i + 1) for i, d in enumerate(reversed(hane[:-1])))
    return toplam % 10 == int(hane[-1])


def _cas_ayikla(ham):
    """
    Metinden CAS numarasını çıkarır ve saklama hanesini doğrular.

    Kaynakta CAS'a dipnot rakamı yapışmış olabiliyor ("72242-03-06"), bu
    yüzden olası okumalar denenir. Hiçbiri doğrulanmazsa numara None döner
    ve ham metin ayrıca saklanır: yanlış bir CAS ile eşleme yapmak, hiç
    eşleme yapmamaktan kötüdür.
    """
    if not ham:
        return None, ""
    # Orta grup tek haneli de yakalanır: kaynakta eksik basılmış
    # numaralar aşağıdaki onarım adımına ulaşabilsin diye.
    m = re.search(r"\d{2,7}-\d{1,2}-\d{1,2}", ham)
    if not m:
        return None, _bosluk(ham)
    aday = m.group()
    olasiliklar = [aday]
    if re.match(r"^\d{2,7}-\d{2}-\d{2}$", aday):
        # son iki haneden biri dipnot: her iki okuma da denenir
        olasiliklar = [aday[:-1], aday[:-2] + aday[-1]]
    for o in olasiliklar:
        if cas_gecerli(o):
            return o, ""

    # Orta grup iki hane olmalı; kaynakta bir hane eksik basılmış olabilir
    # (clonazolam "33887-0-4" olarak geçer, gerçek numara 33887-02-4).
    # Eksik hane 0-9 arasında denenir ve yalnızca tek bir aday saklama
    # hanesini geçiyorsa onarım kabul edilir. Birden çok aday geçerse hangisi
    # olduğu belirsizdir ve numara kullanılmaz.
    m2 = re.match(r"^(\d{2,7})-(\d)-(\d)$", aday)
    if m2:
        bas, orta, kontrol = m2.groups()
        adaylar = {"%s-%s-%s" % (bas, iki, kontrol)
                   for d in "0123456789"
                   for iki in (d + orta, orta + d)}
        gecen = sorted(a for a in adaylar if cas_gecerli(a))
        if len(gecen) == 1:
            return gecen[0], ""
    return None, _bosluk(ham)


def _oku_green(metin):
    satirlar = metin.split("\n")
    cizelge = k = None
    sirali, kayitlar, son = [], [], None
    for i, satir in enumerate(satirlar):
        b = _G_BASLIK.search(satir)
        if b:
            cizelge = b.group(1)
            k = _g_konumlar(satirlar, i)
            sirali = sorted(k, key=k.get) if k else []
            son = None
            continue
        if not cizelge or not k:
            continue
        ham = satir.rstrip()
        if not ham.strip() or _SAYFA.match(ham):
            continue
        if _G_IDS.match(ham.lstrip()) and ham.index(ham.lstrip()[0]) <= k["ids"] + 2:
            a = _kolona_ata(ham, k, sirali)
            son = {"ids_kodu": re.sub(r"\s+", "", a.get("ids", "")),
                   "cas": a.get("cas") or None,
                   "cizelge": cizelge,
                   "inn": a.get("inn", ""),
                   "diger_adlar": a.get("diger", ""),
                   "kimyasal_ad": a.get("kimyasal", "")}
            kayitlar.append(son)
            continue
        if son is None or ham.lstrip().startswith(
                ("_", "The stereo", "IDS", "International", "Other", "Chemical")):
            continue
        # Devam satırı: her parça yine kendi kolonuna eklenir.
        a = _kolona_ata(ham, k, sirali)
        for kolon, alan in _G_ALAN.items():
            if a.get(kolon):
                son[alan] = _bosluk(son[alan] + " " + a[kolon])
    for x in kayitlar:
        for alan in ("inn", "diger_adlar", "kimyasal_ad"):
            x[alan] = _bosluk(x[alan])
        x["ad"] = x["inn"] or x["diger_adlar"]
        # CAS kolonuna sayfa dipnotu ya da başka metin düşmüş olabilir
        onceki = x["cas"]
        x["cas"], ham = _cas_ayikla(x["cas"])
        if ham:
            x["cas_ham"] = ham
        elif x["cas"] and onceki and x["cas"] not in str(onceki):
            # onarım yapıldı: denetlenebilir olması için ham değer saklanır
            x["cas_kaynakta"] = _bosluk(onceki)
    return kayitlar


# --------------------------------------------------------------------------
# Kırmızı Liste (1988 Sözleşme Tablo I ve II — öncül kimyasallar)
# --------------------------------------------------------------------------
_R_BOLUM = re.compile(r"SUBSTANCES INCLUDED IN TABLE (I|II)\s*$")
_R_CAS = re.compile(r"CAS number:\s*([0-9]{2,7}-[0-9]{2}-[0-9])")
_R_HS = re.compile(r"HS code:?\s*([0-9]{4}\.[0-9]{2}#?)")
_R_DIPNOT = re.compile(r"(?<=[a-zA-Z\)\]])\d{1,2}$")


def _oku_red(metin):
    satirlar = metin.split("\n")
    tablo, kayitlar, acik = None, [], None

    def kapat():
        if not acik:
            return
        ad = _R_DIPNOT.sub("", _bosluk(" ".join(acik["ad_parcalari"]))).strip()
        if not ad or len(ad) < 3:
            return
        sag = " ".join(acik["sag"])
        mc, mh = _R_CAS.search(sag), _R_HS.search(sag)
        kayitlar.append({"ad": ad, "cas": mc.group(1) if mc else None,
                         "hs_kodu": mh.group(1) if mh else "",
                         "cizelge": acik["tablo"], "kimyasal_ad": ""})

    for s in satirlar:
        b = _R_BOLUM.search(s)
        if b:
            kapat()
            acik, tablo = None, b.group(1)
            continue
        if tablo is None:
            continue
        # Part One, alfabetik dizin ya da dönüşüm katsayıları bölümünde biter
        if re.search(r"ALPHABETICAL ORDER|PART (TWO|THREE)", s):
            kapat()
            acik, tablo = None, None
            continue
        if not s.strip():
            continue
        # Kolon ayrımı iki boşluktan yapılır: sabit kesme noktası uzun
        # adlarda sağdaki kimyasal adı sol kolona sızdırıyordu.
        m = re.match(r"^(\s*)(.*?)(?:\s{2,}(.*))?$", s.rstrip())
        girinti, govde, sag = len(m.group(1)), m.group(2).strip(), (m.group(3) or "").strip()
        if (re.match(r"^\d+$", govde) or govde.startswith(("Not all", "number that",
                                                           "codes that comprise"))
                or "specifically excluded" in s or re.match(r"^\d{1,2}\s+[A-Z]", govde)):
            continue
        # Kayıt başlangıcı sıfır girinti değil, küçük girintiyle tanınır:
        # bazı maddeler bir boşluk içeride basılmış ("4-Piperidone" girinti 1)
        # ve sıfır koşulu bunları yeni kayıt saymadığı için CAS numaraları
        # önceki kayda ekleniyordu. Devam satırları 7 girintiden içeride.
        if govde and girinti <= 2:
            # Ad iki satıra yayılmış olabilir ("tert-Butyl 4-oxopiperidine-1-
            # carboxylate (1-boc-4-piperidone)"). Kayıt henüz CAS satırını
            # görmediyse girintisiz satır yeni kayıt değil, adın devamıdır.
            if acik and not acik.get("tamam"):
                acik["ad_parcalari"].append(govde)
            else:
                kapat()
                acik = {"ad_parcalari": [govde], "sag": [], "tablo": tablo}
        # CAS satırı görülmüş bir kayda başka sağ kolon eklenmez: aksi
        # hâlde sonraki kaydın CAS'ı buraya sızabiliyor.
        if sag and acik and not acik.get("tamam"):
            acik["sag"].append(sag)
            # Kayıt sonu işareti CAS *numarası* değil, "CAS number" ifadesinin
            # kendisidir: bazı maddelerde değer "n/a" yazar.
            if "CAS number" in sag:
                acik["tamam"] = True
    kapat()

    gorulen, sonuc = set(), []
    for x in kayitlar:
        anahtar = (x["cas"] or x["ad"].lower(), x["cizelge"])
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(x)
    return sonuc


# --------------------------------------------------------------------------
# 2025 yeni madde bildirimi
# --------------------------------------------------------------------------
def _oku_new(metin):
    y = re.search(r"takes effect on\s+(\d{1,2}\s+\w+\s+\d{4})", metin)
    yururluk = y.group(1) if y else ""
    kayitlar, cizelge = [], None
    for s in metin.split("\n"):
        c = re.search(r"^\s*Schedule\s+(IV|III|II|I)\s*$", s)
        if c:
            cizelge = c.group(1)
            continue
        r = re.match(r"^\s*([A-Z]{2}\s?\d{3})\s{2,}(\S.*?)\s*$", s)
        if r and cizelge and "Substance" not in r.group(2):
            kayitlar.append({"ids_kodu": re.sub(r"\s+", " ", r.group(1)).strip(),
                             "ad": r.group(2).strip(), "cizelge": cizelge,
                             "cas": None, "kimyasal_ad": "", "yururluk": yururluk})
    return kayitlar


_AYRISTIRICI = {"yellow": _oku_yellow, "green": _oku_green,
                "red": _oku_red, "new": _oku_new}
_ONBELLEK = {}


def oku(liste):
    """Bir listeyi ayrıştırır; (kayıtlar, kaynak bilgisi) döner."""
    if liste not in KAYNAKLAR:
        raise ValueError("liste şunlardan biri olmalı: %s" % ", ".join(KAYNAKLAR))
    if liste in _ONBELLEK:
        return _ONBELLEK[liste]
    bilgi = KAYNAKLAR[liste]
    yol = os.path.join(VERI, bilgi["dosya"])
    if not os.path.exists(yol):
        raise FileNotFoundError(
            "Liste belgesi yok: %s. Belge INCB sitesinden indirilmelidir: %s"
            % (yol, bilgi["url"]))
    kayitlar = _duzeltmeleri_uygula(liste, _AYRISTIRICI[liste](_metin(yol)))
    sonuc = (kayitlar, dict(bilgi, kayit_sayisi=len(kayitlar)))
    _ONBELLEK[liste] = sonuc
    return sonuc


def _zenginlestir(k, liste, bilgi):
    return dict(k, liste=liste, kaynak=bilgi["ad"], baski=bilgi["baski"],
                sozlesme=bilgi["sozlesme"], kaynak_url=bilgi["url"])


def tum_kayitlar(listeler=None):
    """Dört listenin kayıtlarını kaynak bilgisiyle birlikte tek dizide döner."""
    cikti = []
    for ad in (listeler or list(KAYNAKLAR)):
        try:
            kayitlar, bilgi = oku(ad)
        except FileNotFoundError:
            continue
        cikti.extend(_zenginlestir(k, ad, bilgi) for k in kayitlar)
    return cikti


def cas_ile(cas, listeler=None):
    """CAS numarasıyla tam eşleşme arar. Kimlik eşlemesi için en güvenilir
    alan budur; ad eşlemesi eş anlamlılar yüzünden yanıltabilir."""
    hedef = _bosluk(cas)
    return [k for k in tum_kayitlar(listeler) if k.get("cas") == hedef]


def ara(sorgu, liste=None):
    """
    Ad, IDS kodu veya CAS numarasıyla arar.

    Eşleşme bulunamaması maddenin denetimsiz olduğunu göstermez; yalnızca bu
    listelerin bu baskılarında bulunmadığını gösterir.
    """
    s = _bosluk(sorgu).lower()
    if not s:
        return []
    sonuc = []
    for k in tum_kayitlar([liste] if liste else None):
        alanlar = " ".join(str(v).lower() for a, v in k.items()
                           if v and a not in ("kaynak", "kaynak_url", "sozlesme", "baski"))
        if s in alanlar:
            sonuc.append(k)
    return sonuc


def ozet():
    cikti = {}
    for ad in KAYNAKLAR:
        try:
            kayitlar, bilgi = oku(ad)
        except FileNotFoundError as hata:
            cikti[ad] = {"hata": str(hata)}
            continue
        cikti[ad] = {"kaynak": bilgi["ad"], "baski": bilgi["baski"],
                     "sozlesme": bilgi["sozlesme"], "toplam": len(kayitlar),
                     "cizelgeye_gore": dict(Counter(k.get("cizelge") or "?"
                                                    for k in kayitlar)),
                     "cas_olan": sum(1 for k in kayitlar if k.get("cas"))}
        if ad == "yellow":
            cikti[ad]["benzersiz_madde"] = len({k["ids_kodu"] for k in kayitlar})
    return cikti


def dogrula():
    """
    Ayrıştırıcıları doğrulandıkları baskılara karşı denetler. Boş liste
    dönerse sorun yok. Yeni bir baskı konulduğunda sayılar değişeceği için
    bu bir hata değil, gözden geçirme çağrısıdır.
    """
    sorunlar = []
    for ad, bilgi in KAYNAKLAR.items():
        try:
            kayitlar, _ = oku(ad)
        except FileNotFoundError as hata:
            sorunlar.append("%s: %s" % (ad, hata))
            continue
        bek = bilgi.get("beklenen", {})
        if "kayit" in bek and len(kayitlar) != bek["kayit"]:
            sorunlar.append("%s: kayıt sayısı %d, beklenen %d"
                            % (ad, len(kayitlar), bek["kayit"]))
        if "benzersiz" in bek:
            b = len({k["ids_kodu"] for k in kayitlar})
            if b != bek["benzersiz"]:
                sorunlar.append("%s: benzersiz madde %d, beklenen %d"
                                % (ad, b, bek["benzersiz"]))
        if "cizelge" in bek:
            var = dict(Counter(k.get("cizelge") or "?" for k in kayitlar))
            if var != bek["cizelge"]:
                sorunlar.append("%s: çizelge dağılımı %s, beklenen %s"
                                % (ad, var, bek["cizelge"]))
        bos = sum(1 for k in kayitlar if not _bosluk(k.get("ad")))
        if bos:
            sorunlar.append("%s: %d kayıtta ad boş" % (ad, bos))
        kotu = [k.get("cas") for k in kayitlar
                if k.get("cas") and not cas_gecerli(k["cas"])]
        if kotu:
            sorunlar.append("%s: saklama hanesi geçersiz CAS: %s" % (ad, kotu))
    return sorunlar


def bilinen_sinirliliklar():
    """
    Ayrıştırmanın bilinen sınırlılıklarını sayılarıyla döner. Raporlanması
    gereken bir eksiklik, sessizce taşınan bir eksiklikten iyidir.
    """
    cikti = {}
    for ad in KAYNAKLAR:
        try:
            kayitlar, _ = oku(ad)
        except FileNotFoundError:
            continue
        cikti[ad] = {
            "kayit": len(kayitlar),
            "cas_olan": sum(1 for k in kayitlar if k.get("cas")),
            "cas_dogrulanamayan": sum(1 for k in kayitlar if k.get("cas_ham")),
            "cas_elle_duzeltilen": sum(1 for k in kayitlar if k.get("cas_duzeltildi")),
        }
        # Ad alanına kimyasal adın kaynaşması yalnızca INN biçimli adların
        # bulunduğu listelerde ölçülebilir. Kırmızı Liste'de adlar zaten
        # rakam taşır ("3,4-MDP-2-P methyl glycidic acid"), bu yüzden aynı
        # sezgi orada yanlış pozitif üretir ve ölçüm yapılmaz.
        if ad in ("green", "yellow"):
            cikti[ad]["ad_kimyasal_ad_kaynasmis_tahmini"] = sum(
                1 for k in kayitlar
                if re.search(r"\d[,\-]\d", str(k.get("ad") or "")))
    return cikti


if __name__ == "__main__":
    print(json.dumps(ozet(), ensure_ascii=False, indent=2))
    s = dogrula()
    print("\ndogrulama:", "sorun yok" if not s else "")
    for x in s:
        print("  -", x)
    print("\nbilinen sinirliliklar:")
    print(json.dumps(bilinen_sinirliliklar(), ensure_ascii=False, indent=2))
