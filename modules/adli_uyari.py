# -*- coding: utf-8 -*-
"""
Değerlendirme çıktısını adli rapora yazılabilir bir beyana çevirir.

Modülün ürettiği her cümle tek bir koşula bağlıdır: koşul sağlanmıyorsa
cümle hiç kurulmaz. Amaç, bulgudan daha güçlü bir ifade üretmemektir.

Dilde korunan üç ayrım:

  1. Bu modül madde teşhis etmez. Kendisine verilen yapıyı değerlendirir.
     Bu yüzden "X tespit edilmiştir" değil, "bildirilen yapı X kaydıyla
     uyumludur" denir. Numunenin o yapı olduğu, analitik yöntemle
     (kütle spektrometrisi, NMR, referans standartla karşılaştırma)
     ayrıca ortaya konur.
  2. Listede bulunmamak yenilik değildir. "Yeni maddedir" denmez;
     "sorgulanan listelerin şu baskılarında kayıtlı değildir" denir ve
     baskılar adıyla yazılır.
  3. Tuz ve stereoizomerlerin denetim kapsamına girmesi hukuki bir
     belirlemedir. Modül bunu işaret eder, karara bağlamaz.
"""
import datetime

# Kanıt düzeyi, en güçlüden en zayıfa. Rapora hangi düzeyde yazılabileceğini
# belirler; beyanın kendisi değil, beyanın ağırlığıdır.
DUZEY_TAM = "tam yapısal eşleşme"
DUZEY_YAKIN = "aynı bağlanabilirlik (stereoizomer/tuz/izotopolog)"
DUZEY_DUZENLEYICI = "yalnızca düzenleyici kayıt beyanı"
DUZEY_YOK = "sorgulanan kayıtlarda eşleşme yok"
DUZEY_BELIRSIZ = "değerlendirilemedi"

# Sınıf kodları rapora kod olarak değil, okunur adla yazılır.
SINIF_ADI = {
    "SYNTHETIC_CANNABINOID": "sentetik kannabinoid",
    "SYNTHETIC_CATHINONE": "sentetik katinon",
    "FENTANYL_ANALOGUE": "fentanil analoğu",
    "NITAZENE": "nitazen",
    "BENZODIAZEPINE": "1,4-benzodiazepin",
    "NBOME": "NBOMe",
    "PHENETHYLAMINE_2C": "2C fenetilamin",
    "AMPHETAMINE_DOX": "DOx amfetamin",
    "TRYPTAMINE": "triptamin",
    "ARYLCYCLOHEXYLAMINE": "arilsikloheksilamin",
}


def _sinif_adi(s):
    kod = s.get("rule_id") or s.get("class") or s.get("sinif") or ""
    return SINIF_ADI.get(kod, str(kod).replace("_", " ").lower() or "belirtilen")


def _tekille(dizi):
    """Sırayı koruyarak yineleyenleri atar: aynı cümle iki kez yazılmaz."""
    gorulen, cikti = set(), []
    for x in dizi:
        if x not in gorulen:
            gorulen.add(x)
            cikti.append(x)
    return cikti


def _liste_adi(e):
    return e.get("kaynak") or e.get("liste", "?")


