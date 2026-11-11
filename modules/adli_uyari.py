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

# SWGDRUG sınıflandırmasında A kategorisi: yapıya özgü bilgi veren, kimlik
# tayini için tek başına yeterli sayılan teknikler.
DOGRULAYICI_YONTEM = {
    "GC-MS", "LC-MS/MS", "LC-MS", "LC-HRMS", "GC-MS/MS", "NMR",
    "FTIR", "IR", "RAMAN", "X-RAY", "XRD",
}

# Kimlik beyanı için gereken üç koşul. Üçü birden sağlanmadan "tespit
# edilmiştir" denmez; eksik olan, önerilere ne yapılacağı olarak yazılır.
KIMLIK_KOSULLARI = (
    ("dogrulayici_yontem", "yapıya özgü doğrulayıcı analiz (GC-MS, LC-HRMS "
                           "veya NMR)"),
    ("referans_standart", "sertifikalı referans standart ile karşılaştırma"),
    ("spektral_eslesme", "alıkonma zamanı ve spektrum uyumunun kayda geçmesi"),
)

# Yenilik beyanı için gereken dış kaynak sorguları. Kontrol listelerinde
# bulunmamak tek başına yenilik göstermez; bildirim veritabanları ve
# literatür de sorgulanmış ve negatif olmalıdır.
YENILIK_KOSULLARI = (
    ("ewa_kontrolu", "UNODC Erken Uyarı Danışmanlığı (EWA) NPS portalı"),
    ("euda_kontrolu", "EU Erken Uyarı Sistemi / EUDA kayıtları"),
    ("literatur_taramasi", "bilimsel literatür taraması"),
)


def _analitik_durum(analitik):
    """Kimlik koşullarının hangisinin sağlandığını döner."""
    a = analitik or {}
    yontemler = {str(y).strip().upper() for y in (a.get("yontemler") or [])}
    return {
        "dogrulayici_yontem": bool(yontemler & DOGRULAYICI_YONTEM),
        "referans_standart": bool(a.get("referans_standart")),
        "spektral_eslesme": bool(a.get("spektral_eslesme")),
        "yontemler": sorted(yontemler),
    }


def _negatif(deger):
    """Dış kaynak sorgusu yapılmış ve kayıt bulunamamış mı."""
    return str(deger or "").strip().lower() in ("negatif", "kayit yok",
                                                "kayıt yok", "bulunamadi",
                                                "bulunamadı")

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


