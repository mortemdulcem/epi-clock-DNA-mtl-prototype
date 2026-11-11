#!/usr/bin/env python3
"""
Tests for the forensic assessment module.

The module's conclusions must not depend on a number typed by the analyst. The
stereogenic centre count is computed from the reference structure; a declared
value that disagrees is reported as its own finding and the computed value is
used.

Run:  python validation/cheminformatics/test_adli_degerlendirme.py
"""
import importlib.util, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location('adli', os.path.join(ROOT, 'modules', 'adli_degerlendirme.py'))
adli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adli)

failures = []


def check(label, got, want):
    ok = got == want
    print('%-4s %-62s %s' % ('ok' if ok else 'FAIL', label, got))
    if not ok:
        failures.append('%s: got %r, want %r' % (label, got, want))


def sample(**kw):
    base = {'numune_kodu': 'T-1', 'referans_madde': 'JWH-018',
            'stereojenik_merkez_sayisi': 0, 'kimlik_dogrulandi': True,
            'bulgular': {'enantiyomer_orani_farki': True}, 'kaynaklar': ['test']}
    base.update(kw)
    return base


def categories(rep):
    return [d['kategori'] for d in rep['degerlendirmeler']]


# the count comes from the structure, not from the declared field
rep = adli.degerlendir(sample())
check('count resolved from the reference set', rep['stereojenik_merkez_sayisi'], 0)
check('racemisation claim rejected on a structure with no centre',
      'Rasemizasyon iddiası' in categories(rep), True)

# a wrong declared value does not change the conclusion
rep = adli.degerlendir(sample(stereojenik_merkez_sayisi=1))
check('declared 1 against a computed 0 is still rejected',
      'Rasemizasyon iddiası' in categories(rep), True)
check('the discrepancy is reported as its own finding',
      'Girdi tutarsızlığı' in categories(rep), True)
check('the computed value is the one used', rep['stereojenik_merkez_sayisi'], 0)

# a structure supplied with the sample is used
rep = adli.degerlendir(sample(referans_madde='Bilinmeyen', referans_yapi='CNC(C)Cc1ccccc1',
                              stereojenik_merkez_sayisi=0))
check('structure supplied in the sample file is used',
      rep['stereojenik_merkez_sayisi'], 1)
check('a structure with one centre allows the stereochemical reading',
      'Stereokimyasal farklılık' in categories(rep), True)

# no structure available: fall back, and say so
rep = adli.degerlendir(sample(referans_madde='Bilinmeyen-X', stereojenik_merkez_sayisi=2))
check('falls back to the declared value', rep['stereojenik_merkez_sayisi'], 2)
check('the fallback is stated in the report',
      any('doğrulanamamıştır' in u for u in rep['uyarilar']), True)

# production origin is never asserted without an independent record
rep = adli.degerlendir(sample())
check('production route is not asserted',
      rep['uretim_kokeni'].startswith('Üretim yolu belirlenemiyor'), True)

# an empty source list must block any novelty claim
check('absent sources raise the novelty warning',
      any('yeni olduğu iddia edilmemelidir' in u
          for u in adli.degerlendir(sample(kaynaklar=[]))['uyarilar']), True)

# input validation still rejects malformed samples
for bad, label in [({'numune_kodu': 'T'}, 'missing required fields'),
                   (sample(bulgular={'bilinmeyen_alan': True}), 'unknown finding field'),
                   (sample(stereojenik_merkez_sayisi=-1), 'negative centre count')]:
    try:
        adli.veri_dogrula(bad)
        check('rejects %s' % label, 'accepted', 'ValueError')
    except ValueError:
        check('rejects %s' % label, 'ValueError', 'ValueError')

print('\n%s' % ('all checks passed' if not failures else 'FAILURES:\n  ' + '\n  '.join(failures)))
sys.exit(0 if not failures else 1)
