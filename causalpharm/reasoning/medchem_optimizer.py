"""Targeted Medicinal Chemistry Optimizer using RDKit SMARTS Reaction Transforms.

When CausalPharm detects a causal toxicity bottleneck (hERG, CYP3A4, CYP2D6, Nav1.5,
HepG2 DILI, Cell Painting stress, or SA Score > 4.5), this engine applies chemically
valid bioisosteric replacements and lipophilicity/pKa modulations to decouple off-target
binding while preserving primary target efficacy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Set, Tuple

from rdkit import Chem
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

from causalpharm.schemas import MedChemModification
from causalpharm.tools.admet import verify_admet_synthesis


@dataclass(frozen=True)
class MedChemTransform:
    name: str
    smarts: str
    bottlenecks: Tuple[str, ...]
    rationale: str


# Curated medicinal chemistry bioisostere & toxicity-mitigation SMARTS transforms
MEDCHEM_TRANSFORMS: List[MedChemTransform] = [
    MedChemTransform(
        name="Basic Amine -> Acetamide (pKa Attenuation)",
        smarts="[NX3;H1;!$(NC=O);!$(NS=O):1]>>[N:1]C(=O)C",
        bottlenecks=("hERG", "CYP2D6", "Nav1.5", "CellPainting"),
        rationale="Acylate basic secondary amine to neutralize positive charge at pH 7.4, breaking hERG Tyr652/Phe656 cation-pi and CYP2D6 Asp301 salt-bridge interactions.",
    ),
    MedChemTransform(
        name="N-Methyl Tertiary Amine -> N-Acetyl Amide (De-basicity)",
        smarts="[NX3;H0;!$(NC=O);!$(NS=O):1][CH3]>>[N:1]C(=O)C",
        bottlenecks=("hERG", "CYP2D6", "Nav1.5", "CellPainting"),
        rationale="Replace lipophilic N-methyl on basic amine with N-acetyl amide to eliminate protonation at physiological pH and boost TPSA by +17 A^2.",
    ),
    MedChemTransform(
        name="Piperidine -> Morpholine Bioisostere (pKa & LogP Reduction)",
        smarts="[C;R:1]1[C;R:2][CH2;R][C;R:3][C;R:4][N;R:5]1>>[C:1]1[C:2]O[C:3][C:4][N:5]1",
        bottlenecks=("hERG", "CYP2D6", "Nav1.5", "HepG2", "CellPainting"),
        rationale="Introduce morpholine oxygen into piperidine ring to lower amine pKa by ~2 units and reduce cLogP by ~1.0 unit while maintaining 3D ring geometry.",
    ),
    MedChemTransform(
        name="Aliphatic Basic Amine Linker -> Carboxamide Bioisostere",
        smarts="[C;H2;!R:1][NX3;H0;R:2]>>[C:1](=O)[N:2]",
        bottlenecks=("hERG", "CYP2D6", "Nav1.5", "CellPainting"),
        rationale="Convert methylene adjacent to basic cyclic amine into a neutral amide carbonyl to abolish hERG/Nav1.5 basic-amine pore block.",
    ),
    MedChemTransform(
        name="Aniline Toxicophore -> Acetamide Detoxicant",
        smarts="[c:1][NH2]>>[c:1]NC(=O)C",
        bottlenecks=("HepG2", "ADMET", "CellPainting"),
        rationale="Cap free aromatic aniline with an acetamide to block CYP-mediated quinone-imine bioactivation and DILI hepatotoxicity.",
    ),
    MedChemTransform(
        name="Nitroaromatic -> Carboxamide Bioisostere",
        smarts="[c:1][$([NX3](=O)=O),$([NX3+](=O)[O-])]>>[c:1]C(=O)N",
        bottlenecks=("HepG2", "ADMET", "CellPainting"),
        rationale="Replace mutagenic/hepatotoxic nitroaromatic group with polar primary carboxamide to remove Brenk alert and increase TPSA.",
    ),
    MedChemTransform(
        name="Aryl Chloride -> Aryl Fluoride (LogP & Metabolic Modulation)",
        smarts="[c:1]Cl>>[c:1]F",
        bottlenecks=("hERG", "CYP3A4", "HepG2", "CellPainting"),
        rationale="Swap lipophilic aryl-Cl for compact aryl-F to reduce cLogP (~0.5 units) and mitigate non-specific hydrophobic off-target binding.",
    ),
    MedChemTransform(
        name="Imidazole Heme-Binder -> Oxazole Bioisostere",
        smarts="[c:1]1[nX2][c:2][c:3][nX3:4]1>>[c:1]1o[c:2][c:3][n:4]1",
        bottlenecks=("CYP3A4", "HepG2"),
        rationale="Replace CYP3A4 heme-coordinating imidazole ring with weaker-coordinating oxazole to reduce CYP3A4 inhibition.",
    ),
    MedChemTransform(
        name="Tert-Butyl -> Hydroxymethyl Polar Cap (cLogP Reduction)",
        smarts="[c:1]C(C)(C)C>>[c:1]CO",
        bottlenecks=("hERG", "CYP3A4", "HepG2", "CellPainting", "ADMET"),
        rationale="Replace bulky lipophilic tert-butyl group with polar hydroxymethyl (-CH2OH) to drop cLogP by ~1.8 units and satisfy the 3/75 safety rule.",
    ),
    MedChemTransform(
        name="Aryl Methyl -> Hydroxymethyl Polar Modulation",
        smarts="[c:1][CH3]>>[c:1]CO",
        bottlenecks=("hERG", "CYP3A4", "HepG2", "CellPainting", "ADMET"),
        rationale="Oxidize lipophilic aryl methyl to hydroxymethyl to lower cLogP (~1.0 unit) and raise TPSA (+20 A^2), decoupling hydrophobic off-target binding.",
    ),
    MedChemTransform(
        name="Phenyl CH -> Pyridine Bioisostere (Polarity Injection)",
        smarts="[cH:1]1[c:2][c:3][c:4][c:5][c:6]1>>[n:1]1[c:2][c:3][c:4][c:5][c:6]1",
        bottlenecks=("hERG", "CYP3A4", "HepG2", "CellPainting"),
        rationale="Replace aromatic CH with endocyclic nitrogen (pyridine bioisostere) to lower cLogP (~0.7 units) and add +12.9 A^2 TPSA with minimal steric perturbation.",
    ),
    MedChemTransform(
        name="Aryl CH -> Hydroxyl Polar Vector (TPSA Increase)",
        smarts="[cH;r6:1]>>[c:1]O",
        bottlenecks=("hERG", "HepG2", "CellPainting", "CYP3A4"),
        rationale="Introduce polar phenolic hydroxyl at a solvent-exposed aromatic vector (+20.2 A^2 TPSA, -0.3 cLogP) to exit the lipophilic toxicity quadrant.",
    ),
    MedChemTransform(
        name="Aryl CH -> Carboxamide Polar Cap (Strong TPSA Boost)",
        smarts="[cH;r6:1]>>[c:1]C(=O)N",
        bottlenecks=("hERG", "HepG2", "CellPainting", "CYP3A4"),
        rationale="Append polar carboxamide at a solvent-exposed aromatic vector (+43.1 A^2 TPSA, -0.7 cLogP) to abolish residual hERG and BSEP/HepG2 binding.",
    ),
    MedChemTransform(
        name="Diaryl Hydroxyl Scaffold -> Single-Aryl Carboxamide Simplification",
        smarts="[C:1]([O:2])([c:3]1ccccc1)c2ccccc2>>[C:1]([O:2])([c:3]1ccccc1)C(=O)N",
        bottlenecks=("hERG", "SA_Score", "HepG2", "CellPainting"),
        rationale="Prune redundant second lipophilic phenyl ring in diaryl motif to a polar carboxamide, drastically lowering cLogP, MW, and hERG pi-stacking.",
    ),
    MedChemTransform(
        name="Aryl Methoxy -> Aryl Hydroxyl (Demethylation)",
        smarts="[c:1]OC>>[c:1]O",
        bottlenecks=("hERG", "CYP3A4", "HepG2", "CellPainting"),
        rationale="O-demethylate anisole substituent to expose H-bond donor and reduce lipophilicity.",
    ),
]


def _flatten_stereocenters(smiles: str) -> Optional[str]:
    """Simplify stereochemistry if SA Score > 4.5 to improve synthetic tractability."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    Chem.RemoveStereochemistry(mol)
    flat = Chem.MolToSmiles(mol, canonical=True)
    return flat if flat != Chem.MolToSmiles(Chem.MolFromSmiles(smiles), canonical=True) else None


