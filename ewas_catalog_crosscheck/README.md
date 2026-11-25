# EWAS Catalog cross-check

Two questions, both answered against the April 2026 release of the EWAS Catalog
(7,639 studies, 8,023,135 CpG–trait associations at p < 1 × 10⁻⁴, each from a
study of at least 100 participants).

## Is what we recovered also reported by others?

Catalogue studies that share a publication with any series reanalysed here are
excluded first, so the comparison rests only on reports that contributed nothing
to the meta-analysis; eight of the 116 relevant studies are excluded on that
ground. Overlap is then tested with the hypergeometric distribution against the
CpG sites carried through the corresponding meta-analysis.

| set | sites | overlap | expected | enrichment |
| --- | --- | --- | --- | --- |
| Tobacco, replicated | 3,625 | 1,466 (40.4%) | 171 | 8.6× |
| Tobacco, meta FDR < 0.05 | 11,650 | 3,654 (31.4%) | 548 | 6.7× |
| Alcohol, meta FDR < 0.05 | 9,310 | 1,254 (13.5%) | 225 | 5.6× |

The replicated set is enriched more strongly than the broader meta-analytic set,
so the replication criterion concentrates the signal rather than merely reducing
it. For alcohol, where three cohorts do not permit an internal replication
criterion, this comparison supplies one.

## How much published evidence exists per substance?

`catalog_coverage_by_substance.csv`. Tobacco accounts for 88 studies and 53,639
associations, alcohol for 24 and 21,711. Cannabis has three studies, all from one
publication; opioids one, which is itself a series reanalysed here. For
methamphetamine, cocaine, ketamine, MDMA and synthetic cannabinoids the catalogue
holds no study at all — not because none has been published, but because none
reaches the size at which the catalogue records a study.

## Reproducing

    python scripts/ewas_catalog_crosscheck.py <catalog_dir> <meta_dir> <out_dir>

`<catalog_dir>` holds `ewascatalog-studies.txt.gz` and
`ewascatalog-results.txt.gz` from https://www.ewascatalog.org/download/.
