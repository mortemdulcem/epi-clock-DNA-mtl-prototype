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

## Forensic decision-support rules

`prompts/forensic_decision_support.md` holds the system instruction for the
decision-support module: it evaluates the analytical data of samples already in
hand, classifies findings, states the evidence level and flags what needs
verification. It forbids proposing new structures, derivative lists or
production conditions, and forbids inferring a production route from molecular
identity.

Three of its evaluation rules are enforced by computation in
`modules/forensic_checks.py` rather than by language, so the answer does not
depend on how the question is phrased:

* **Rule 2** — a claimed stereochemical change must be possible for the
  structure. Racemisation requires at least one stereogenic centre and
  epimerisation at least two, counted with RDKit. JWH-018 has none, so a
  racemisation claim about it is rejected on the structure.
* **Rule 3** — a difference between two samples is classified from the layers
  of the InChIKey and the molecular formula: stereochemical difference, salt or
  solvate difference, constitutional isomerism, or different composition.
* **Rule 6** — a formula or accurate-mass match is reported with the isomer
  ambiguity it carries, by counting how many compounds of the reference set
  share that formula. Absence from the reference set is reported as outside its
  coverage, never as novelty.

An unparseable structure raises rather than returning a quiet answer.

```
python validation/cheminformatics/test_forensic_checks.py
```

## Forensic assessment module

`modules/adli_degerlendirme.py` reads sample findings from JSON and produces a
conservative assessment across 27 difference categories. Every finding must
carry an observation, an analytical method and a data reference. The module
records what was reported, checks the structural preconditions it can check,
and leaves everything else as an unverified finding. It never asserts a
production route or a novel substance, and absence from the sources provided is
reported as outside their coverage rather than as novelty.

The stereogenic centre count is computed from the supplied structure; there is
no declared field for it, because a number typed by the analyst can invert the
racemisation reading. Unassigned centres are counted as possible centres.

Three defects were fixed on integration:

* The module's own warning says that a wrong structure would be checked as if
  it were the right one and that identity must be verified separately — but it
  did not verify it, although it can. When the declared substance name is in
  the reference collection, the supplied structure is now compared against that
  record on the connectivity layer of the InChIKey. A mismatch leads the
  warnings and marks the whole report unusable. A name outside the collection
  is reported as out of scope, never as novelty.
* An unused constant was removed.
* Output keys were mixed ASCII and non-ASCII; the finding keys are now ASCII
  throughout, for the audit chain and downstream tooling.

```
python modules/adli_degerlendirme.py examples/numune_ornek.json
python validation/cheminformatics/test_adli_degerlendirme.py
```

## Control status

`modules/kontrol_statusu.py` asks whether a structure is on record as
controlled. The query is keyed on the structure, not on a name: SMILES to
InChIKey to the PubChem compound record to its Regulatory Information section,
which carries the schedule statement and its citation (for example the DEA
schedule with its reference into 21 CFR 1308.11-1308.15).

Alongside that, four INCB control lists are now queried locally through
`modules/incb_listeleri.py` (see the next section). The match is keyed on CAS
number first, since name matching is the weaker key, and the report states
which route produced each match.

The registries that publish only aggregate figures rather than a per-substance
list — the EU Early Warning System and EUDA, the UNODC Early Warning Advisory,
and national legislation — still cannot be queried programmatically. The module
lists them in every report as records requiring a manual check, so that what
was and was not consulted is explicit.

Absence is never reported as novelty. Where no control statement is found, the
report states that the sources consulted held none on that date, together with
the rule that this does not show the substance to be new or uncontrolled. The
query date and the sources consulted are part of the report.

The assessment module carries this section in its output and can be run with
the lookup switched off (`kontrol_sorgusu=False`) where there is no network.

### Stereoisomers and salts

An exact CAS match is not sufficient on its own. The INCB lists record a
substance under one CAS number, usually one stereoisomer or the free base,
while a seized sample may be a different isomer or a salt and so carry a
different CAS. Ephedrine is the worked example: the Red List records
299-42-3, and a different stereoisomer of the same structure carries
321-97-1, so a naive exact match reports a controlled precursor as absent
from the lists.

Where the exact match finds nothing, the module therefore retrieves the
PubChem records sharing the same connectivity (`same_connectivity`) and
retries against their CAS numbers. Such a hit is reported at its own,
weaker level — `ayni_baglanabilirlik` — and the status becomes "aynı
bağlanabilirlikte kontrol kaydı bulundu" rather than a plain control
finding. Whether salts and isomers fall within the scope of control is a
legal determination under the applicable legislation, so the module flags
the finding and does not decide it.

## INCB control lists

