"""
Bir yapının uluslararası/ulusal kontrol altında olup olmadığını yayımlanmış
kayıtlardan sorgular.

Sorgu yapı üzerinden yapılır: SMILES -> InChIKey -> PubChem bileşik kaydı ->
PUG-View "Regulatory Information". Ad üzerinden değil, çünkü ad eşleşmesi
yanlış maddeyi getirebilir.

INCB'nin dört kontrol listesi (Sarı, Yeşil, Kırmızı ve 2025 yeni madde
bildirimi) incb_listeleri modülü üzerinden yerel olarak sorgulanır. Eşleme
önce CAS numarasıyla, CAS yoksa ad ve eş anlamlılarla denenir; hangi yolla
eşleştiği raporda belirtilir, çünkü ad eşlemesi CAS eşlemesinden zayıftır.

Raporlama kuralı: kayıt bulunamaması "yeni madde" anlamına gelmez. Modül
hangi kaynaklara, hangi tarihte bakıldığını ve hangilerine bakılamadığını
bildirir. Açık madde listesi yayımlamayan kayıtlar (EU Erken Uyarı Sistemi /
EUDA, UNODC Erken Uyarı Danışmanlığı ve ulusal listeler) elle kontrol
gerektiren kaynaklar olarak raporda listelenir.
"""
import datetime
import json
import os
import re
import urllib.parse
import urllib.request

from rdkit import Chem, RDLogger

try:
    from . import dogal_materyal
except ImportError:
    import sys as _s
    _b = os.path.dirname(os.path.abspath(__file__))
    if _b not in _s.path:
        _s.path.insert(0, _b)
    import dogal_materyal

try:
    from . import incb_listeleri
except ImportError:
    # Bu dosya adli_degerlendirme tarafından paket dışında, doğrudan dosya
    # yolundan yüklenebiliyor; o durumda göreli içe aktarma çalışmaz ve
    # modules dizini sys.path'te olmayabilir.
    import sys as _sys
    _burasi = os.path.dirname(os.path.abspath(__file__))
    if _burasi not in _sys.path:
        _sys.path.insert(0, _burasi)
    import incb_listeleri

RDLogger.DisableLog('rdApp.*')

PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest"
ZAMAN_ASIMI = 30

# Açık madde listesi yayımlamadıkları için elle kontrol gerektiren kayıtlar.
# INCB listeleri bu listeden çıkarılmıştır: incb_listeleri modülüyle yerel
# olarak sorgulanırlar.
ELLE_KONTROL = [
    "EU Erken Uyarı Sistemi / EUDA yeni psikoaktif madde kayıtları",
    "UNODC Erken Uyarı Danışmanlığı (EWA) NPS portalı",
    "Ulusal kontrol listesi ve ilgili mevzuat (Türkiye: TUBİM ve ilgili "
    "Bakanlık kararları)",
]

_CAS_DESENI = re.compile(r"^\d{2,7}-\d{2}-\d$")

# Kontrol beyanı sayılan ifadeler. Düzenleyici bölümdeki her metin kontrol
# beyanı değildir; yalnızca açıkça çizelge bildiren ifadeler sayılır.
_KONTROL_DESENI = re.compile(
    r"\b(schedule[sd]?\s+[IV]+\b|controlled substance|narcotic schedule|"
    r"psychotropic schedule)", re.I)


class SorguBasarisiz(RuntimeError):
    """Kayıt sorgulanamadı; bu, kontrol altında olmadığı anlamına gelmez."""


def _getir(url):
    istek = urllib.request.Request(url, headers={"User-Agent": "epiclock-forensic/1.0"})
    with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as y:
        return json.loads(y.read().decode("utf-8"))


def inchikey(smiles):
    mol = Chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        raise ValueError("SMILES çözümlenemedi.")
    return Chem.MolToInchiKey(mol)


def cid_bul(smiles):
    """Yapıyı InChIKey üzerinden PubChem bileşik kaydına bağlar."""
    anahtar = inchikey(smiles)
    url = "%s/pug/compound/inchikey/%s/cids/JSON" % (
        PUBCHEM, urllib.parse.quote(anahtar))
    try:
        d = _getir(url)
    except Exception as hata:
        raise SorguBasarisiz("PubChem sorgusu başarısız: %s" % hata)
    cids = d.get("IdentifierList", {}).get("CID", [])
    return (cids[0] if cids else None), anahtar


