<p align="center">
  <img src="assets/epiclock_banner.gif" alt="EPiClock v4.0 — DNA metilasyon saatleriyle bağımlılıkta epigenetik yaş ivmelenmesi ve madde saptama platformu" width="100%">
</p>

# EPiClock v4.0

DNA metilasyonuna dayalı epigenetik yaş ivmelenmesi ve madde kullanımı saptama
platformu. Adli tıp ve adli toksikoloji bağlamında araştırma ve ön değerlendirme
aracı olarak tasarlanmıştır.

> Bu depo, **"DNA Metilasyon Saatleriyle Bağımlılıkta Epigenetik Yaş İvmelenmesinin
> Tespiti: Uçtan Uca Hesaplamalı Bir Yaklaşım"** başlıklı çalışmanın yazılım
> dayanağıdır.
> Yazar: Nurcan Denli Bayır, Dr., Arş. Gör. — Ankara Bilkent Şehir Hastanesi,
> Adli Tıp Kliniği; Hacettepe Üniversitesi, Yazılım Mühendisliği Yüksek Lisans
> Programı. ORCID 0009-0004-2874-4594

![son güncelleme](https://img.shields.io/badge/son%20g%C3%BCncelleme-27.09.2026-1C6FB0)
![modül](https://img.shields.io/badge/mod%C3%BCl-102-0B3C5D)
![kapsam](https://img.shields.io/badge/KA%20kapsam%C4%B1-12%2F12-1B998B)

**Son güncelleme: 27 Eylül 2026**

## Depo yapısı

| Dizin | İçerik |
|---|---|
| `modules/` | Platform çekirdeği — 102 modül, 12 fonksiyonel grup |
| `forensic_coverage/` | Analitik kapsam genişletme paketi (KA-01…KA-12) |
| `duration_estimation/` | Kullanım süresi kestirim katmanının belgelenmiş yeniden üretimi |
| `figures/` | Yayın şekillerinin üretim betikleri |
| `src/epi_clock/` | Kurulabilir paket iskeleti ve veri toplayıcıları |
| `tests/` | Birim testleri |
| `scripts/`, `ci/`, `configs/` | Çalıştırma, ortam ve yapılandırma dosyaları |
| `docs/` | Model kartı |
| `permutation_calibration/` | 49 kontrastın etiket-permütasyonu kalibrasyonu, λ duyarlılık analizi ve plaka karıştırıcı incelemesi |
| `machine_learning/` | Denetimli sınıflandırma: iç çapraz doğrulama, dış kohort uygulaması, fold düzeyi sonuçlar, karışıklık matrisleri ve SHAP |
| `meta_analysis/` | Kohortlar arası meta-analiz ve makalenin bildirdiği bölge kümeleri |
| `ewas_catalog_crosscheck/` | EWAS Catalog ile bağımsız karşılaştırma ve madde sınıfı başına yayımlanmış kanıt envanteri |
| `extensions/` | Makaleye dahil edilmeyen ek analizler, dahil edilmeme gerekçeleriyle |

## Platform çekirdeği (`modules/`)

Kaynak kodun soyut sözdizim ağacı çözümlemesinden çıkarılmış envanter:
**99 modül, 68.337 etkin kod satırı, 442 sınıf, 1.631 fonksiyon.**

| Fonksiyonel grup | Modül | Satır |
|---|---|---|
| Kemoinformatik ve YPM yapı uzayı | 14 | 11.204 |
| Farmakoloji, hastalık ve klinik karar | 7 | 9.069 |
| Madde saptama ve imza çıkarımı | 8 | 8.148 |
| Dış veri tabanı arayüzleri ve ETL | 12 | 6.990 |
| Akademik raporlama standartları | 13 | 6.068 |
| Arayüz, görselleştirme ve dışa aktarım | 8 | 5.940 |
| İstatistik, doğrulama ve yol analizi | 7 | 4.493 |
| Metilasyon ön işleme ve kalite kontrol | 7 | 4.186 |
| Epigenetik saat motoru | 7 | 3.980 |
| Makine öğrenmesi ve derin öğrenme | 7 | 3.940 |
| Güvenlik, denetim ve mahremiyet | 5 | 2.318 |
| Varyant çağırma ve çoklu omik | 4 | 2.001 |

## Hesaplama çekirdeği

**Varyans kararlılaştırma.** Beta değerleri logit bağlantısıyla M-değerine çevrilir:
`M = log₂(β / (1 − β))`, tersi `β = 2^M / (2^M + 1)`.

**Madde kullanım olasılığı.** Kontrol ve maruziyet dağılımları eşit varyanslı iki
Gauss olarak modellenir; karar istatistiği bu iki hipotez arasındaki
log-olabilirlik oranıdır:

```
terimᵢ   = sign(δᵢ) · (xᵢ − μ₀ᵢ) / σ₀ᵢ
z        = Σ terimᵢ / √n
m        = Σ (|δᵢ| / σ₀ᵢ) / √n
log-odds = m · (z − m/2)
olasılık = 100 / (1 + e^(−log-odds))
```

Bu biçim adli raporlama için doğrudan uygundur: çıktı kategorik bir hüküm değil,
karşıt hipotezler altında tartılabilir bir kanıt ağırlığıdır. Referans dağılım
parametreleri (μ₀, σ₀) çok örnekli girdide kohortun medyan ve medyan mutlak
sapma değerlerinden sağlam biçimde kestirilir — yani sisteme her yeni örneklem
girdiğinde kestirim veri güdümlü hâle gelir.

**Bilinmeyen madde saptama.** Beş yöntemli anomali topluluğu: izolasyon ormanı
(100 ağaç), yerel aykırılık faktörü, otokodlayıcı rekonstrüksiyon hatası,
CpG başına Z-skoru, Mahalanobis mesafesi (95. yüzdelik eşik).

**Epigenetik saatler.** Yayımlanmış katsayılarla: Horvath 353 CpG, Hannum 71 CpG,
PhenoAge 513 CpG, GrimAge 1.030 CpG, DunedinPACE 173 CpG.

**Kemoinformatik.** On Markush kuralıyla tanımlanan 29.277 kimyasal olarak mümkün
varyant (sentetik kannabinoid kuralı tek başına altı değişken pozisyonda 4.608).
Moleküler grafik sinir ağı: 158 atom, 11 bağ, 200 küresel öznitelik; dört
mesaj-geçirme katmanı, beş görev başlığı.

**İzlenebilirlik.** Tüm hesaplama adımları SHA-256 özet zinciriyle kayda geçer.

## Kanıt düzeyi sistemi

Çıktılar kanıt düzeyiyle etiketlenir; kamuya açık insan verisi bulunmayan
maddelere TAHMİN EDİLEMEZ statüsü atanır. Bu tasarım yanlış pozitif üretimini
yapısal olarak önler.

| Düzey | Anlam |
|---|---|
| A | Gerçek DMP analizi, doğrulanmış sınıflandırıcı |
| B | Gerçek veri, karıştırıcı uyarısı ile |
| C | Küçük örneklem veya çoklu madde karıştırıcısı — keşfedici |
| D | Hayvan modeli kanıtı (insan dışı) |
| E | Kamuya açık insan verisi yok — TAHMİN EDİLEMEZ |

Saptama başarımı, kanıt düzeyi yüksek kategorilerde sayısal olarak gösterilmiştir:
sigara için GSE50660 üzerinde eğri altı alan 0,9497 (izin sınaması p = 0,016);
kokain için GSE77056 üzerinde 11.987 CpG ve metamfetamin için GSE154971 üzerinde
398 CpG yanlış keşif oranı 0,05 eşiğinin altında farklı metillenmiş bulunmuştur.

## Kurulum

```bash
conda env create -f environment.yml
conda activate epiclock
```

`forensic_coverage/` paketi harici bağımlılık gerektirmez (yalnızca standart
kütüphane); RDKit kuruluysa ek yapı temelli yollar etkinleşir.

## Testler

```bash
python -m unittest discover -s tests -v
```

## Kullanım sınırları

Platform tanısal karar aracı değildir. Saptama ve süre kestirim bileşenleri,
bağımsız kohortlarda kör dış doğrulaması tamamlanana dek araştırma ve adli ön
değerlendirme aracı olarak kullanılmalıdır. Bu sınır platform çıktısında makine
tarafından okunabilir biçimde taşınır.

Kemoinformatik modülün ürettiği varyant uzayı kimyasal olabilirlik temellidir;
bir yapının kural içinde yer alması, o yapının piyasada bulunduğunu, farmakolojik
olarak etkin olduğunu veya epigenetik bir imza bıraktığını göstermez. Modül
epigenetik tanı aracı değil, kimyasal öngörü ve ön eleme aracıdır.

## Lisans

Bkz. `LICENSE`.