def uyari(degerlendirme, siniflar=None, bugun=None):
    """
    degerlendirme : adli_degerlendirme.degerlendir() çıktısı
    siniflar      : markush_matcher.classify() çıktısı (liste) ya da None
    """
    tarih = bugun or datetime.date.today().isoformat()
    ks = degerlendirme.get("kontrol_statusu") or {}
    incb = ks.get("incb") or {}
    capraz = degerlendirme.get("ad_yapi_capraz_kontrolu") or {}
    ozellik = degerlendirme.get("yapidan_hesaplanan_ozellikler") or {}

    tam = incb.get("eslesmeler") or []
    yakin = incb.get("baglanabilirlik_eslesmeleri") or []
    ifadeler = ks.get("kontrol_ifadeleri") or []

    beyan, oneri, cekince = [], [], []

    # ------------------------------------------------------------------
    # 1. Kimlik: yapı ile bildirilen ad uyuşmuyorsa hiçbir alt beyan
    #    kurulamaz, çünkü bundan sonraki her cümle yapıya dayanır.
    # ------------------------------------------------------------------
    if capraz.get("durum") == "uyumsuz":
        beyan.append(
            "Bildirilen madde adı ile girilen yapı birbiriyle uyuşmamaktadır. "
            "Bu uyuşmazlık giderilmeden madde hakkında beyan kurulamaz.")
        oneri.append("Yapı ile ad arasındaki uyuşmazlığın kaynağı belirlenmeli; "
                     "yapı, numunenin kendi analitik verisinden yeniden kurulmalı.")
        return _paketle(degerlendirme, tarih, DUZEY_BELIRSIZ, beyan, oneri, cekince)

    if capraz.get("durum") == "uyumlu":
        beyan.append(
            "Girilen yapı, bildirilen madde adının referans kaydıyla uyumludur.")
    else:
        cekince.append("Yapı ile ad arasındaki uyum bağımsız olarak "
                       "doğrulanamadı; beyan girilen yapıya dayanır.")

    # ------------------------------------------------------------------
    # 2. Sınıf: tek sınıf atandıysa yazılır. Birden çok sınıf eşleşirse
    #    sınıf beyanı kurulmaz — belirsizliği tek sınıfa indirmek
    #    bulgudan güçlü bir ifade olur.
    # ------------------------------------------------------------------
    if siniflar is None:
        cekince.append("Sınıf ataması bu çalıştırmada yapılmadı.")
    elif len(siniflar) == 1:
        s = siniflar[0]
        beyan.append(
            "Yapı, %s sınıfının çekirdek yapısını taşımaktadır."
            % _sinif_adi(s))
    elif len(siniflar) > 1:
        adlar = ", ".join(_sinif_adi(s) for s in siniflar)
        beyan.append(
            "Yapı birden çok sınıfın çekirdek tanımına uymaktadır (%s); "
            "sınıf ataması tek başına belirleyici değildir." % adlar)
        oneri.append("Sınıf ayrımı için çekirdek yapıyı ayırt eden "
                     "parçalanma deseni incelenmeli.")
    else:
        beyan.append(
            "Yapı, tanımlı sınıf çekirdeklerinden hiçbirine uymamaktadır.")
        cekince.append("Sınıf çekirdeği bulunmaması, maddenin bilinen bir "
                       "sınıfa ait olmadığını göstermez; yalnızca modülde "
                       "tanımlı çekirdeklerle eşleşmediğini gösterir.")

    # ------------------------------------------------------------------
    # 3. Kontrol statüsü. Dallar en güçlü kanıttan en zayıfa doğru ve
    #    birbirini dışlar: ilk sağlanan dal beyanı belirler.
    # ------------------------------------------------------------------
    if tam:
        duzey = DUZEY_TAM
        for e in tam:
            beyan.append(
                "Madde, %s kapsamında %s, Çizelge/Tablo %s altında denetim "
                "altındadır (%s, eşleşme CAS numarası üzerinden)."
                % (e.get("sozlesme", "ilgili sözleşme"), _liste_adi(e),
                   e.get("cizelge") or "?", e.get("baski", "baskı belirtilmemiş")))
        if any(e.get("eslesme_yolu") == "ad" for e in tam):
            cekince.append("Eşleşmelerin bir bölümü ad üzerinden kurulmuştur; "
                           "ad eşlemesi CAS eşlemesinden zayıftır ve eş "
                           "anlamlı adlar yüzünden yanılabilir.")

    elif yakin:
        duzey = DUZEY_YAKIN
        # Aynı listede birden çok akraba kayıt bulunabilir (efedrin ve
        # psödoefedrin gibi); bunlar tek cümlede, çizelgeleri birlikte
        # yazılır, yoksa aynı cümle yineleniyor.
        gruplu = {}
        for e in yakin:
            anahtar = (_liste_adi(e), e.get("baski", "baskı belirtilmemiş"))
            gruplu.setdefault(anahtar, set()).add(e.get("cizelge") or "?")
        for (liste, baski), cizelgeler in gruplu.items():
            beyan.append(
                "Numunenin CAS numarası listedeki kayıtla birebir eşleşmemiş, "
                "ancak aynı bağlanabilirliğe sahip kayıt %s, Çizelge/Tablo %s "
                "altında bulunmuştur (%s). Numune, listelenen maddenin "
                "stereoizomeri, tuzu ya da izotopologu olabilir."
                % (liste, ", ".join(sorted(cizelgeler)), baski))
        beyan.append(
            "Bu biçimlerin denetim kapsamına girip girmediği ilgili mevzuata "
            "göre değerlendirilmelidir; bu değerlendirme hukuki bir "
            "belirlemedir ve burada yapılmamıştır.")
        oneri.append("Numune, listelenen izomerin/tuzun referans standardıyla "
                     "karşılaştırılmalı; gerekiyorsa kiral ayırma uygulanmalı.")

    elif ifadeler:
        duzey = DUZEY_DUZENLEYICI
        beyan.append(
            "Madde, INCB listelerinde bulunmamakla birlikte sorgulanan "
            "düzenleyici kayıtta denetim altında bildirilmiştir (%d beyan)."
            % len(ifadeler))

    else:
        duzey = DUZEY_YOK
        listeler = incb.get("sorgulanan_listeler") or []
        if listeler:
            dokum = "; ".join(
                "%s (%s)" % (l.get("kaynak", l.get("liste")), l.get("baski", "?"))
                for l in listeler)
            beyan.append(
                "Madde, sorgulanan listelerin şu baskılarında kayıtlı "
                "değildir: %s." % dokum)
        else:
            beyan.append("Sorgulanan listelerde kayıt bulunamamıştır.")
        beyan.append(
            "Bu bulgu maddenin yeni ya da denetimsiz olduğunu göstermez. "
            "Ulusal mevzuat sözleşmelerden geniş olabilir ve bir madde "
            "listeye girmeden önce piyasada görülebilir.")
        # Ulusal mevzuat zaten aşağıdaki elle denetim listesinden yazılıyor.
        oneri.append("Madde, denetim altında olmadığı sonucuna varılmadan "
                     "erken uyarı sistemine bildirilmeli.")

    # ------------------------------------------------------------------
    # 4. Analitik öneri: yalnızca verideki belirli bir eksikliğe karşılık
    #    gelen öneri yazılır. Genel geçer yöntem listesi verilmez.
    # ------------------------------------------------------------------
    atanmamis = ozellik.get("atanmamis_stereomerkez_sayisi") or 0
    if atanmamis:
        oneri.append(
            "Yapıda atanmamış %d stereomerkez bulunmaktadır; stereokimya "
            "çözülmeden izomer düzeyinde beyan kurulamaz (kiral ayırma ya da "
            "uygun spektroskopik yöntem gerekir)." % atanmamis)

    if not ks.get("cas_numaralari"):
        cekince.append("Yapı için CAS numarası elde edilemediğinden liste "
                       "eşlemesi yalnızca ad üzerinden yapılabilmiştir.")

    if incb.get("durum") == "sorgulanamadı":
        cekince.append("INCB listeleri bu çalıştırmada sorgulanamadı: %s"
                       % incb.get("aciklama", "neden bildirilmedi"))

    for kaynak in ks.get("elle_kontrol_gerekenler") or []:
        oneri.append("Elle denetlenmesi gereken kayıt: %s" % kaynak)

    return _paketle(degerlendirme, tarih, duzey, beyan, oneri, cekince)


