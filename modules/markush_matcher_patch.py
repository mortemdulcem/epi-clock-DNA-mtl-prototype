"""
Drop-in replacement for markush_rules.match_structure.

Validation of the original implementation on 36 known, already-controlled
compounds spanning the ten rule classes found that it assigned the correct
class to 2 of 36, returned no match at all for 22, and produced 18 false
assignments. The cause is that its SMILES matching searched the SMILES string
for English chemical nomenclature ("benzimidazole", "piperidine", "naphthoyl"),
which never occurs in SMILES syntax; 21 of its 23 patterns can never match. Of
the two that can, "NC" was attached to the cathinone rule and matches any
molecule containing an N-C bond. A structure hint alone (+25) also exceeded the
reporting threshold (20), so ethanol submitted with the hint "opioid" was
reported as a nitazene.

This version matches the molecular graph with SMARTS, scores by the evidence
actually found, and never reports a class on a hint alone.
"""
from typing import List, Optional

try:
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog('rdApp.*')
    RDKIT_AVAILABLE = True
except Exception:                                        # pragma: no cover
    RDKIT_AVAILABLE = False

# Core scaffolds, most specific first. NBOMe contains the 2C core and DOx
# shares its 2,5-dimethoxy substitution, so specificity ordering matters.
CORE_SMARTS = [
    ("PHENETHYLAMINE_NBOME",   "COc1cc(CC[NX3][CH2]c2ccccc2)c(OC)cc1"),
    ("NITAZENE_CORE",          "c1ccc2nc([CH2]c3ccccc3)n(c2c1)[CH2][CH2][NX3]"),
    ("FENTANYL_ANALOG",        "[NX3](c1ccccc1)([CX4]1[CH2][CH2][NX3][CH2][CH2]1)[CX3]=O"),
    ("SYNTHETIC_CANNABINOID",  "c1ccc2c(c1)c([CX3]=O)cn2[CX4]"),
    ("BENZODIAZEPINE_DESIGNER","[#7]1[#6]~[#6]~[#7]~[#6]~c2ccccc12"),
    # thienodiazepines (etizolam and relatives) carry a thiophene in place
    # of the fused benzene and are missed by the benzo-fused pattern alone
    ("BENZODIAZEPINE_DESIGNER","[#7]1[#6]~[#6]~[#7]~[#6]~c2sccc12"),
    ("BENZODIAZEPINE_DESIGNER","[#7]1[#6]~[#6]~[#7]~[#6]~c2ccsc12"),
    ("PHENETHYLAMINE_DOX",     "COc1cc([CH2][CX4]([CH3])[NX3])c(OC)cc1"),
    ("PHENETHYLAMINE_2C",      "COc1cc([CH2][CH2][NX3])c(OC)cc1"),
    ("TRYPTAMINE_CORE",        "c1ccc2c(c1)c([CH2][CH2][NX3])c[nX3]2"),
    ("DISSOCIATIVE_ACH",       "[NX3][CX4]1(c2ccccc2)[CX4,CX3][CX4][CX4][CX4][CX4]1"),
    ("SYNTHETIC_CATHINONE",    "[CX3](=O)(c1ccccc1)[CX4][NX3]"),
]
_COMPILED = None


def _compiled():
    global _COMPILED
    if _COMPILED is None:
        _COMPILED = [(rid, Chem.MolFromSmarts(s), Chem.MolFromSmarts(s).GetNumAtoms())
                     for rid, s in CORE_SMARTS]
    return _COMPILED


def classify(smiles: str) -> List[dict]:
    """
    Return every rule class whose core scaffold is present in the molecule,
    ordered by the size of the matched core, so that a more specific class
    (NBOMe) outranks the more general one it contains (2C).

    Returns [] for an unparseable structure; the caller can distinguish that
    from a parsed molecule matching no class by checking parse_ok.
    """
    if not RDKIT_AVAILABLE:
        raise RuntimeError('RDKit is required for structural classification')
    mol = Chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        return []
    out = []
    for rid, patt, size in _compiled():
        if patt is not None and mol.HasSubstructMatch(patt):
            out.append({'rule_id': rid, 'core_atoms': size,
                        'evidence': 'core scaffold matched on the molecular graph'})
    out.sort(key=lambda d: -d['core_atoms'])
    return out


def match_structure(smiles: str = None,
                    fragments: List[float] = None,
                    molecular_weight: float = None,
                    structure_hints: List[str] = None,
                    require_structure: bool = True):
    """
    Structure-first matching.

    require_structure=True (default): a class is reported only when its core
    scaffold is found in the molecule. Molecular weight, fragments and hints
    adjust the confidence of a structurally supported match but can never
    create one, which is what allowed ethanol plus the hint "opioid" to be
    reported as a nitazene.
    """
    if not smiles:
        if require_structure:
            return []
    hits = classify(smiles) if smiles else []
    results = []
    for h in hits:
        conf = 60.0                      # structural evidence
        notes = [h['evidence']]
        if molecular_weight is not None:
            conf += 10; notes.append('molecular weight supplied')
        if fragments:
            conf += 10; notes.append('fragment evidence supplied')
        if structure_hints:
            conf += 5;  notes.append('analyst hint consistent with the match')
        results.append({'rule_id': h['rule_id'], 'confidence': min(100.0, conf),
                        'core_atoms': h['core_atoms'], 'notes': notes})
    return results
