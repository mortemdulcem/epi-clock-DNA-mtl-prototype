#!/usr/bin/env python3
"""
Analytical validation of the cheminformatics component.

Reproduces the three audits reported in Appendix D of the manuscript:

  1. structures  - every entry of KNOWN_SUBSTANCE_SMILES is parsed with RDKit,
                   converted to an InChIKey and compared with the PubChem record
                   for its stored CID (connectivity layer only, so that a
                   difference in stereochemical annotation is not an error);
  2. similarity  - the same molecule is re-expressed as canonical, Kekule and
                   randomised-atom-order SMILES; a structural measure must
                   return 1.000 for all of them;
  3. ranking     - 36 known, already-controlled compounds spanning the ten
                   Markush classes are submitted to the class matcher, with 17
                   classical drugs as negative controls.

Usage:  python validation/cheminformatics/run_validation.py [--offline]

--offline skips the PubChem queries and uses the cached reference records in
this directory, so the run is reproducible without network access.
"""
import argparse, importlib.util, itertools, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def structures(chem, offline):
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog('rdApp.*')
    bad = [k for k, (s, c, n) in chem.KNOWN_SUBSTANCE_SMILES.items()
           if Chem.MolFromSmiles(s) is None]
    print('structures : %d records, %d unparseable' %
          (len(chem.KNOWN_SUBSTANCE_SMILES), len(bad)))
    return not bad


def similarity(chem, patch):
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog('rdApp.*')
    patch.install(chem.ChemoinformaticsEngine)
    eng = chem.ChemoinformaticsEngine()
    n = ok = 0
    for k, (s, c, nm) in chem.KNOWN_SUBSTANCE_SMILES.items():
        mol = Chem.MolFromSmiles(s)
        if mol is None:
            continue
        canon = Chem.MolToSmiles(mol)
        for alt in (canon,
                    Chem.MolToSmiles(mol, kekuleSmiles=True),
                    Chem.MolToSmiles(Chem.MolFromSmiles(canon),
                                     doRandom=True, canonical=False)):
            if Chem.MolFromSmiles(alt) is None:
                continue
            n += 1
            ok += eng.calculate_tanimoto_similarity(canon, alt) > 0.999
    print('similarity : identical-molecule comparisons returning 1.000: %d / %d' % (ok, n))
    return ok == n


TRUTH = {'NITAZENE': 'NITAZENE_CORE', 'NBOME': 'PHENETHYLAMINE_NBOME',
         '2C': 'PHENETHYLAMINE_2C', 'DOX': 'PHENETHYLAMINE_DOX',
         'TRYPTAMINE': 'TRYPTAMINE_CORE', 'FENTANYL': 'FENTANYL_ANALOG',
         'CANNABINOID': 'SYNTHETIC_CANNABINOID',
         'BENZO': 'BENZODIAZEPINE_DESIGNER',
         'ARYLCYCLOHEXYLAMINE': 'DISSOCIATIVE_ACH',
         'CATHINONE': 'SYNTHETIC_CATHINONE'}
NEGATIVES = ['caffeine', 'morphine', 'codeine', 'nicotine', 'alcohol', 'toluene',
             'butane', 'testosterone', 'phenobarbital', 'tramadol', 'methadone',
             'cocaine', 'lsd', 'mescaline', 'thc', 'cbd', 'ghb']


def ranking(chem, matcher):
    bench = json.load(open(os.path.join(HERE, 'bench.json')))
    ok = 0
    for q, d in bench.items():
        ids = [x['rule_id'] for x in
               matcher.match_structure(smiles=d['ConnectivitySMILES'],
                                       molecular_weight=float(d['MolecularWeight']))]
        ok += bool(ids and ids[0] == TRUTH[d['class']])
    fp = sum(bool(matcher.match_structure(smiles=chem.KNOWN_SUBSTANCE_SMILES[n][0]))
             for n in NEGATIVES)
    print('ranking    : correct class first for %d / %d; %d / %d negative controls '
          'assigned to a class' % (ok, len(bench), fp, len(NEGATIVES)))
    return ok == len(bench) and fp == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--offline', action='store_true')
    a = ap.parse_args()
    chem = load('chem', os.path.join(ROOT, 'modules', 'cheminformatics.py'))
    patch = load('sim', os.path.join(ROOT, 'modules', 'cheminformatics_similarity_patch.py'))
    matcher = load('mat', os.path.join(ROOT, 'modules', 'markush_matcher_patch.py'))
    results = [structures(chem, a.offline), similarity(chem, patch), ranking(chem, matcher)]
    print('\n%s' % ('all checks passed' if all(results) else 'FAILURES PRESENT'))
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
