# forensic_coverage — Adli Analitik Kapsam Genişletme Paketi

EPiClock v4.0 platformuna **katkısal** bir eklentidir. Mevcut modülleri değiştirmez,
içe aktarmayı zorunlu kılmaz, bulamadığında hata vermez.

## Amaç

Kemoinformatik kural motoru "kural içinde ama kayıt dışında" binlerce varyant üretir.
Bu paket o varyantları **laboratuvar iş akışına bağlar**: hangi analitin aranacağı,
hangi kütlede, hangi matriste, hangi referans standardıyla.

Çözümlemenin sorusu şudur: **mevcut panel neyi kapsamıyor ve kapsam nasıl genişletilir.**
Çıktı yönü her modülde "panele ekle / doğrulama gerekli / alternatif matris örnekle"
biçimindedir.

## Modüller

| Gereksinim | Modül | İşlev |
|---|---|---|
| KA-01 | `crm_registry` | Sertifikalı referans madde bulunabilirliği; satın alınacaklar listesi |
| KA-02 | `panel_coverage` | İmmünoassay kapsam değerlendirmesi (üretici beyanından) |
| KA-03 | `metabolite_rules` | Faz I/II metabolit öngörüsü (12 biyotransformasyon) |
| KA-04 | `accurate_mass` | Doğru kütle, adduct m/z, izotop zarfı, RDBE |
| KA-05 | `retention_time` | Alıkonma zamanı kestirimi (kendi standartlarınızla kalibre edilir) |
| KA-06 | `physchem` | Fizikokimyasal/ADME betimleyiciler; matris önerisi |
| KA-07 | `matrix_stability` | Matris ve postmortem kararlılığı; matris sıralaması |
| KA-08 | `detection_window` | Saptama penceresi (tek bölmeli farmakokinetik) |
| KA-09 | `legal_status` | Varyant başına yasal statü ve raporlama yükümlülüğü |
| KA-10 | `emergence_prior` | **Piyasada belirme olasılığı sıralaması** |
| KA-11 | `suspect_screening` | HRMS şüpheli tarama listesi — paketin kapanış halkası |
| KA-12 | `uncertainty` | Ölçüm belirsizliği bütçesi (ISO/IEC 17025 yaklaşımı) |
| — | `integration` | Markush motoru ve anomali topluluğuyla köprü |

## Tasarım ilkeleri

**1. Sabit uydurulmaz.** Kararlılık, farmakokinetik ve çapraz reaktivite parametreleri
yayından veya üretici beyanından yüklenir (CSV). Parametre yoksa modül `data_available=False`
ya da "bilinmiyor" döner; uydurma sayı üretmez. `retention_time` kalibre edilmeden
çağrılırsa kasıtlı olarak hata verir.

**2. Belirme olasılığı, saptanamazlık değil.** `emergence_prior` bir bileşiğin taramadan
kaçma olasılığını hesaplamaz. Ölçtüğü büyüklük, varyantın **piyasada belirme** olasılığıdır
— yani sınırlı tarama bütçesiyle neyin panele eklenmesi gerektiğine karar vermek için
gereken büyüklük. Girdiler: sentez adım sayısı, öncü madde bulunabilirliği, denetimli
bileşiğe yapısal yakınlık, öngörülen etkinlik, iskeletin geçmiş ele geçirme sıklığı.

**3. Bağımlılık yok.** Yalnızca Python standart kütüphanesi. RDKit kuruluysa `physchem`
gerçek Crippen logP ve TPSA değerlerini kullanır; yoksa formül temelli kaba kestirime
düşer ve `method` alanında bunu bildirir.

## Kullanım

```python
from forensic_coverage import suspect_screening as ss, retention_time as rt
from forensic_coverage import crm_registry as cr, emergence_prior as ep

# Kendi kolonunuzla kalibrasyon
qsrr = rt.fit(logp_values=[2.1, 3.4, 4.8, 5.9], rt_values=[4.2, 6.1, 8.0, 9.4])

# Kurum CRM envanteri
crm = cr.CRMRegistry.from_csv("crm_envanteri.csv")

builder = ss.SuspectScreeningBuilder(crm=crm, qsrr=qsrr, kit_name="Kit-A")

variant = ss.VariantInput(
    identifier="YENI-001", formula="C20H27N3O3",
    evidence=ep.VariantEvidence("YENI-001", synthetic_steps=1,
        precursor_controlled=False, structural_distance_to_scheduled=0.10,
        predicted_potency_norm=0.85, scaffold_seizure_count=12))

n = builder.to_csv([variant], "suspect_list.csv")
```

Markush motorunun çıktısını doğrudan bağlamak için:

```python
from forensic_coverage import integration as ig
variants = ig.from_markush_variants(markush_output)   # [{"formula": ..., ...}, ...]
rows = builder.build(variants)
```

## Testler

```bash
python -m unittest discover -s tests -p "test_forensic_coverage.py" -v
```

27 birim testi; harici bağımlılık gerektirmez.

## Sınırlar

- `metabolite_rules` formül düzeyinde çalışır; bölgesel seçicilik (hangi karbonun
  hidroksillendiği) için RDKit ve SMARTS motoru gerekir. Kütle temelli tarama için
  formül düzeyi yeterlidir.
- `panel_coverage` içindeki yapı benzerliği **çapraz reaktivite kanıtı değildir**;
  yalnızca hangi varyantın önce araştırılacağını sıralamak içindir.
- `emergence_prior` ağırlıkları yapılandırılabilir önsel değerlerdir. Çıktı bir
  sıralamadır; mutlak olasılık olarak yorumlanmamalıdır.
- Kemoinformatik varyant uzayı kimyasal olabilirlik temellidir; bir yapının kural
  içinde yer alması piyasada bulunduğunu göstermez.