def _duzenleyici_ifadeler(cid):
    url = "%s/pug_view/data/compound/%d/JSON?heading=Regulatory+Information" % (PUBCHEM, cid)
    try:
        d = _getir(url)
    except Exception:
        return []                                  # bölüm yoksa 404 döner
    bulunan = []

    def gez(bolumler):
        for b in bolumler:
            for bilgi in b.get("Information", []):
                sw = bilgi.get("Value", {}).get("StringWithMarkup")
                if not sw:
                    continue
                metin = sw[0].get("String", "").strip()
                if _KONTROL_DESENI.search(metin):
                    bulunan.append({
                        "ifade": metin,
                        "atif": bilgi.get("Reference") or [],
                    })
            gez(b.get("Section", []))

    gez(d.get("Record", {}).get("Section", []))
    return bulunan


def _gonder(url, veri):
    istek = urllib.request.Request(
        url, data=urllib.parse.urlencode(veri).encode("utf-8"),
        headers={"User-Agent": "epiclock-forensic/1.0"})
    with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as y:
        return json.loads(y.read().decode("utf-8"))


def baglanabilirlik_cidleri(smiles, en_fazla=40):
    """
    Aynı bağlanabilirliğe sahip PubChem kayıtlarını döner: stereoizomerler,
    tuzlar ve izotopologlar.

    Gerekçesi şu: INCB listeleri maddeyi tek bir CAS numarasıyla, çoğu kez
    tek bir stereoizomer ya da serbest baz biçimiyle kaydeder. Numunenin
    CAS'ı listedeki kayıttan farklıysa tam eşleme ıskalar ve kontrollü bir
    madde kontrolsüz görünür. Örnek: efedrin listede 299-42-3 ile geçer,
    bir başka stereoizomeri 321-97-1 taşır.
    """
    url = ("%s/pug/compound/fastidentity/smiles/cids/JSON"
           "?identity_type=same_connectivity" % PUBCHEM)
    try:
        d = _gonder(url, {"smiles": smiles})
    except Exception:
        return []
    return d.get("IdentifierList", {}).get("CID", [])[:en_fazla]


def cas_toplu(cidler):
    """Birden çok CID'in eş anlamlılarını tek istekte alır ve CAS'ları döner."""
    if not cidler:
        return []
    url = "%s/pug/compound/cid/synonyms/JSON" % PUBCHEM
    try:
        d = _gonder(url, {"cid": ",".join(str(c) for c in cidler)})
    except Exception:
        return []
    cikti = []
    for bilgi in d.get("InformationList", {}).get("Information", []):
        cikti.extend(_cas_numaralari(bilgi.get("Synonym", [])))
    return sorted(set(cikti))


def es_anlamlilar(cid):
    """PubChem eş anlamlı adlarını döner. CAS numaraları da bu listede gelir."""
    url = "%s/pug/compound/cid/%d/synonyms/JSON" % (PUBCHEM, cid)
    try:
        d = _getir(url)
    except Exception:
        return []
    bilgi = d.get("InformationList", {}).get("Information", [])
    return bilgi[0].get("Synonym", []) if bilgi else []


def _cas_numaralari(adlar):
    return [a for a in adlar if _CAS_DESENI.match(a.strip())]


