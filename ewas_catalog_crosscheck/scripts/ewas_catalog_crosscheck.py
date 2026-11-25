"""Cross-check the sets recovered by this study against the EWAS Catalog.

Two outputs:

  catalog_coverage_by_substance.csv  how much published evidence the catalogue
                                     holds for each substance class
  crosscheck_enrichment.csv          overlap of the sets recovered here with
                                     independent published associations

Catalogue studies that share a publication with any series reanalysed here are
excluded, so the comparison rests only on reports that contributed nothing to
the meta-analysis.  Overlap is tested with the hypergeometric distribution
against the CpG sites carried through the corresponding meta-analysis.

Usage:  python ewas_catalog_crosscheck.py <catalog_dir> <meta_dir> <out_dir>

<catalog_dir> holds ewascatalog-studies.txt.gz and ewascatalog-results.txt.gz,
downloaded from https://www.ewascatalog.org/download/
"""
import csv, gzip, json, re, sys, collections
import pickle
import numpy as np
from scipy import stats

GROUPS = [
    ('Tobacco / nicotine',            r'smok|tobacco|nicotin|cigarett|vaping|e-cig'),
    ('Alcohol',                       r'alcohol|drink|ethanol'),
    ('Cannabis',                      r'cannabis|marijuana|marihuana|\bthc\b'),
    ('Opioids',                       r'heroin|opioid|opiate|morphine|methadone|buprenorphine|fentanyl|oxycodone'),
    ('Cocaine',                       r'cocaine|crack'),
    ('Methamphetamine / amphetamine', r'methamphetamine|amphetamine'),
    ('Ketamine',                      r'ketamine'),
    ('MDMA',                          r'\bmdma\b|ecstasy'),
    ('Synthetic cannabinoids / NPS',  r'synthetic cannabinoid|spice|jwh-|am-2201|new psychoactive'),
]

# PMIDs shared between catalogue studies and the series reanalysed here.
SHARED = {'Tobacco / nicotine': {'24559495', '25424692', '26441693', '32731254'},
          'Alcohol':            {'27358653'},
          'Opioids':            {'33667780'}}


def num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def load_studies(path):
    with gzip.open(path, 'rt') as fh:
        return list(csv.DictReader(fh, delimiter='\t'))


def group_studies(rows):
    out = {}
    for label, pattern in GROUPS:
        p = re.compile(pattern, re.I)
        out[label] = {r['study_id'] for r in rows
                      if p.search(r['trait'] or '') or p.search(r['exposure'] or '')}
    return out


def cpgs_for(results_path, wanted):
    """wanted: {study_id: {label, ...}} -> {label: {cpg, ...}}"""
    out = collections.defaultdict(set)
    with gzip.open(results_path, 'rt') as fh:
        header = fh.readline().rstrip('\n').split('\t')
        ic, isd = header.index('cpg'), header.index('study_id')
        for line in fh:
            f = line.rstrip('\n').split('\t')
            if len(f) <= isd:
                continue
            if f[isd] in wanted:
                for label in wanted[f[isd]]:
                    out[label].add(f[ic])
    return out


def enrich(our_set, catalogue_set, background):
    cat = catalogue_set & background
    overlap = our_set & cat
    N, K, n, k = len(background), len(cat), len(our_set), len(overlap)
    expected = n * K / N if N else float('nan')
    p = stats.hypergeom.sf(k - 1, N, K, n) if N else float('nan')
    return dict(sites=n, catalogue_total=len(catalogue_set), catalogue_in_background=K,
                overlap=k, expected=round(expected, 1),
                fold=round(k / expected, 2) if expected else None,
                percent=round(100 * k / n, 1) if n else None, p=float(p))


def main(catalog_dir, meta_dir, out_dir):
    rows = load_studies(f'{catalog_dir}/ewascatalog-studies.txt.gz')
    by_id = {r['study_id']: r for r in rows}
    groups = group_studies(rows)

    # --- coverage table -------------------------------------------------
    wanted_all = {}
    for label, ids in groups.items():
        for s in ids:
            wanted_all.setdefault(s, set()).add(label)
    cpgs_all = cpgs_for(f'{catalog_dir}/ewascatalog-results.txt.gz', wanted_all)
    with open(f'{out_dir}/catalog_coverage_by_substance.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['substance_class', 'studies', 'publications', 'associations', 'unique_cpg_sites'])
        for label, _ in GROUPS:
            ids = groups[label]
            w.writerow([label, len(ids),
                        len({by_id[s]['pmid'] for s in ids if s in by_id}),
                        sum(num(by_id[s]['assocs']) for s in ids if s in by_id),
                        len(cpgs_all[label])])

    # --- enrichment against independent studies only --------------------
    independent = {}
    for label in ('Tobacco / nicotine', 'Alcohol'):
        shared = SHARED.get(label, set())
        keep = {s for s in groups[label] if s in by_id and by_id[s]['pmid'] not in shared}
        for s in keep:
            independent.setdefault(s, set()).add(label)
    cpgs_ind = cpgs_for(f'{catalog_dir}/ewascatalog-results.txt.gz', independent)

    tob = pickle.load(open(f'{meta_dir}/meta_tobacco.pkl', 'rb'))
    alc = pickle.load(open(f'{meta_dir}/meta_alcohol.pkl', 'rb'))
    replicated = set(tob[(tob.q < 0.05) & (tob.k >= 6) &
                         (tob.dir_consistent.abs() == tob.k)].index)

    results = {
        'tobacco_replicated': enrich(replicated, cpgs_ind['Tobacco / nicotine'], set(tob.index)),
        'tobacco_meta':       enrich(set(tob[tob.q < 0.05].index), cpgs_ind['Tobacco / nicotine'], set(tob.index)),
        'alcohol_meta':       enrich(set(alc[alc.q < 0.05].index), cpgs_ind['Alcohol'], set(alc.index)),
    }
    with open(f'{out_dir}/crosscheck_enrichment.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['set', 'sites', 'catalogue_sites_total', 'catalogue_sites_in_background',
                    'overlap', 'expected', 'fold_enrichment', 'percent_of_set', 'hypergeometric_p'])
        for name, r in results.items():
            w.writerow([name, r['sites'], r['catalogue_total'], r['catalogue_in_background'],
                        r['overlap'], r['expected'], r['fold'], r['percent'], r['p']])
    print(json.dumps(results, indent=1))


if __name__ == '__main__':
    main(*sys.argv[1:4])
