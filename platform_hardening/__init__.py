# -*- coding: utf-8 -*-
"""platform_hardening — EPiClock altyapi saglamlastirma paketi.

Veri tabani ve sistem mimarisi incelemesinde belirlenen muhendislik
bulgularini KATKISAL olarak kapatir: mevcut modullere dokunmaz, yalnizca
dogrudan kullanilabilecek guvenli karsiliklarini saglar. Sifir dis bagimlilik.
"""
__version__ = "0.1.0"

B_FINDINGS = {
    "B-01": ("config_guard",    "Baslangicta zorunlu yapilandirma denetimi (fail-fast)"),
    "B-03": ("identity_vault",  "Kimlik alanlari icin anahtarli takma adlandirma"),
    "B-04": ("http_client",     "Ustel geri cekilme ile idempotent yeniden deneme"),
    "B-05": ("safe_ledger",     "Eszamanli-guvenli denetim defteri ve ozet zinciri"),
    "B-06": ("http_client",     "Onbellek yaslanma politikasi (fetched_at + TTL)"),
    "B-07": ("source_policy",   "Lisans gerektiren uc noktalarin kapiya baglanmasi"),
    "B-08": ("source_policy",   "Basvuru gerektiren kaynagin acikca isaretlenmesi"),
    "B-09": ("http_client",     "Yanit sinirinda hafif sema dogrulamasi"),
}
