# Permutation calibration

Label-permutation calibration for the 49 substance–tissue contrasts. Each
permutation reruns the complete pipeline — cell-composition adjustment,
residual principal components, regression, BH-FDR — rather than reshuffling a
statistic computed once, so the null carries the same analytic choices as the
observed result. The empirical p-value is `(exceedances + 1) / (N + 1)`, giving
a floor of 1/201 at N = 200.

All 49 contrasts are now at 200 permutations. Of these, 19 are calibrated at
p ≤ 0.05.

## Why 200 everywhere

Twenty-seven contrasts previously stopped at 50 permutations, which made the
permutation count a reviewer's question in its own right and left the p-value
floor at 1/51. Raising them changed no conclusion — the calibrated count stayed
at 19 — but the estimates are no longer sensitive to the count, and the
p-values moved by as much as 0.05 in both directions along the way, which is
itself the argument for not reporting at 50:

| contrast | p at 50 | p at 200 |
| --- | --- | --- |
| GSE100264 · Injection drug use · Blood | 0.1569 | 0.0796 |
| GSE252501b · Alcohol · Brain DLPFC | 0.1373 | 0.0995 |
| GSE89181 · Tobacco · Oesophagus | 0.1569 | 0.1095 |
| GSE154971 · Methamphetamine · Blood lymphocytes | 0.1765 | 0.1095 |
| GSE296328 · Tobacco · Blood | 0.1373 | 0.1144 |
| GSE92511 · Tobacco · Lung | 0.1373 | 0.1841 |

The closest any of them came to the threshold was 0.0796, so the headline
figure is unchanged.

## Two defects fixed in the loader

Both were found while raising the permutation counts, and both are in
`scripts/`. Neither changes any previously reported number: the parsed values
are identical either way, verified by reading one series both ways and
comparing (maximum difference 0.0). What they changed was speed, and whether
some datasets could be loaded at all.

**`run2.sniff_url` read the separator from a blank line.** Series matrix files
carry blank lines between metadata blocks. Those do not begin with `!` or `#`,
so they passed the comment filter and `head -1` returned one of them. With no
tab in it the separator came back as `\s+` instead of a tab, which left the
index quoted (`"GSM2360026"`), so the `want` filter matched nothing, the code
fell back to loading every probe, and pandas dropped off its C parser. The
function now skips blank lines and prefers the local copy in `dl/` instead of
fetching the file over the network to inspect one line.

**`ml2.matrix` deadlocked on the pipe.** After breaking out of the chunk loop —
which happens on a multi-platform series when the second file's samples do not
match — the code called `pr.wait()` while `gzip -dc` still had hundreds of
megabytes to write. The pipe filled, gzip blocked, and the wait never returned.
GSE89181 could not finish loading in nine minutes, at 13 seconds of CPU; after
the fix it loads in 13 seconds and completes 200 permutations in under three.
The reader now closes the pipe first, then waits with a timeout and kills the
child if it is still there.

## Running it

`scripts/accum.py <key> <target> <budget_seconds>` is resumable: it appends to
`res2/<key>_calibN.json` and stops when the budget runs out, so a long run can
be taken in stages. `scripts/partiyi_kostur.sh <key>...` runs a batch and
deletes each cache once its contrast reaches the target, which matters because
the intermediate matrices run to hundreds of megabytes each.

`scripts/conv_all.py` produces `tables/calib_convergence.csv`. It runs no new
permutations: it draws subsets of each contrast's stored 200 null counts,
without replacement, and reports how much the empirical p and the calibration
decision move at smaller counts. The earlier version of this table covered only
the 22 contrasts that had reached 200 permutations, which were the ones near
the decision threshold and so the least stable; recomputing it over all 49
raises the agreement at ten permutations from 14% to 61% and widens the spread
of p, because the full set includes many contrasts that are nowhere near the
threshold and never flip. The figures quoted in the manuscript are the all-49
ones: an SD of the empirical p of 0.056 at ten permutations, 0.024 at fifty,
0.014 at one hundred and 0.008 at one hundred and fifty, agreeing with the
200-permutation decision in 61%, 91%, 97% and 98% of resamples.

`scripts/fig_calib.py` reads `tables/calibration_all49.csv` and
`tables/calib_convergence.csv` and writes the three-panel calibration figure to
`figures/F_calib.png`. Its panel was also too short for 49 rows, so the
contrast labels overlapped into illegibility until the height was raised.

The source series are not held here. `scripts/cfg.py` names them, and the
loader fetches each from GEO on first use and caches it locally.
