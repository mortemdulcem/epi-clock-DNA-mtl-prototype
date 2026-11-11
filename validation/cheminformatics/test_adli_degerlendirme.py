#!/usr/bin/env python3
"""
Tests for the forensic assessment module.

Run:  python validation/cheminformatics/test_adli_degerlendirme.py
"""
import importlib.util, os, sys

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
            'referans_smiles': 'CCCCCn1cc(C(=O)c2cccc3ccccc23)c2ccccc21',
            'kimlik_dogrulandi': True,
            'bulgular': [{'kategori': 'rasemizasyon', 'gozlem': 'g',
                          'yontem': 'y', 'veri_referansi': 'r'}],
            'kaynaklar': ['k']}
    base.update(kw)
    return base


# the stereocentre count comes from the structure; there is no declared field
rep = adli.degerlendir(sample())
check('count computed from the supplied structure',
      rep['yapidan_hesaplanan_ozellikler']['olasi_tetrahedral_stereomerkez_sayisi'], 0)
check('racemisation precondition not shown',
      rep['bulgu_degerlendirmeleri'][0]['durum'].startswith('Girilen referans yapıda'), True)
check('no declared stereocentre field is accepted',
      'stereojenik_merkez_sayisi' in rep, False)

# unassigned centres are counted as possible centres
rep = adli.degerlendir(sample(referans_madde='Bilinmeyen',
                              referans_smiles='CC(N)Cc1ccccc1'))
o = rep['yapidan_hesaplanan_ozellikler']
check('a structure with one unassigned centre reports one possible centre',
      (o['olasi_tetrahedral_stereomerkez_sayisi'], o['atanmamis_stereomerkez_sayisi']), (1, 1))

# name and structure are cross-checked against the reference collection
rep = adli.degerlendir(sample())
check('name and structure agree', rep['ad_yapi_capraz_kontrolu']['durum'], 'uyumlu')

rep = adli.degerlendir(sample(referans_smiles='CN1CCC23C4Oc5c(O)ccc(CC1C2C=CC4O)c35'))
check('a structure that is not the named substance is caught',
      rep['ad_yapi_capraz_kontrolu']['durum'], 'UYUMSUZ')
check('the report is marked unusable', rep['rapor_durumu'],
      'Girdi tutarsız — kullanılmamalıdır')
check('the mismatch leads the warnings',
      rep['genel_uyarilar'][0].startswith('AD / YAPI UYUMSUZLUĞU'), True)

rep = adli.degerlendir(sample(referans_madde='Kayıtta-Olmayan'))
check('a name outside the collection is reported as out of scope, not as novel',
      rep['ad_yapi_capraz_kontrolu']['durum'], 'kapsam dışı')

# production origin is never asserted
check('production route is never asserted',
      adli.degerlendir(sample())['uretim_kokeni'].startswith('Bu girdilerle belirlenemiyor'), True)

# absent sources block any novelty claim
check('absent sources raise the novelty warning',
      any('yeniliği' in u for u in adli.degerlendir(sample(kaynaklar=[]))['genel_uyarilar']), True)

# output keys are ASCII, for downstream audit tooling
keys = list(adli.degerlendir(sample())['bulgu_degerlendirmeleri'][0])
check('finding keys are ASCII', all(k.isascii() for k in keys), True)

# input validation
for bad, label in [({'numune_kodu': 'T'}, 'missing required fields'),
                   (sample(bulgular=[{'kategori': 'yok', 'gozlem': 'g', 'yontem': 'y',
                                      'veri_referansi': 'r'}]), 'unknown category'),
                   (sample(bulgular=[{'kategori': 'rasemizasyon', 'gozlem': 'g'}]),
                    'a finding without method or data reference')]:
    try:
        adli.girdi_dogrula(bad)
        check('rejects %s' % label, 'accepted', 'ValueError')
    except ValueError:
        check('rejects %s' % label, 'ValueError', 'ValueError')

try:
    adli.yapidan_ozellikler('C1=CC=C(')
    check('an unparseable structure raises', 'no exception', 'ValueError')
except ValueError:
    check('an unparseable structure raises', 'ValueError', 'ValueError')

print('\n%s' % ('all checks passed' if not failures else 'FAILURES:\n  ' + '\n  '.join(failures)))
sys.exit(0 if not failures else 1)
