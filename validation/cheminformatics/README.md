# Cheminformatics component — analytical validation

Retrospective validation of the cheminformatics component against external
reference standards, on compounds that are already public and already
controlled. Reported as Appendix D of the manuscript.

Reference standards: the PubChem compound record identified by the CID stored
with each structure, and the Morgan (ECFP4, radius 2, 2048 bits) Tanimoto
similarity implemented in RDKit.

## Reproduce

```
python validation/cheminformatics/run_validation.py
```

Requires `rdkit`. The benchmark and audit records in this directory are cached,
so the script runs without network access.

## What was found, and what changed

### Reference structures

52 stored structures were parsed and compared with their PubChem record on the
connectivity layer of the InChIKey. 37 matched.

* 3 could not be parsed at all (diacetylmorphine, lorazepam, nitrous oxide).
* 8 named one compound and encoded another. The stored hydrocodone structure
  was, by InChIKey, identical to the stored oxycodone structure.
* 4 class or street terms resolved to unrelated molecules.
* 7 further entries are trade names, combination products or plant products
  mapped onto a single compound record.

All single-compound errors were replaced with the authoritative PubChem
records. Representatives were designated for all ten Markush classes and four
were added where no member existed. Combination products and exposure-marker
proxies are now labelled as such. The register holds 56 records and all of them
match their reference.

### Similarity function

`calculate_tanimoto_similarity` computed the Jaccard overlap of character
trigrams taken from the SMILES string, so the score was a property of the
string rather than of the molecule. The same molecule written as an equally
valid alternative SMILES scored a mean of 0.411 (Kekule form) and 0.293
(randomised atom order) instead of 1.000, and 0.000 for phenol in aromatic
versus Kekule notation. Rank agreement with ECFP4 across 666 pairs was
Spearman 0.619; at the default threshold of 0.60 sensitivity was 0.14. An
unparseable input returned 0.000, indistinguishable from a finding of chemical
dissimilarity.

`modules/cheminformatics_similarity_patch.py` computes the Morgan fingerprint
on the molecular graph, canonicalises every input, exposes the InChIKey and
raises on an unparseable structure. All 168 identical-molecule comparisons now
return 1.000.

### Class assignment

Benchmark: 36 known, already-controlled compounds spanning the ten Markush
classes, with 17 classical drugs as negative controls.

`match_structure` searched the SMILES string for chemical nomenclature
("benzimidazole", "piperidine", "naphthoyl"), which cannot occur in SMILES
syntax; 21 of its 23 patterns match no molecule. Of the two that can, `NC` was
attached to the cathinone rule and occurs in 14 of the 36 reference structures.
One of the ten rules appeared in none of the pattern tables and could never
fire. A supplied hint scored above the reporting threshold on its own, so
ethanol submitted with the hint `opioid` was returned as a nitazene.

Result: correct class first for 2 of 36, no class at all for 22, 18 incorrect
assignments.

`modules/markush_matcher_patch.py` matches the ten core scaffolds on the
molecular graph, orders classes so that a more specific one outranks the
broader class it contains, and reports a class only when its scaffold is
present. Result: correct class first for 36 of 36, no negative control
assigned to any class, nothing returned for the ethanol case.

### Metabolite records

30 records across 9 substances. The chemistry is sound; the identifiers were
not. Resolved by metabolite name against PubChem: 12 of 30 matched. The three
of greatest forensic consequence were wrong — 6-monoacetylmorphine,
benzoylecgonine and trans-3'-hydroxycotinine. 16 identifiers were corrected;
2 name a position-unspecified isomer with no single PubChem entry and are
labelled accordingly.

## Scope

This validates structural classification: given a structure, which class it
belongs to. It does not validate any ordering by likelihood of market
appearance — the component enumerates each rule space exhaustively and attaches
a potency estimate from fixed multipliers, and computes no such ordering. The
manuscript was corrected accordingly.

## Files

| file | contents |
| --- | --- |
| `run_validation.py` | reproduces all three checks |
| `smiles_audit.csv` | per-record structure audit against PubChem |
| `database_audit_corrected.csv` | the same with defect diagnosis and authoritative replacement |
| `test1_invariance.csv` | identical-molecule similarity, per compound and notation |
| `test2_pairs.csv` | 666 pairwise comparisons, module score against ECFP4 |
| `ranking_validation.csv` | class assignment, original implementation |
| `ranking_validation_fixed.csv` | class assignment, corrected implementation |
| `metabolite_audit.json` | per-record metabolite identifier audit |
| `bench.json` | the 36-compound benchmark with PubChem records |
