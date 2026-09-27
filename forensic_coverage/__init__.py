# -*- coding: utf-8 -*-
"""forensic_coverage — adli analitik kapsam genisletme paketi.

EPiClock v4.0 platformuna katkisal eklenti. Mevcut modulleri degistirmez,
ice aktarmayi zorunlu kilmaz, bulamadiginda hata vermez.

Kapsam acigi cozumlemesinin on iki gereksinimi (KA-01..KA-12) modul basina
birebir karsilanir; asagidaki KA_MODULES haritasi bu eslemenin makine
tarafindan dogrulanabilir kaydidir.
"""
__version__ = "0.1.0"

#: Gereksinim kimligi -> (modul adi, islev tanimi)
KA_MODULES = {
    "KA-01": ("crm_registry",
              "Sertifikali referans madde bulunabilirligi; satin alinacaklar listesi"),
    "KA-02": ("panel_coverage",
              "Immunoassay kapsam degerlendirmesi (uretici beyanindan)"),
    "KA-03": ("metabolite_rules",
              "Faz I/II metabolit ongorusu (12 biyotransformasyon)"),
    "KA-04": ("accurate_mass",
              "Dogru kutle, adduct m/z, izotop zarfi, RDBE"),
    "KA-05": ("retention_time",
              "Alikonma zamani kestirimi (laboratuvarin kendi standartlariyla kalibre edilir)"),
    "KA-06": ("physchem",
              "Fizikokimyasal/ADME betimleyiciler; matris onerisi"),
    "KA-07": ("matrix_stability",
              "Matris ve postmortem kararliligi; matris siralamasi"),
    "KA-08": ("detection_window",
              "Saptama penceresi (tek bolmeli farmakokinetik)"),
    "KA-09": ("legal_status",
              "Varyant basina yasal statu ve raporlama yukumlulugu"),
    "KA-10": ("emergence_prior",
              "Piyasada belirme olasiligi siralamasi"),
    "KA-11": ("suspect_screening",
              "HRMS supheli tarama listesi; paketin kapanis halkasi"),
    "KA-12": ("uncertainty",
              "Olcum belirsizligi butcesi (ISO/IEC 17025 yaklasimi)"),
}

#: Yardimci modul (gereksinim karsiligi yok)
HELPER_MODULES = {
    "integration": "Markush kural motoru ve anomali toplulugu ile koprü",
}


def coverage_report():
    """KA-01..KA-12 kapsamini ice aktarmayi deneyerek dogrular.

    Donen sozluk: {KA kimligi: (modul adi, ice aktarilabilir mi, islev tanimi)}
    Tum ikinci degerler True ise paket eksiksizdir.
    """
    import importlib
    out = {}
    for ka, (mod, desc) in sorted(KA_MODULES.items()):
        try:
            importlib.import_module(f"{__name__}.{mod}")
            ok = True
        except Exception:
            ok = False
        out[ka] = (mod, ok, desc)
    return out


def assert_complete():
    """Eksik modul varsa ImportError yukseltir; CI icin uygundur."""
    rep = coverage_report()
    missing = [f"{k} ({v[0]})" for k, v in rep.items() if not v[1]]
    if missing:
        raise ImportError("forensic_coverage eksik modul: " + ", ".join(missing))
    return len(rep)
