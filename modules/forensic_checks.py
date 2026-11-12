"""
Mechanical checks behind the forensic decision-support rules.

Several of the evaluation rules in the decision-support prompt are claims that
can be settled by computation rather than left to language: whether a proposed
stereochemical change is possible at all for a given structure, which category a
difference between two samples falls into, and how far an accurate mass or a
molecular formula goes towards an identification. Those are implemented here so
that the answer does not depend on how the question is phrased.

Nothing in this module proposes, enumerates or modifies a structure. Every
function takes structures that are already in hand and reports what can and
cannot be concluded from them.
"""
from typing import Dict, List, Optional

from rdkit import Chem, RDLogger
from rdkit.Chem import rdMolDescriptors
from rdkit.Chem.Descriptors import ExactMolWt
from rdkit.Chem.SaltRemover import SaltRemover

RDLogger.DisableLog('rdApp.*')
_REMOVER = SaltRemover()

VERIFIED = 'Doğrulanmış'
PRELIMINARY = 'Ön tanımlama'
UNCERTAIN = 'Belirsiz'


class UnparseableStructure(ValueError):
    """The supplied structure could not be read as a molecule."""


def _mol(smiles: str) -> Chem.Mol:
    mol = Chem.MolFromSmiles(smiles) if smiles else None
    if mol is None:
        raise UnparseableStructure(f'unparseable structure: {smiles!r}')
    return mol


def stereocentres(smiles: str) -> int:
    """Number of stereogenic centres, assigned or not."""
    mol = _mol(smiles)
    Chem.AssignStereochemistry(mol, cleanIt=True, force=True,
                               flagPossibleStereoCenters=True)
    return len(Chem.FindMolChiralCenters(mol, includeUnassigned=True,
                                         useLegacyImplementation=False))


def check_stereochemical_claim(smiles: str, claim: str) -> Dict:
    """
    Rule 2 of the decision-support prompt, made mechanical.

    Racemisation requires at least one stereogenic centre; epimerisation
    requires at least two. A claim that fails this test is rejected on the
    structure, not on judgement.
    """
    n = stereocentres(smiles)
    claim_l = (claim or '').lower()
    if 'rasem' in claim_l or 'racem' in claim_l:
        need, label = 1, 'rasemizasyon'
    elif 'epimer' in claim_l:
        need, label = 2, 'epimerizasyon'
    else:
        return {'applicable': None, 'stereocentres': n,
                'note': 'İddia stereokimyasal bir değişiklik belirtmiyor; '
                        'bu kontrol uygulanmaz.'}
    ok = n >= need
    return {
        'applicable': ok,
        'claim': label,
        'stereocentres': n,
        'required': need,
        'note': (f'{label} için en az {need} stereojenik merkez gerekir; '
                 f'yapıda {n} merkez var.'
                 + ('' if ok else ' İddia bu yapı için geçerli değil.')),
    }


def difference_category(smiles_a: str, smiles_b: str) -> Dict:
    """
    Rule 3 of the prompt, made mechanical.

    Classifies the difference between two structures using the layers of the
    InChIKey and the molecular formula, which separate connectivity from
    stereochemistry, and the parent from its counter-ions.
    """
    a, b = _mol(smiles_a), _mol(smiles_b)
    ka, kb = Chem.MolToInchiKey(a), Chem.MolToInchiKey(b)
    fa = rdMolDescriptors.CalcMolFormula(a)
    fb = rdMolDescriptors.CalcMolFormula(b)
    pa = _REMOVER.StripMol(a, dontRemoveEverything=True)
    pb = _REMOVER.StripMol(b, dontRemoveEverything=True)
    kpa, kpb = Chem.MolToInchiKey(pa), Chem.MolToInchiKey(pb)

    if ka == kb:
        cat, note = 'Fark yok', 'İki yapı aynı bileşiği tanımlıyor.'
    elif ka.split('-')[0] == kb.split('-')[0]:
        cat = 'Stereokimyasal farklılık'
        note = ('Bağlanma düzeni aynı, stereokimya farklı. Kiral olmayan '
                'yöntemler bu farkı göstermeyebilir.')
    elif kpa.split('-')[0] == kpb.split('-')[0]:
        cat = 'Tuz / protonlanma / solvat farklılığı'
        note = ('Ana yapı aynı; karşı iyon veya çözücü bileşeni farklı. '
                'Kovalent yapının değiştiğini tek başına göstermez.')
    elif fa == fb:
        cat = 'Konstitüsyonel izomerlik'
        note = ('Aynı molekül formülü ve aynı doğru kütle, farklı bağlanma '
                'düzeni. Kütleye dayalı ayrım yeterli değildir.')
    else:
        cat = 'Farklı bileşim'
        note = 'Molekül formülleri farklı.'

    return {'category': cat, 'note': note,
            'inchikey_a': ka, 'inchikey_b': kb,
            'formula_a': fa, 'formula_b': fb,
            'exact_mass_a': round(ExactMolWt(a), 4),
            'exact_mass_b': round(ExactMolWt(b), 4)}


def formula_ambiguity(formula: str, reference: Dict[str, str]) -> Dict:
    """
    Rule 6 of the prompt, made mechanical.

    Reports how many compounds of a reference collection share a molecular
    formula, so that a formula or accurate-mass match is reported with the
    isomer ambiguity it actually carries. `reference` maps a name to a SMILES.
    """
    hits = []
    for name, smi in reference.items():
        try:
            if rdMolDescriptors.CalcMolFormula(_mol(smi)) == formula:
                hits.append(name)
        except UnparseableStructure:
            continue
    return {
        'formula': formula,
        'matches_in_reference': sorted(hits),
        'count': len(hits),
        'identity_status': VERIFIED if len(hits) == 1 else
                           (UNCERTAIN if len(hits) > 1 else PRELIMINARY),
        'note': ('Bu formülü referans kümesinde yalnızca bir bileşik taşıyor; '
                 'yine de izomer ayrımı için uygun yöntem gerekir.'
                 if len(hits) == 1 else
                 f'Bu formülü referans kümesinde {len(hits)} bileşik paylaşıyor; '
                 'formül veya doğru kütle eşleşmesi tek başına kimlik '
                 'doğrulaması sayılamaz.' if len(hits) > 1 else
                 'Referans kümesinde bu formülü taşıyan bileşik yok. Bu, '
                 'bileşiğin yeni olduğu anlamına gelmez; referans kümesinin '
                 'kapsamı dışında olduğunu gösterir.'),
    }
