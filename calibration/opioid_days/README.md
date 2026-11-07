# Opioid kullanım süresi ve doz kalibrasyonu (GSE151485)

Veri: GEO GSE151485 (tükürük, Illumina EPIC), Sandoval-Sierra ve ark. 2020, Clin Epigenetics 12:76, doi:10.1186/s13148-020-00868-8.
33 opioid-naif yetişkin; diş cerrahisi öncesi ve sonrası iki ziyaret; etiket: opioid gün sayısı (0-18) ve kümülatif doz (MME 0-210).

Yöntem: çapraz doğrulama KİŞİYE GÖRE GRUPLU (GroupKFold, 32 kişi, 89 etiketli örnek); her katlamada yalnız eğitimde CpG sıralaması,
ilk K CpG üzerinde Ridge; 3x3 ızgara iç içe seçildi; 100 etiket permütasyonu.

Sonuç: gün sayısı r=-0.05 (p=0.43); kümülatif doz r=-0.20 (p=0.75); her ikisinde de hata medyan tahmininden büyük.
Yorum: kısa süreli tedavi amaçlı opioid maruziyeti tükürük metilasyonundan bu tasarımla geri kazanılamadı; eroin (GSE98203) sonucu ile tutarlı.