`modules/incb_listeleri.py` parses four published INCB documents, held in
`data/incb/`, and exposes them through `oku`, `ara`, `cas_ile` and
`tum_kayitlar`. Nothing is scraped: each document is the one the Board
distributes, parsed locally, so a record can be cited with the edition it
came from and the module works offline.

| list | convention | edition | records |
| --- | --- | --- | --- |
| Yellow | 1961 Single Convention, narcotic drugs | 65th, July 2026 | 195 rows, 177 distinct substances |
| Green | 1971 Convention, psychotropic substances | 36th, 2025 | 176 |
| Red | 1988 Convention, Tables I and II (precursors) | 23rd, July 2025 | 51 |
| New substances | 1971 Convention, CND 68th session | 2025 | 2 |

The Yellow List yields more rows than substances because Schedule IV of the
1961 Convention is a subset of Schedule I: a substance appears in both, so
deduplication is keyed on code and schedule together rather than on code
alone. Keying it on the code alone collapsed Schedule IV from 18 entries to
1 during development. Each record also carries the full set of schedules
its substance appears in.

### Checks

`test_incb_listeleri.py` runs offline and asserts record counts and schedule
distributions, that every CAS number passes its check digit, that six known
substances resolve to the expected list and schedule, and that four
uncontrolled substances (caffeine, aspirin, paracetamol, atrazine) produce no
match at all — the negative controls show the lookup is not a loose search
that matches everything.

Three parsing defects were found and fixed, two by the check-digit test and
one by the PubChem cross-check below. In the Green
List the column positions taken from the header labels sit up to ten
characters to the right of the data, so slicing at those positions removed the
leading digit of every CAS number (`209414-07-3` was read as `09414-07-3`) and
truncated the names; assignment is now done by splitting each row on runs of
whitespace and placing each piece in the nearest column. Separately, the Red
List marks the end of a record with the words `CAS number`, not with a
number, because some entries read `n/a`; keying on the number dropped twelve
scheduled glycidic acid esters.

### Cross-check against PubChem

`audit_incb_cas.py` takes every parsed CAS number, looks it up in PubChem and
asks whether the record's own name appears among that compound's synonyms.
This catches what the check digit cannot: a misparsed number that happens to
be a valid CAS for some other substance passes the check digit but fails on
the name. Output is `incb_cas_audit.csv`.

The audit found one real defect. A record begins at a small indent rather than
at column zero — `4-Piperidone` is printed one space in — and the parser took
column zero as the condition, so that record never opened and its CAS number
`41661-47-6` was appended to the preceding entry, the P-2-P methyl glycidic
acid tert-butyl ester, whose own CAS reads `n/a`. Relaxing the condition to an
indent of two or less recovered three Table I substances that had been
swallowed the same way — 3,4-MDP-2-P methyl glycidic acid, 4-Piperidone and
alpha-Phenylacetoacetamide (APAA) — taking the Red List from 48 records to 51.
A second guard now makes the misattribution structurally impossible: once a
record has its `CAS number` line, no further right-column text is appended to
it.

The remaining flags are not defects. Most are a list name against an INN or a
systematic name for the same substance — `methyl α-phenyl-2-piperidine
acetate` against methylphenidate, `α-(α-methoxybenzyl)-4-(β-methoxyphenethyl)`
against zipeprol, trimeperidine against promedol, the glycidic acid esters
against their IUPAC names — where the CAS number is confirmed by PubChem
returning a record for it. Two entries, cannabis and opium, have no PubChem
compound record at all because they are natural products rather than single
compounds.

### Source defects and their corrections

Two CAS numbers are misprinted in the Green List. Neither is silently
guessed:

- `3-Methoxyphencyclidine` prints as `72242-03-06`, with a footnote digit
  attached. Only one reading passes the check digit, so it resolves
  algorithmically to `72242-03-6`; PubChem CID 11778080 confirms it. The
  source string is kept in `cas_kaynakta`.
- `clonazolam` prints as `33887-0-4`, whose middle group is one digit short.
  Three single-digit insertions pass the check digit — `33887-02-4`,
  `33887-10-4` and `33887-60-4` — so the check digit cannot decide it. It is
  corrected from an external source instead, through the `KAYNAK_DUZELTMELERI`
  table, which records the value, why the parser could not derive it, and what
  verified it: PubChem CID 12317881 gives `33887-02-4` as its only CAS synonym,
  and its systematic name matches the Green List chemical-name field exactly,
  so the structure and not merely the name is confirmed. The record carries
  `cas_duzeltildi` with that justification and keeps the source string, so the
  correction is visible in any report rather than indistinguishable from
  parsed data. The correction is applied only when the source still holds the
  defective value, so a later edition that fixes it is not overwritten.

