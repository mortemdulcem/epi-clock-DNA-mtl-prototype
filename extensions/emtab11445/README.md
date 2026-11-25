# E-MTAB-11445 — analysed, not included in the article

A saliva EPIC series of 277 participants from an elderly cohort, with smoking
recorded as a four-level self-reported lifestyle category. It was identified
after the systematic search had closed, processed through the same uniform
pipeline as the 49 contrasts of the article, and calibrated in the same way.

It is kept here rather than in the article because its exposure variable is a
self-reported lifestyle category — 149 none, 106 low, 7 intermediate, 4 high —
rather than the documented binary exposure applied to every other series, and
because the result changes no conclusion.

## Result

| | |
| --- | --- |
| probes | 862,927 |
| samples | 266 (117 ever, 149 never) |
| sites at FDR < 0.05 | 11,933 |
| λ | 1.79 |
| permutations | 200 |
| null median | 12,637 |
| null runs ≥ observed | 103 of 200 |
| empirical p | 0.517 — not calibrated |

The observed count falls at the middle of its own null distribution: permuting
the exposure labels produces more significant sites than the real labels about
half the time. In the same data, cg05575921 in AHRR — the most replicated
smoking-associated site in the literature — is significant with the expected
direction (t = −3.81, Δβ = −0.023). The assay works and the exposure signal is
present at an established locus; the genome-wide count is still noise.

That combination is already demonstrated in the article by ten of the 49
contrasts, two of them far larger than this one (GSE117860, n = 529, AHRR
t = −16.7, p = 0.289; GSE50660, n = 201, t = −21.9, p = 0.448), which is why
this series adds an instance rather than an argument.

## Reproducing

`em11445_run.py` reads the processed matrix and the SDRF from ArrayExpress and
produces the observed statistics; `em11445_perm.py` accumulates permutations
incrementally and can be re-run until the target count is reached.