def propose_medchem_analogs(
    parent_smiles: str,
    bottlenecks: List[str],
    visited_smiles: Set[str],
    scorer: Optional[Callable[[str], float]] = None,
    max_candidates: int = 8,
) -> List[MedChemModification]:
    """Generate and rank chemically valid medicinal chemistry analogs targeting active bottlenecks."""
    parent_mol = Chem.MolFromSmiles(parent_smiles)
    if parent_mol is None:
        return []
    parent_canonical = Chem.MolToSmiles(parent_mol, canonical=True)
    parent_admet = verify_admet_synthesis(parent_canonical)

    # Normalize bottleneck tags
    tags = set()
    for b in bottlenecks:
        bl = b.lower()
        if "herg" in bl or "qt" in bl:
            tags.add("hERG")
        if "cyp3a4" in bl:
            tags.add("CYP3A4")
        if "cyp2d6" in bl:
            tags.add("CYP2D6")
        if "nav1.5" in bl:
            tags.add("Nav1.5")
        if "hepg2" in bl or "dili" in bl or "cholest" in bl or "liver" in bl:
            tags.add("HepG2")
        if "cell painting" in bl or "mito" in bl or "apoptosis" in bl or "er stress" in bl:
            tags.add("CellPainting")
        if "sa score" in bl or "synth" in bl:
            tags.add("SA_Score")
        if "admet" in bl or "alert" in bl or "lipinski" in bl:
            tags.add("ADMET")
    if not tags:
        tags = {"hERG", "HepG2", "CellPainting"}

    # Prioritize transforms matching active bottlenecks
    prioritized = sorted(
        MEDCHEM_TRANSFORMS,
        key=lambda t: len(tags.intersection(t.bottlenecks)),
        reverse=True,
    )

    proposals: List[Tuple[float, MedChemModification]] = []
    seen_local: Set[str] = {parent_canonical, *visited_smiles}

    # Special SA-score stereocenter simplification if SA_Score bottleneck is active
    if "SA_Score" in tags:
        flat_smi = _flatten_stereocenters(parent_canonical)
        if flat_smi and flat_smi not in seen_local:
            seen_local.add(flat_smi)
            cand_admet = verify_admet_synthesis(flat_smi)
            mod = MedChemModification(
                rule_name="Stereochemical Simplification (SA Reduction)",
                rationale="Remove non-essential stereocenters to reduce retrosynthetic steps and bring SA Score below 4.5.",
                target_bottleneck="SA_Score",
                parent_smiles=parent_canonical,
                proposed_smiles=flat_smi,
                delta_clogp=round(cand_admet.clogp - parent_admet.clogp, 2),
                delta_tpsa=round(cand_admet.tpsa - parent_admet.tpsa, 2),
                delta_sa_score=round(cand_admet.sa_score - parent_admet.sa_score, 2),
            )
            score = scorer(flat_smi) if scorer else (parent_admet.sa_score - cand_admet.sa_score) * 10.0
            proposals.append((score, mod))

    for tf in prioritized:
        overlap = tags.intersection(tf.bottlenecks)
        if not overlap and len(proposals) >= max_candidates:
            continue
        try:
            rxn = AllChem.ReactionFromSmarts(tf.smarts)
            products = rxn.RunReactants((parent_mol,))
        except Exception:
            continue

        added_for_tf = 0
        for prod_tuple in products:
            if not prod_tuple:
                continue
            prod = prod_tuple[0]
            try:
                Chem.SanitizeMol(prod)
                cand_smi = Chem.MolToSmiles(prod, canonical=True)
            except Exception:
                continue
            if cand_smi in seen_local or "." in cand_smi:
                continue
            if prod.GetNumHeavyAtoms() < 10 or prod.GetNumHeavyAtoms() > 55:
                continue

            seen_local.add(cand_smi)
            try:
                cand_admet = verify_admet_synthesis(cand_smi)
            except Exception:
                continue

            # Ensure we don't make SA score drastically worse
            if cand_admet.sa_score > max(4.5, parent_admet.sa_score + 0.6):
                continue

            target_bn = ", ".join(sorted(overlap)) if overlap else tf.bottlenecks[0]
            mod = MedChemModification(
                rule_name=tf.name,
                rationale=tf.rationale,
                target_bottleneck=target_bn,
                parent_smiles=parent_canonical,
                proposed_smiles=cand_smi,
                delta_clogp=round(cand_admet.clogp - parent_admet.clogp, 2),
                delta_tpsa=round(cand_admet.tpsa - parent_admet.tpsa, 2),
                delta_sa_score=round(cand_admet.sa_score - parent_admet.sa_score, 2),
            )

            if scorer is not None:
                rank_score = scorer(cand_smi)
            else:
                # Default physicochemical improvement heuristic
                rank_score = (
                    (parent_admet.clogp - cand_admet.clogp) * 2.5
                    + (cand_admet.tpsa - parent_admet.tpsa) * 0.08
                    + (cand_admet.qed - parent_admet.qed) * 8.0
                    + len(overlap) * 1.5
                )

            proposals.append((rank_score, mod))
            added_for_tf += 1
            if added_for_tf >= 2:
                break

    proposals.sort(key=lambda item: item[0], reverse=True)
    return [m for _, m in proposals[:max_candidates]]