In four Green List rows a single space separates the substance name from the
chemical name, so the two fall into one field. The pieces are not split
further: telling a long name from two fused fields is not reliable from
position alone, and attempting the split truncated names instead
(`JWH-018, AM-678` became `JWH-018,`). A fused name is harmless for lookup,
a truncated one loses information. `bilinen_sinirliliklar()` reports the
counts.

`dogrula()` checks the parsers against the editions they were validated on
and returns the discrepancies. When a newer edition is placed in `data/incb/`
the counts will differ; that is a prompt to review rather than a failure.

## Records with no single structure

Of the Yellow List's 177 substances, 33 do not correspond to one chemical
structure, so no structural route — SMILES to PubChem to CAS — can ever match
them. They are the reason cannabis and opium came back with no PubChem compound
record in the audit above: that is the nature of the record, not a parsing
defect. `modules/dogal_materyal.py` gives those records a non-structural route
and `audit_incb_cas.py` now classifies them as `yapisal_eslesme_beklenmez`
rather than flagging them.

The 33 split into three kinds, and the distinction comes from the source's own
wording:

- Botanical material: cannabis (the flowering or fruiting tops), cannabis
  resin, extracts and tinctures, coca leaf, opium (the coagulated juice of
  *Papaver somniferum* L.).
- Preparation and intermediate raw material: concentrate of poppy straw.
- Reporting category: the concentrate-of-poppy-straw grades and their totals —
  gross weight, anhydrous morphine, codeine, thebaine and oripavine alkaloid
  equivalents, and the NX totals across all varieties. These belong to the
  Board's estimates and statistics system and are not things a laboratory
  identifies, so they are recognised and then deliberately not offered as
  identification targets.

Each material record carries the source's own definition, the botanical
species, the marker compounds, the minimum number of markers for its profile,
the examination required and a differential note. Marker CAS numbers were
resolved from PubChem with their CIDs recorded and check digits verified.

### A marker is not an identification

Finding one marker does not identify the material, and the module is built so
it cannot be read that way. Morphine in a sample does not make the sample
opium — pharmaceutical morphine is also morphine. What indicates opium is the
alkaloid profile as a whole: morphine with codeine, thebaine, papaverine and
noscapine. So `belirtec_ile()` reports how much of the expected profile is
present and sets `profil_tam` only at the record's own minimum; the
differential note spells out what the finding does not exclude, including that
the absence of papaverine and noscapine favours a purified alkaloid.

A completed profile is treated as a control finding, with its own evidence
level, and it suppresses the no-match and novelty branches. Without that
ordering the report contradicted itself: it stated that the substance was not
recorded in the editions consulted while also stating that the profile matched
opium, which is a Schedule I record of the 1961 Convention.

Identification of botanical material rests on examination the code cannot
perform, so the statement says so. With the profile complete but no botanical
examination on record, it reads that the markers are consistent with the record
and that identification rests on botanical examination, and the required
examination becomes a recommendation. With `botanik_inceleme` supplied, it
states the agreement and carries the differential note. For a preparation the
wording points to determination of the dominant alkaloid instead, since that is
what sets the grade.

`test_dogal_materyal.py` runs offline: 21 checks covering the classification of
all three kinds, that a single marker never completes a profile, that a
completed profile suppresses the no-match and novelty statements, that the
botanical requirement is stated, and that reporting categories are not
presented as identification targets.

### What absence means

A substance not found in these lists is not thereby uncontrolled. National
law may be wider than the conventions — in Türkiye the relevant TUBİM and
ministerial decisions — and a new substance circulates before it is
scheduled. The finding is reported as "not in these lists, in these
editions", with the editions named.

## Forensic statement

`modules/adli_uyari.py` turns the assessment output into the paragraph that
goes into a report. Every sentence is gated on one condition and is not
written at all when that condition fails, so the statement cannot be stronger
than the finding behind it. `metin()` renders it as plain text with the sample
code, query date, evidence level, statement, recommended steps and caveats.

### Two claims, and what each costs

The statement does say "X was detected in the sample" and does say the
substance is a previously unreported new psychoactive substance — the two
conclusions a forensic report exists to carry. Neither is written on structural
agreement alone, because neither follows from it. Each is gated on the evidence
that would be needed to defend it, supplied through the optional `analitik`
argument, and when the evidence is absent the missing pieces are written out as
the work still to be done.

