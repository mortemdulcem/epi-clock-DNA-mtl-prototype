"""
Bir yapının uluslararası/ulusal kontrol altında olup olmadığını yayımlanmış
kayıtlardan sorgular.

Sorgu yapı üzerinden yapılır: SMILES -> InChIKey -> PubChem bileşik kaydı ->
PUG-View "Regulatory Information". Ad üzerinden değil, çünkü ad eşleşmesi
yanlış maddeyi getirebilir.

Raporlama kuralı: kayıt bulunamaması "yeni madde" anlamına gelmez. Modül
hangi kaynaklara, hangi tarihte bakıldığını ve hangilerine bakılamadığını
bildirir. Programatik olarak sorgulanamayan kayıtlar (EU Erken Uyarı
Sistemi / EUDA, INCB Sarı Liste, UNODC Erken Uyarı Danışmanlığı ve ulusal
listeler) açık madde listesi yayımlamadıkları için elle kontrol gerektiren
kaynaklar olarak raporda listelenir.
"""
import datetime
import json
import os
import re
import urllib.parse
import urllib.request

from rdkit import Chem, RDLogger

RDLogger.DisableLog('rdApp.*')

PUBCHEM = "https://pubchem.ncbi.nlm.nih.gov/rest"
ZAMAN_ASIMI = 30

# Programatik olarak sorgulanamayan, elle kontrol gerektiren kayıtlar.
ELLE_KONTROL = [
    "EU Erken Uyarı Sistemi / EUDA yeni psikoaktif madde kayıtları",
    "INCB Sarı Liste (uluslararası denetim altındaki uyuşturucu maddeler)",
    "INCB Yeşil Liste (psikotrop maddeler)",
    "UNODC Erken Uyarı Danışmanlığı (EWA) NPS portalı",
    "Ulusal kontrol listesi ve ilgili mevzuat",
]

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
                             "(DEA ve ilgili düzenleyici kayıtlar)",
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
        temel.update({
            "durum": "sorgulanan kaynaklarda kayıt bulunamadı",
            "aciklama": "Yapı PubChem'de bir bileşik kaydıyla eşleşmedi. "
                        "Elle kontrol gereken kayıtlar ayrıca taranmalıdır.",
            "kontrol_ifadeleri": [],
        })
        return temel

    ifadeler = _duzenleyici_ifadeler(cid)
    if ifadeler:
        temel.update({
            "durum": "kontrol kaydı bulundu",
            "kontrol_ifadeleri": ifadeler,
            "aciklama": "Yapı, sorgulanan kayıtta kontrol altında bildirilmiştir. "
                        "Numunenin bulunduğu ülkenin mevzuatı ayrıca kontrol edilmelidir.",
        })
    else:
        temel.update({
            "durum": "sorgulanan kaynaklarda kayıt bulunamadı",
            "kontrol_ifadeleri": [],
            "aciklama": "Yapı bileşik kaydıyla eşleşti ancak düzenleyici kontrol "
                        "beyanı bulunamadı. Elle kontrol gereken kayıtlar taranmalıdır.",
        })
    return temel
