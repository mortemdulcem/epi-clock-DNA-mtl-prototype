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
DUZEY_MATERYAL = "bitkisel materyal/preparat profili uyumlu"

# dogal_materyal.TUR_BITKISEL ile aynı değer. Bu modül yalnızca sözlük
# biçimlendirir ve başka modüle bağımlı değildir; değer burada yinelenir.
TUR_BITKISEL = "bitkisel materyal"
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
    ("ad_yapi_uyumu", "bildirilen madde adı ile yapının uyumunun "
                      "doğrulanması"),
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


def _capraz_durum(capraz):
    """
    Çapraz kontrol durumunu küçük harfe indirir.

    Değerlendirme modülü bu alanı yerine göre 'uyumlu', 'kapsam dışı' ya da
    büyük harfle 'UYUMSUZ' döndürüyor; büyük/küçük harf duyarlı bir
    karşılaştırma uyuşmazlığı kaçırıyordu.
    """
    return str((capraz or {}).get("durum") or "").strip().lower()


def _analitik_durum(analitik, capraz=None):
    """Kimlik koşullarının hangisinin sağlandığını döner."""
    a = analitik or {}
    yontemler = {str(y).strip().upper() for y in (a.get("yontemler") or [])}
    return {
        # Kimlik beyanı maddeyi ADIYLA anar. Bu yüzden adın yapıyla uyumu
        # doğrulanmış olmalıdır: 'kapsam dışı' ya da bilinmeyen bir durumda
        # ad hiç karşılaştırılmamıştır ve beyan kurulamaz. Aksi hâlde
        # "Morfin" adıyla başka bir yapı verildiğinde modül morfin tespit
        # edildiğini yazıyordu.
        "ad_yapi_uyumu": _capraz_durum(capraz) == "uyumlu",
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
                      botanik_inceleme   bitkisel materyalde makroskopik ve
                                         mikroskopik inceleme bulgusu
                    Verilmezse beyan yapı uyumu düzeyinde kalır ve eksik
                    koşullar ileri tetkik olarak yazılır.
    """
    tarih = bugun or datetime.date.today().isoformat()
    ks = degerlendirme.get("kontrol_statusu") or {}
    incb = ks.get("incb") or {}
    capraz = degerlendirme.get("ad_yapi_capraz_kontrolu") or {}
    ozellik = degerlendirme.get("yapidan_hesaplanan_ozellikler") or {}

    # Tek yapıya karşılık gelmeyen kayıtlar kontrol dallarından önce
    # hesaplanır: profili tamamlanmış bir bitkisel materyal, kontrol
    # listesinde kayıtlı bir maddedir ve "eşleşme yok" ile yenilik
    # dalının kurulmasını engellemesi gerekir.
    isaretler = (degerlendirme.get("kontrol_statusu") or {}).get(
        "dogal_materyal_isaretleri") or []
    tam_profil = [m for m in isaretler if m.get("profil_tam")]
    eksik_profil = [m for m in isaretler if not m.get("profil_tam")]

    tam = incb.get("eslesmeler") or []
    yakin = incb.get("baglanabilirlik_eslesmeleri") or []
    ifadeler = ks.get("kontrol_ifadeleri") or []

    beyan, oneri, cekince = [], [], []

    # ------------------------------------------------------------------
    # 1. Kimlik: yapı ile bildirilen ad uyuşmuyorsa hiçbir alt beyan
    #    kurulamaz, çünkü bundan sonraki her cümle yapıya dayanır.
    # ------------------------------------------------------------------
    if _capraz_durum(capraz) == "uyumsuz":
        beyan.append(
            "Bildirilen madde adı ile girilen yapı birbiriyle uyuşmamaktadır. "
            "Bu uyuşmazlık giderilmeden madde hakkında beyan kurulamaz.")
        oneri.append("Yapı ile ad arasındaki uyuşmazlığın kaynağı belirlenmeli; "
                     "yapı, numunenin kendi analitik verisinden yeniden kurulmalı.")
        return _paketle(degerlendirme, tarih, DUZEY_BELIRSIZ, beyan, oneri, cekince)

    kimlik = _analitik_durum(analitik, capraz)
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
        if _capraz_durum(capraz) == "uyumlu":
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

    elif tam_profil:
        duzey = DUZEY_MATERYAL
        for m in tam_profil:
            beyan.append(
                "Madde, %s kapsamında %s, Çizelge %s altında denetim "
                "altındadır; kayıt tek bir kimyasal yapıya karşılık "
                "gelmediği için eşleşme belirteç profili üzerinden "
                "kurulmuştur."
                % (m["sozlesme"], m["ad"], m["cizelge"]))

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
    # 3b. Tek yapıya karşılık gelmeyen kayıtlar: bitkisel materyal ve
    #     preparatlar. Belirteç bileşiğin bulunması materyalin teşhisi
    #     değildir; profilin bütünü ve bitkisel materyalde botanik
    #     inceleme gerekir.
    # ------------------------------------------------------------------
    if isaretler:
        botanik = bool((analitik or {}).get("botanik_inceleme"))

        if tam_profil and botanik:
            for m in tam_profil:
                beyan.append(
                    "Numunenin alkaloit/kannabinoit profili ve botanik "
                    "inceleme bulguları %s kaydıyla (%s) uyumludur: beklenen "
                    "%d belirteçten %d'i saptanmıştır."
                    % (m["ad"], m["botanik"], m["beklenen_belirtec_sayisi"],
                       m["bulunan_belirtec_sayisi"]))
                beyan.append("Ayırıcı değerlendirme: %s" % m["ayirici_degerlendirme"])
        elif tam_profil:
            for m in tam_profil:
                # Bitkisel materyalde teşhis botanik incelemeye dayanır;
                # preparat ve ara hammaddede baskın alkaloidin tayinine.
                if m["tur"] == TUR_BITKISEL:
                    dayanak = ("Bitkisel materyalde kimlik beyanı botanik "
                               "incelemeye dayandığı için")
                else:
                    dayanak = ("Preparat kaydında derece ataması baskın "
                               "alkaloidin tayinine dayandığı için")
                beyan.append(
                    "Numunede saptanan belirteçler %s kaydının beklenen "
                    "profiliyle uyumludur (%d/%d belirteç). %s bu bulgu tek "
                    "başına teşhis oluşturmaz."
                    % (m["ad"], m["bulunan_belirtec_sayisi"],
                       m["beklenen_belirtec_sayisi"], dayanak))
                oneri.append("%s için gereken: %s." % (m["ad"], m["gereken_inceleme"]))

        for m in eksik_profil:
            beyan.append(
                "Saptanan belirteç %s kaydını akla getirmekle birlikte "
                "beklenen profilin %d/%d'i bulunmuştur; bu bulgu materyali "
                "göstermeye yetmez."
                % (m["ad"], m["bulunan_belirtec_sayisi"],
                   m["beklenen_belirtec_sayisi"]))
            oneri.append(
                "%s olasılığını değerlendirmek için profilin tamamı "
                "aranmalı: %s." % (m["ad"], ", ".join(
                    b["ad"] for b in m["bulunan_belirtecler"]) or "-"))
            cekince.append("Ayırıcı değerlendirme (%s): %s"
                           % (m["ad"], m["ayirici_degerlendirme"]))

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
