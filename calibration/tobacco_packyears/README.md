# Tütün için pack-year kalibrasyonu (GSE70977)

Bu klasör, `modules/substance_detection.py` içindeki delta→yıl formülünün sabitlerinin gerçek etiketle
KALİBRE EDİLEBİLDİĞİ ilk madde sınıfını (tütün) belgeler. Mevcut dosyalara dokunulmamıştır.

Veri: GEO GSE70977 (ağız çalkantısı, Illumina 450K, n=223; pack-year etiketli 215), kaynak: Langevin ve ark. 2015,
Clin Epigenetics 7:125, doi:10.1186/s13148-015-0160-7.

Yöntem: her katlamada yalnızca eğitim örneklerinde CpG sıralaması (log(1+pack-year) ile korelasyon), ilk K CpG üzerinde Ridge;
ön-tanımlı 3x3 ızgara (K 200/1000/5000 x alfa 10/100/1000); seçim dıştaki 5 katlı döngünün içine yerleşik (iç içe);
yalnız-yaş temel modeli; 100 etiket permütasyonu.

Sonuç (calibration_GSE70977.json): iç içe r(log)=0,446, Spearman rho=0,452; yalnız-yaş r=0,215; permütasyon p=0,010.
MAE 17,4 pack-year (medyan tahmini 18,8); özgün ölçekte R2=-0,10.
YORUM: sinyal sıralama düzeyindedir, takvim yılı olarak kalibre bir tahmin DEĞİLDİR. Pack-year bir doz-süre ölçüsüdür, kullanım yılı değildir.
Tek doku, tek kohort, bağımsız dış doğrulama yok.

Çalıştırma: python prep_GSE70977.py ; python calibrate_pack_years.py
