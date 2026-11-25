# Cross-cohort meta-analysis

Inverse-variance meta-analysis across the independent blood series of each
exposure, restricted to one tissue so that the estimates combine like with like.

`scripts/meta.py` produces the per-site estimates. The tables here hold the sets
the article reports.

| file | content |
| --- | --- |
| `meta_tobacco_fdr05.csv.gz` | 11,650 sites at FDR < 0.05 across eight blood series |
| `meta_tobacco_replicated.csv` | the 3,625 of those significant in at least six series with a consistent direction |
| `meta_alcohol_fdr05.csv.gz` | 9,310 sites at FDR < 0.05 across three blood series |

The replication criterion cannot be applied to alcohol, where only three cohorts
are available; the external comparison in `../ewas_catalog_crosscheck/` stands in
its place.

The full per-site tables, including sites that did not reach FDR < 0.05, are not
committed here because of their size; `meta.py` regenerates them from the
per-contrast outputs.
