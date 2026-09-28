# -*- coding: utf-8 -*-
"""forensic_coverage — adli analitik kapsam genisletme paketi.

Adli toksikolojide tarama panelinin kapsamini genisletmeye yonelik, birbirini
tamamlayan on sekiz bilesen. Zorunlu dis bagimlilik yoktur (yalnizca Python
standart kutuphanesi); RDKit kuruluysa bazi modullerde ek yollar acilir.
"""
__version__ = "0.2.0"

#: Bilesen haritasi: KA kodu -> (modul, kisa islev)
KA_MODULES = {
    "KA-01": ("crm_registry", "Sertifikalı referans madde bulunabilirliği ve doğrulama düzeyi"),
    "KA-02": ("panel_coverage", "İmmünoassay panel kapsamı ve 'panele ekle' kararı"),
    "KA-03": ("metabolite_rules", "Faz I/II biyotransformasyon ürünlerinin öngörüsü"),
    "KA-04": ("accurate_mass", "Doğru kütle, adduct m/z ve izotop zarfı"),
    "KA-05": ("retention_time", "Alıkonma zaman penceresi kestirimi"),
    "KA-06": ("physchem", "Fizikokimyasal betimleyicilerden matris seçimi"),
    "KA-07": ("matrix_stability", "Matris ve postmortem kararlılık değerlendirmesi"),
    "KA-08": ("detection_window", "Farmakokinetikten saptama penceresi"),
    "KA-09": ("legal_status", "Mevzuat durumu ve denetim listesi karşılaştırması"),
    "KA-10": ("emergence_prior", "Adayların piyasada belirme olasılığına göre sıralanması"),
    "KA-11": ("suspect_screening", "Makine tarafından okunabilir şüpheli tarama listesi"),
    "KA-12": ("uncertainty", "Ölçüm belirsizliği bütçesi"),
    "KA-13": ("hrms_ingest", "Ham HRMS koşusunun içe alınması (ölçülen pik listesi)"),
    "KA-14": ("peak_matching", "Hedef-ölçüm eşleştirmesi ve tanımlama güven düzeyi"),
    "KA-15": ("method_export", "Dahil etme listesi ve görev-döngüsü çizelgesi"),
    "KA-16": ("fragmentation", "Aday ürün iyonları ve çarpışma enerjisi önerisi"),
    "KA-17": ("spectral_match", "Spektral kütüphane eşleştirmesi (kosinüs/değiştirilmiş)"),
    "KA-18": ("duration_calibration", "Kapılı kullanım süresi kalibrasyon çerçevesi"),
}