def uyari(degerlendirme, siniflar=None, analitik=None, bugun=None):
    """
    degerlendirme : adli_degerlendirme.degerlendir() çıktısı
    siniflar      : markush_matcher.classify() çıktısı (liste) ya da None
    analitik      : numunenin analitik verisi; beyanın hangi güçte
                    kurulabileceğini belirler. Alanlar:
                      yontemler          uygulanan teknikler, örn. ["GC-MS"]
                      referans_standart  karşılaştırılan referans standart
                      spektral_eslesme   spektrum ve alıkonma zamanı uyumu
                      ewa_kontrolu       UNODC EWA sorgusu sonucu
                      euda_kontrolu      EUDA sorgusu sonucu
                      literatur_taramasi literatür taraması sonucu
                    Verilmezse beyan yapı uyumu düzeyinde kalır ve eksik
                    koşullar ileri tetkik olarak yazılır.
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

    kimlik = _analitik_durum(analitik)
    eksik_kimlik = [etiket for alan, etiket in KIMLIK_KOSULLARI
                    if not kimlik[alan]]

    kimlik_duzeyi = ("analitik olarak doğrulanmış kimlik" if not eksik_kimlik
                     else "yapı uyumu (analitik doğrulama kayda geçmemiş)")
    if not eksik_kimlik:
        # Üç koşul da sağlandı: kimlik beyanı analitik veriye dayanıyor.
        beyan.append(
            "Numunede %s tespit edilmiştir. Kimlik tayini %s ile yapılmış, "
            "sertifikalı referans standart ile karşılaştırılmış ve spektrum "
            "uyumu kayda geçmiştir."
            % (degerlendirme.get("referans_madde") or "bildirilen madde",
               ", ".join(kimlik["yontemler"])))
    else:
        if capraz.get("durum") == "uyumlu":
            beyan.append(
                "Girilen yapı, bildirilen madde adının referans kaydıyla "
                "uyumludur. Kimlik beyanı için gereken analitik koşullar "
                "henüz kayda geçmemiştir.")
        else:
            cekince.append("Yapı ile ad arasındaki uyum bağımsız olarak "
                           "doğrulanamadı; beyan girilen yapıya dayanır.")
        for etiket in eksik_kimlik:
            oneri.append("Kimlik beyanı için gereken: %s." % etiket)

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
        # Yenilik beyanı, kontrol listelerinde bulunmamakla kurulmaz: bildirim
        # veritabanları ve literatür de sorgulanmış ve negatif olmalıdır.
        a = analitik or {}
        eksik_yenilik = [etiket for alan, etiket in YENILIK_KOSULLARI
                         if not _negatif(a.get(alan))]
        if not eksik_yenilik:
            beyan.append(
                "Madde, kontrol listelerinin yanı sıra UNODC EWA ve EUDA "
                "kayıtlarında ve bilimsel literatürde de bulunamamıştır. "
                "Bu bulgularla madde, daha önce bildirilmemiş yeni bir "
                "psikoaktif madde olarak değerlendirilmiştir.")
            beyan.append(
                "Yenilik, sorgulanan kaynakların kapsamıyla sınırlı bir "
                "niteleme olup maddenin ilk kez üretildiğini göstermez.")
            oneri.append("Madde, yeni psikoaktif madde olarak UNODC EWA ve "
                         "EUDA erken uyarı sistemlerine bildirilmeli.")
            oneri.append("Tam yapı aydınlatması için NMR ve yüksek "
                         "çözünürlüklü kütle spektrometrisi ile element "
                         "bileşimi tayini yapılmalı.")
        else:
            beyan.append(
                "Bu bulgu maddenin yeni ya da denetimsiz olduğunu göstermez. "
                "Ulusal mevzuat sözleşmelerden geniş olabilir ve bir madde "
                "listeye girmeden önce piyasada görülebilir.")
            for etiket in eksik_yenilik:
                oneri.append("Yenilik beyanı için sorgulanması gereken: %s."
                             % etiket)
            # Yenilik kurulduğunda bildirim önerisi yukarıda daha güçlü
            # biçimde yazıldığı için burada yinelenmez.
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
            "çözülmeden izomer düzeyinde beyan kurulamaz. Kiral kolon "
            "kromatografisi (kiral HPLC/GC) ya da NMR ile mutlak "
            "konfigürasyon tayini gerekir." % atanmamis)

    if duzey == DUZEY_YAKIN:
        oneri.append(
            "İzomer/tuz ayrımı için kiral kolon kromatografisi ve, tuz "
            "biçiminin saptanması için karşıt iyon analizi (iyon "
            "kromatografisi ya da elementel analiz) uygulanmalı.")

    if not ks.get("cas_numaralari"):
        cekince.append("Yapı için CAS numarası elde edilemediğinden liste "
                       "eşlemesi yalnızca ad üzerinden yapılabilmiştir.")

    if incb.get("durum") == "sorgulanamadı":
        cekince.append("INCB listeleri bu çalıştırmada sorgulanamadı: %s"
                       % incb.get("aciklama", "neden bildirilmedi"))

    for kaynak in ks.get("elle_kontrol_gerekenler") or []:
        oneri.append("Elle denetlenmesi gereken kayıt: %s" % kaynak)

    # Uygulanmış bir yöntemi yeniden önermek raporu zayıflatır.
    oneri = _uygulananlari_ayikla(oneri, kimlik["yontemler"])

    return _paketle(degerlendirme, tarih, duzey, beyan, oneri, cekince,
                    kimlik_duzeyi)


def _uygulananlari_ayikla(oneri, yontemler):
    if not yontemler:
        return oneri
    cikti = []
    for o in oneri:
        # öneri yalnızca zaten uygulanmış yöntemleri anıyorsa düşürülür
        anilan = {y for y in DOGRULAYICI_YONTEM if y in o.upper()}
        if anilan and anilan <= set(yontemler):
            continue
        cikti.append(o)
    return cikti


def _paketle(degerlendirme, tarih, duzey, beyan, oneri, cekince,
             kimlik_duzeyi="değerlendirilmedi"):
    return {
        "numune_kodu": degerlendirme.get("numune_kodu"),
        "sorgu_tarihi": tarih,
        "kimlik_duzeyi": kimlik_duzeyi,
        "kontrol_duzeyi": duzey,
        "kanit_duzeyi": duzey,          # geriye dönük uyumluluk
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
             "Kimlik düzeyi: %s" % u.get("kimlik_duzeyi", "-"),
             "Kontrol düzeyi: %s" % u.get("kontrol_duzeyi", u["kanit_duzeyi"]),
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
