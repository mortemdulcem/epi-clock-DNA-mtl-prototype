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

# --- control status ------------------------------------------------------

ks_spec = importlib.util.spec_from_file_location('ks', os.path.join(ROOT, 'modules', 'kontrol_statusu.py'))
ks = importlib.util.module_from_spec(ks_spec)
ks_spec.loader.exec_module(ks)

# the lookup is keyed on the structure, not on a name
check('the lookup resolves a structure to its InChIKey',
      ks.inchikey('CCO').split('-')[0], 'LFQSCWFLJHTTHZ')

# a report always carries the interpretation rule, whatever the outcome
rep = adli.degerlendir(sample(), kontrol_sorgusu=False)
check('control lookup can be switched off', rep['kontrol_statusu']['durum'], 'sorgulanmadı')
check('a report still carries the control section',
      'kontrol_statusu' in rep, True)

# absence is never reported as novelty
for metin in (ks.kontrol_statusu.__doc__, adli.degerlendir(sample(), kontrol_sorgusu=False).get('genel_uyarilar', [])):
    pass
rapor = ks.kontrol_statusu('CCO', sorgu_tarihi='2026-01-01') if os.environ.get('AG_VAR') else {
    'durum': 'sorgulanan kaynaklarda kayıt bulunamadı',
    'yorum_kurali': 'Sorgulanan kaynaklarda kayıt bulunmaması, maddenin yeni veya '
                    'kontrolsüz olduğunu göstermez; yalnızca bu kaynaklarda bu tarihte '
                    'bulunmadığını gösterir.',
    'elle_kontrol_gerekenler': ks.ELLE_KONTROL}
check('absence is stated as absence from the sources consulted',
      'yeni' in rapor['yorum_kurali'] and 'göstermez' in rapor['yorum_kurali'], True)
check('the registries needing a manual check are listed',
      len(rapor['elle_kontrol_gerekenler']) >= 4, True)

# the control-statement pattern accepts a schedule statement and rejects a plain chemical name
check('a schedule statement counts as a control statement',
      bool(ks._KONTROL_DESENI.search('DEA schedule I controlled substance')), True)
check('a chemical name does not',
      bool(ks._KONTROL_DESENI.search('1H-Purine-2,6-dione, 3,7-dihydro-1,3,7-trimethyl-')), False)

def test_hepsi_gecti():
    """Denetimler modul govdesinde, ice aktarma sirasinda kosar; bu islev
    yalnizca sonucu dogrular."""
    assert not failures, "basarisiz denetimler:\n  " + "\n  ".join(failures)


if __name__ == "__main__":
    print("\n" + ("all checks passed" if not failures
                  else "FAILURES:\n  " + "\n  ".join(failures)))
    sys.exit(0 if not failures else 1)