def _paketle(degerlendirme, tarih, duzey, beyan, oneri, cekince):
    return {
        "numune_kodu": degerlendirme.get("numune_kodu"),
        "sorgu_tarihi": tarih,
        "kanit_duzeyi": duzey,
        "beyan": _tekille(beyan),
        "oneriler": _tekille(oneri),
        "cekinceler": _tekille(cekince),
        "rapor_durumu": degerlendirme.get(
            "rapor_durumu", "Uzman incelemesi gerektiren ön değerlendirme"),
    }


def metin(u):
    """Beyanı rapora yazılabilir düz metne çevirir."""
    satir = ["Numune: %s" % (u.get("numune_kodu") or "-"),
             "Sorgu tarihi: %s" % u["sorgu_tarihi"],
             "Kanıt düzeyi: %s" % u["kanit_duzeyi"],
             "",
             "Değerlendirme:"]
    satir += ["  " + b for b in u["beyan"]]
    if u["oneriler"]:
        satir += ["", "Önerilen işlemler:"]
        satir += ["  - " + o for o in u["oneriler"]]
    if u["cekinceler"]:
        satir += ["", "Çekinceler:"]
        satir += ["  - " + c for c in u["cekinceler"]]
    satir += ["", "Rapor durumu: %s" % u["rapor_durumu"]]
    return "\n".join(satir)