def incb_kaydi(cas_listesi=(), adlar=()):
    """
    INCB listelerinde kayıt arar.

    Önce CAS numarasıyla tam eşleşme denenir. Bulunamazsa ad ve eş
    anlamlılarla aranır; ad eşlemesi daha zayıf olduğu için her sonuçta
    hangi yolla eşleştiği ('cas' ya da 'ad') belirtilir. Ad eşlemesinde
    üç harften kısa adlar atlanır, çünkü kimyasal ad alanları içinde
    rastgele eşleşme üretirler.
    """
    try:
        kayitlar = incb_listeleri.tum_kayitlar()
    except Exception as hata:                      # belgeler yoksa
        return {"durum": "sorgulanamadı", "aciklama": str(hata), "eslesmeler": []}

    hedef_cas = {c.strip() for c in cas_listesi if c}
    eslesmeler, gorulen = [], set()

    for k in kayitlar:
        if k.get("cas") and k["cas"] in hedef_cas:
            anahtar = (k["liste"], k.get("ids_kodu") or k.get("ad"), k.get("cizelge"))
            if anahtar in gorulen:
                continue
            gorulen.add(anahtar)
            eslesmeler.append(dict(k, eslesme_yolu="cas"))

    if not eslesmeler:
        aranacak = [a.strip().lower() for a in adlar if a and len(a.strip()) >= 3]
        for k in kayitlar:
            liste_adlari = [str(k.get(a, "")).lower()
                            for a in ("ad", "inn", "diger_adlar")]
            for ad in aranacak:
                if any(ad == x or ad in re.split(r"[;,/]\s*", x)
                       for x in liste_adlari if x):
                    anahtar = (k["liste"], k.get("ids_kodu") or k.get("ad"),
                               k.get("cizelge"))
                    if anahtar in gorulen:
                        break
                    gorulen.add(anahtar)
                    eslesmeler.append(dict(k, eslesme_yolu="ad",
                                           eslesen_ad=ad))
                    break

    bilgi = incb_listeleri.ozet()
    return {
        "durum": "kayıt bulundu" if eslesmeler else "bu listelerde kayıt yok",
        "eslesmeler": eslesmeler,
        "sorgulanan_listeler": [
            {"liste": a, "kaynak": d.get("kaynak"), "baski": d.get("baski"),
             "sozlesme": d.get("sozlesme"), "kayit_sayisi": d.get("toplam")}
            for a, d in bilgi.items() if "hata" not in d
        ],
    }