Identification requires four things to be on record. Three come from SWGDRUG
category A: a structure-specific confirmatory technique (GC-MS, LC-HRMS or
NMR), comparison against a certified reference standard, and a recorded
retention-time and spectral match. The fourth is that the reported name agrees
with the structure, because the statement names the substance. A cross-check
that returns "kapsam dışı" means the name was never compared against the
structure at all, and that is not a basis for naming it. With all three, the statement reads "X was detected in the
sample" and names the techniques. With any missing, it falls back to "the
structure submitted is consistent with the record for X" and each missing
condition becomes a recommendation.

Novelty requires that the control lists came back empty *and* that the
reporting databases and the literature were searched and came back empty too —
UNODC EWA, the EU Early Warning System and a literature search. With all three
negative, the statement reads that the substance is assessed as a previously
unreported new psychoactive substance, qualified in the next sentence as a
characterisation bounded by the sources searched rather than a claim that the
substance was made for the first time, and the recommendation becomes
notification to EWA and EUDA. With any of the three not searched, the branch
falls back to "not recorded in the editions consulted" and names what is left
to search. Novelty is independent of identification: an unlisted substance can
be assessed as new before its identity is analytically confirmed.

Whether salts and stereoisomers fall within the scope of control stays a legal
determination. The connectivity branch states the finding and says in terms
that the determination has not been made.

An identity mismatch between the reported name and the submitted structure
suppresses the identification statement even when the analytical evidence is
complete: if the name and the structure disagree, which substance was detected
is exactly what is unsettled.

Evidence is reported on two axes rather than one, because they move
independently: `kimlik_duzeyi` for the identity and `kontrol_duzeyi` for the
control status. A substance can be analytically confirmed and absent from every
list at once.

Recommended further testing is named, not generic, and is generated from the
specific gap: chiral column chromatography or NMR for unassigned stereocentres,
counter-ion analysis for an unresolved salt form, NMR with high-resolution mass
for full structure elucidation of a novel candidate, comparison against the
listed isomer's reference standard for a connectivity-only match. A technique
already recorded as performed is never recommended again.

The control branches are mutually exclusive and ordered strongest evidence
first — exact CAS match, same connectivity, regulatory statement only, no
match — and the branch that fires sets the evidence level. An identity
mismatch between the reported name and the submitted structure short-circuits
everything: no class and no control statement is written, because every later
sentence rests on the structure.

Recommended steps are only ever generated from a specific gap in the data —
unassigned stereocentres, a connectivity-only match, no CAS number — rather
than as a standing list of methods.

`test_adli_uyari.py` runs offline against hand-built assessment dictionaries
and asserts which statements appear and which do not: 31 checks across twelve
branches. Among them, that a mismatch suppresses the class and control
statements and still suppresses identification when the analytical evidence is
complete; that identification appears only with all three conditions on record
and falls back with any missing; that novelty appears only with all three
external searches negative and is independent of identification; that novelty
carries its scope qualifier; that a connectivity match is not promoted to a
plain control finding; that several matching classes are not collapsed to one;
that a performed technique is not recommended again; and that a repeated
sentence is not emitted twice.

## One entry, one statement

`degerlendir(veri, kontrol_sorgusu=True, analitik=None)` runs the whole chain:
structure properties, name-structure cross-check, control status, class
assignment and the statement. It returns the statement under `beyan` and its
rendered text under `beyan_metni`, so a caller no longer has to sequence the
modules by hand. The command-line path reads the analytical evidence from an
optional `analitik` field of the input JSON and prints the rendered statement
on stderr beside the JSON report. If a sub-module cannot be loaded the
assessment still completes and says what was lost under `modul_uyarilari`,
rather than failing.

`test_uctan_uca.py` covers the wiring rather than the wording, offline with the
control lookup switched off.

Writing it caught two defects, both in the identification claim and both
serious. The cross-check field comes back as `uyumlu`, `kapsam dışı` or — in
one branch — an upper-case `UYUMSUZ`, and the statement compared it
case-sensitively against the lower-case form, so a true mismatch never
short-circuited anything. Separately, identification was gated only on the
analytical conditions, so a name that had never been compared against the
structure still produced a statement naming it. Together these meant that
"Morfin" submitted with a JWH-018 structure and complete analytical evidence
was reported as morphine detected, at the highest identity level. The
comparison is now case-insensitive and name-structure agreement is the fourth
identification condition.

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
| `test_incb_listeleri.py` | offline checks on the four INCB list parsers |
| `test_adli_uyari.py` | offline branch checks on the forensic statement |
| `audit_incb_cas.py` | cross-checks every parsed CAS number against PubChem |
| `test_dogal_materyal.py` | offline checks on the non-structural records |
| `test_uctan_uca.py` | offline checks that the chain runs end to end |
| `conftest.py` | pytest paths, and exclusion of the network suite |
| `incb_cas_audit.csv` | per-record result of that cross-check |
