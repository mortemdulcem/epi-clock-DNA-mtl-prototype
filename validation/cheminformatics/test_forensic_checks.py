#!/usr/bin/env python3
"""
Tests for the mechanical rules behind the forensic decision-support prompt.

Each test corresponds to a numbered evaluation rule in
prompts/forensic_decision_support.md.

Run:  python validation/cheminformatics/test_forensic_checks.py
"""
import importlib.util, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fc = load('fc', 'modules/forensic_checks.py')
chem = load('chem', 'modules/cheminformatics.py')
K = chem.KNOWN_SUBSTANCE_SMILES

D_METH = 'C[C@@H](NC)Cc1ccccc1'
L_METH = 'C[C@H](NC)Cc1ccccc1'
METH = 'CNC(C)Cc1ccccc1'
METH_HCL = 'CNC(C)Cc1ccccc1.Cl'
PHENTERMINE = 'CC(C)(N)Cc1ccccc1'

failures = []


def check(label, got, want):
    ok = got == want
    print('%-4s %-58s %s' % ('ok' if ok else 'FAIL', label, got))
    if not ok:
        failures.append('%s: got %r, want %r' % (label, got, want))


# Rule 2 - a stereochemical claim must be possible for the structure
check('rule 2: racemisation claim on a structure with no stereocentre',
      fc.check_stereochemical_claim(K['synthetic_cannabinoid'][0], 'rasemizasyon')['applicable'],
      False)
check('rule 2: racemisation claim on a structure with one stereocentre',
      fc.check_stereochemical_claim(K['mephedrone'][0], 'rasemizasyon')['applicable'],
      True)
check('rule 2: epimerisation needs two centres, 2C-B has none',
      fc.check_stereochemical_claim(K['phenethylamine_2c'][0], 'epimerizasyon')['applicable'],
      False)
check('rule 2: epimerisation claim on morphine',
      fc.check_stereochemical_claim(K['morphine'][0], 'epimerizasyon')['applicable'],
      True)

# Rule 3 - the difference between two samples falls into one category
check('rule 3: enantiomers are a stereochemical difference',
      fc.difference_category(D_METH, L_METH)['category'], 'Stereokimyasal farklılık')
check('rule 3: free base against hydrochloride is a salt difference',
      fc.difference_category(METH, METH_HCL)['category'],
      'Tuz / protonlanma / solvat farklılığı')
check('rule 3: same formula, different connectivity is constitutional',
      fc.difference_category(METH, PHENTERMINE)['category'], 'Konstitüsyonel izomerlik')
check('rule 3: identical structures report no difference',
      fc.difference_category(K['cocaine'][0], K['cocaine'][0])['category'], 'Fark yok')

# Rule 6 - a formula match carries its isomer ambiguity
ref = {k: v[0] for k, v in K.items()}
check('rule 6: absence from the reference set is not novelty',
      fc.formula_ambiguity('C21H23NO3', ref)['identity_status'], fc.PRELIMINARY)
amb = fc.formula_ambiguity('C10H15N', dict(ref, phentermine=PHENTERMINE,
                                           methamphetamine_test=METH))
check('rule 6: shared formula is reported as uncertain',
      amb['identity_status'], fc.UNCERTAIN)

# unparseable input is an error, never a quiet answer
try:
    fc.stereocentres('C1=CC=C(')
    check('unparseable structure raises', 'no exception', 'UnparseableStructure')
except fc.UnparseableStructure:
    check('unparseable structure raises', 'UnparseableStructure', 'UnparseableStructure')

def test_hepsi_gecti():
    """Denetimler modul govdesinde, ice aktarma sirasinda kosar; bu islev
    yalnizca sonucu dogrular."""
    assert not failures, "basarisiz denetimler:\n  " + "\n  ".join(failures)


if __name__ == "__main__":
    print("\n" + ("all checks passed" if not failures
                  else "FAILURES:\n  " + "\n  ".join(failures)))
    sys.exit(0 if not failures else 1)

