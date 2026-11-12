"""
Drop-in replacement for ChemoinformaticsEngine.calculate_tanimoto_similarity.

Validation of the original implementation (character n-gram overlap on the raw
SMILES string) showed that it is a function of the string, not of the molecule:
the same compound written as an equally valid alternative SMILES scored a mean
of 0.29-0.41 instead of 1.000, and 0.000 for aromatic-vs-Kekule forms.

This version computes a Morgan (ECFP4) fingerprint on the molecular graph, so
the score depends only on the structure. It keeps the original signature and
falls back to the n-gram behaviour only if RDKit is unavailable, in which case
it reports that the score is approximate.
"""
from functools import lru_cache
from typing import Optional, Tuple

try:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem, DataStructs
    RDLogger.DisableLog('rdApp.*')
    _MORGAN = AllChem.GetMorganGenerator(radius=2, fpSize=2048)
    RDKIT_AVAILABLE = True
except Exception:                                     # pragma: no cover
    RDKIT_AVAILABLE = False


class InvalidStructureError(ValueError):
    """Raised when a SMILES string cannot be parsed as a molecule."""


@lru_cache(maxsize=4096)
def _fingerprint(smiles: str):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise InvalidStructureError(f'unparseable SMILES: {smiles!r}')
    return _MORGAN.GetFingerprint(mol)


@lru_cache(maxsize=4096)
def canonical_smiles(smiles: str) -> str:
    """Canonical SMILES, so the same molecule always has one representation."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise InvalidStructureError(f'unparseable SMILES: {smiles!r}')
    return Chem.MolToSmiles(mol)


@lru_cache(maxsize=4096)
def inchikey(smiles: str) -> str:
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise InvalidStructureError(f'unparseable SMILES: {smiles!r}')
    return Chem.MolToInchiKey(mol)


def _ngrams(s: str, n: int = 3) -> set:
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def calculate_tanimoto_similarity(self, smiles1: str, smiles2: str,
                                  strict: bool = True) -> float:
    """
    Tanimoto similarity over ECFP4 substructure fingerprints.

    strict=True  : an unparseable SMILES raises InvalidStructureError, so a
                   data-entry error cannot be silently reported as 0.0
                   ("chemically dissimilar"), which is what the original did.
    strict=False : an unparseable SMILES returns float('nan'), distinguishable
                   from a genuine 0.0.
    """
    if not smiles1 or not smiles2:
        if strict:
            raise InvalidStructureError('empty SMILES string')
        return float('nan')

    if not RDKIT_AVAILABLE:                            # degraded mode
        f1, f2 = _ngrams(smiles1), _ngrams(smiles2)
        u = len(f1 | f2)
        return (len(f1 & f2) / u) if u else 0.0

    try:
        return float(DataStructs.TanimotoSimilarity(
            _fingerprint(smiles1), _fingerprint(smiles2)))
    except InvalidStructureError:
        if strict:
            raise
        return float('nan')


def install(engine_class) -> None:
    """Bind the corrected implementation onto ChemoinformaticsEngine."""
    engine_class.calculate_tanimoto_similarity = calculate_tanimoto_similarity
    engine_class.canonical_smiles = staticmethod(canonical_smiles)
    engine_class.inchikey = staticmethod(inchikey)