def kontrol_statusu(smiles, sorgu_tarihi=None):
    """
    Yapının kontrol statüsünü sorgular.

    Döner: durum ("kontrol kaydı bulundu" / "sorgulanan kaynaklarda kayıt
    bulunamadı" / "sorgulanamadı"), bulunan ifadeler ve atıfları, sorgulanan
    ve elle kontrol gerektiren kaynaklar, sorgu tarihi.
    """
    tarih = sorgu_tarihi or datetime.date.today().isoformat()
    temel = {
        "sorgu_tarihi": tarih,
        "sorgulanan_kaynak": "PubChem PUG-View, Regulatory Information "
                             "(DEA ve ilgili düzenleyici kayıtlar) ve "
                             "INCB Sarı, Yeşil, Kırmızı listeleri",
        "elle_kontrol_gerekenler": list(ELLE_KONTROL),
        "yorum_kurali": "Sorgulanan kaynaklarda kayıt bulunmaması, maddenin "
                        "yeni veya kontrolsüz olduğunu göstermez; yalnızca "
                        "bu kaynaklarda bu tarihte bulunmadığını gösterir.",
    }
    try:
        cid, anahtar = cid_bul(smiles)
    except (ValueError, SorguBasarisiz) as hata:
        temel.update({"durum": "sorgulanamadı", "aciklama": str(hata)})
        return temel

    temel["inchikey"] = anahtar
    temel["pubchem_cid"] = cid
    if cid is None:
        # Yapı PubChem'de yok; INCB listelerine CAS'sız bakılamaz, yalnızca
        # çağıranın verdiği adlarla bakılabilir. Bu durumda ad eşlemesi de
        # yapılmaz: elde ad yoktur.
        temel.update({
            "durum": "sorgulanan kaynaklarda kayıt bulunamadı",
            "aciklama": "Yapı PubChem'de bir bileşik kaydıyla eşleşmedi, bu "
                        "yüzden CAS numarası üzerinden INCB listeleri "
                        "sorgulanamadı. Elle kontrol gereken kayıtlar ve "
                        "INCB listeleri ad üzerinden ayrıca taranmalıdır.",
            "kontrol_ifadeleri": [],
            "incb": {"durum": "sorgulanamadı",
                     "aciklama": "CAS numarası elde edilemedi.",
                     "eslesmeler": []},
        })
        return temel

    adlar = es_anlamlilar(cid)
    cas_listesi = _cas_numaralari(adlar)
    temel["cas_numaralari"] = cas_listesi
    incb = incb_kaydi(cas_listesi, adlar[:40])

    # Tam eşleme ıskaladıysa aynı bağlanabilirlikteki kayıtların CAS'ları
    # denenir. Bu daha zayıf bir eşlemedir: numune listedeki maddenin
    # stereoizomeri, tuzu ya da izotopologu olabilir. Tuz ve izomerlerin
    # denetim kapsamına girip girmediği hukuki bir belirlemedir, bu yüzden
    # burada karar verilmez; bulgu ayrı bir düzey olarak işaretlenir.
    if not incb["eslesmeler"]:
        akraba = baglanabilirlik_cidleri(smiles)
        akraba = [c for c in akraba if c != cid]
        if akraba:
            akraba_cas = [c for c in cas_toplu(akraba) if c not in cas_listesi]
            yakin = incb_kaydi(akraba_cas, [])
            if yakin["eslesmeler"]:
                for e in yakin["eslesmeler"]:
                    e["eslesme_yolu"] = "ayni_baglanabilirlik"
                incb["baglanabilirlik_eslesmeleri"] = yakin["eslesmeler"]
                incb["baglanabilirlik_notu"] = (
                    "Numunenin CAS numarası listedeki kayıtla birebir "
                    "eşleşmedi, ancak aynı bağlanabilirliğe sahip bir kayıt "
                    "listede bulundu. Numune listedeki maddenin stereoizomeri, "
                    "tuzu ya da izotopologu olabilir. Bu biçimlerin denetim "
                    "kapsamına girip girmediği ilgili mevzuata göre "
                    "değerlendirilmelidir; modül bu konuda karar vermez.")
                incb["incelenen_akraba_kayit"] = len(akraba)
    temel["incb"] = incb

    ifadeler = _duzenleyici_ifadeler(cid)
    temel["kontrol_ifadeleri"] = ifadeler

    # Karar: iki kaynaktan herhangi birinde kayıt varsa madde kontrol
    # altındadır. INCB listesi sözleşme kaynaklı olduğu için PubChem'de
    # düzenleyici beyan bulunmasa da tek başına yeterlidir.
    # Sorgulanan yapı bir bitkisel materyalin belirteç bileşiği olabilir.
    # Bu kayıtlar tek yapıya karşılık gelmediği için CAS eşlemesiyle
    # bulunamazlar; belirteç üzerinden işaret edilirler. İşaret teşhis
    # değildir ve ayrı bir alanda, kendi çekincesiyle taşınır.
    materyal = dogal_materyal.belirtec_ile(cas_listesi)
    if materyal:
        temel["dogal_materyal_isaretleri"] = materyal
        temel["dogal_materyal_notu"] = (
            "Sorgulanan bileşik, tek yapıya karşılık gelmeyen bir ya da daha "
            "çok kontrol kaydının belirteç bileşiğidir. Belirtecin bulunması "
            "materyalin teşhisi değildir: materyali gösteren şey beklenen "
            "profilin bütünü ve bitkisel materyalde botanik incelemedir.")

    yakin_eslesme = incb.get("baglanabilirlik_eslesmeleri") or []
    if ifadeler or incb["eslesmeler"] or yakin_eslesme:
        nerede = []
        if ifadeler:
            nerede.append("PubChem düzenleyici kaydı")
        for e in list(incb["eslesmeler"]) + list(yakin_eslesme):
            nerede.append("%s, Çizelge/Tablo %s (%s eşlemesi)"
                          % (e.get("kaynak", e["liste"]), e.get("cizelge") or "?",
                             e["eslesme_yolu"]))
        temel.update({
            "durum": ("kontrol kaydı bulundu" if (ifadeler or incb["eslesmeler"])
                      else "aynı bağlanabilirlikte kontrol kaydı bulundu"),
            "kontrol_kaynaklari": nerede,
            "aciklama": "Yapı, sorgulanan kayıtlarda kontrol altında "
                        "bildirilmiştir. Numunenin bulunduğu ülkenin mevzuatı "
                        "ayrıca kontrol edilmelidir.",
        })
    else:
        temel.update({
            "durum": "sorgulanan kaynaklarda kayıt bulunamadı",
            "aciklama": "Yapı bileşik kaydıyla eşleşti ancak ne PubChem "
                        "düzenleyici kaydında ne INCB listelerinde kontrol "
                        "beyanı bulunamadı. Bu bulgu maddenin denetimsiz "
                        "olduğunu göstermez; elle kontrol gereken kayıtlar "
                        "taranmalıdır.",
        })
    return temel
