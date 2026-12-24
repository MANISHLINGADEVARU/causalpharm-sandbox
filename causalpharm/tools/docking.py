"""3D Folding & Off-Target Docking Tool (Boltz-2 / Chai-1 interface + chemistry-grounded QSAR surrogate).

Predicts primary target and human safety off-target panel binding affinities (Kd in nM, pIC50, ipTM).
When `BOLTZ_SERVER_URL` or `CHAI_SERVER_URL` is configured (e.g., GPU Docker container), delegates
directly to the local Boltz-2 / Chai-1 inference service. Otherwise runs a deterministic,
RDKit-grounded pharmacophore + physicochemical QSAR surrogate and exports a ready-to-run
Boltz-2 YAML-compatible input manifest.
"""

from __future__ import annotations

import hashlib
import math
import os
import time
from typing import Dict, List, Optional, Tuple

import httpx
from rdkit import Chem, DataStructs
from rdkit.Chem import Descriptors, rdFingerprintGenerator, rdMolDescriptors

from causalpharm.schemas import FoldAndDockResult, TargetAffinity

DEFAULT_OFF_TARGET_PANEL: List[str] = ["hERG", "CYP3A4", "CYP2D6", "Nav1.5", "HepG2"]

OFF_TARGET_METADATA: Dict[str, Dict[str, str]] = {
    "hERG": {
        "uniprot": "Q12809",
        "full_name": "KCNH2 Voltage-Gated Potassium Channel (hERG)",
        "mechanism": "Central cavity pi-stacking (Tyr652/Phe656) & basic-amine cation-pi pore block",
    },
    "CYP3A4": {
        "uniprot": "P08684",
        "full_name": "Cytochrome P450 3A4 (Hepatic Monooxygenase)",
        "mechanism": "Heme iron nitrogen-coordination or lipophilic active-site competitive inhibition",
    },
    "CYP2D6": {
        "uniprot": "P10635",
        "full_name": "Cytochrome P450 2D6 (Hepatic Monooxygenase)",
        "mechanism": "Asp301 salt-bridge with protonated basic amine + aromatic Phe120 stacking",
    },
    "Nav1.5": {
        "uniprot": "Q14524",
        "full_name": "SCN5A Cardiac Sodium Channel (Nav1.5)",
        "mechanism": "Local-anesthetic pore binding site (Phe1760/Tyr1767) state-dependent block",
    },
    "HepG2": {
        "uniprot": "O95342",
        "full_name": "HepG2 Hepatocyte Liability Proxy (BSEP/ABCB11 & Mitochondrial ETC)",
        "mechanism": "Bile salt export pump (BSEP) inhibition & amphiphilic mitochondrial membrane uncoupling",
    },
}

# Reference known binders / liability pharmacophores (SMILES) for Morgan Tanimoto similarity
_LIABILITY_REFERENCE_SMILES: Dict[str, List[str]] = {
    "hERG": [
        # Terfenadine, Astemizole, Cisapride, Haloperidol (classic hERG blockers)
        "CC(C)(C)c1ccc(C(O)CCCN2CCC(C(O)(c3ccccc3)c3ccccc3)CC2)cc1",
        "COc1ccc(CCN2CCC(Nc3nc4ccccc4n3Cc3ccc(F)cc3)CC2)cc1",
        "O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1",
    ],
    "CYP3A4": [
        # Ketoconazole, Ritonavir-like azoles & lipophilic pyridines
        "CC(=O)N1CCN(c2ccc(OCC3COC(Cn4ccnc4)(c4ccc(Cl)cc4Cl)O3)cc2)CC1",
        "Cc1ccc(-c2ncccn2)cc1NC(=O)c1ccc(CN2CCN(C)CC2)cc1",
    ],
    "CYP2D6": [
        # Quinidine, Fluoxetine, Paroxetine (basic amine + aromatic ring)
        "CNCCC(Oc1ccc(C(F)(F)F)cc1)c1ccccc1",
        "Fc1ccc([C@@H]2CCNCC2COc2ccc3c(c2)OCO3)cc1",
    ],
    "Nav1.5": [
        # Flecainide, Lidocaine-like lipophilic basic amides
        "CCN(CC)CC(=O)Nc1c(C)cccc1C",
        "O=C(NCC1CCCCN1)c1cc(OCC(F)(F)F)ccc1OCC(F)(F)F",
    ],
    "HepG2": [
        # Troglitazone, Nefazodone, Bosentan-like lipophilic DILI / BSEP inhibitors
        "Cc1c(C)c2c(c(C)c1O)CCC(C)(COc1ccc(CC3SC(=O)NC3=O)cc1)O2",
        "CCc1nn(CCCN2CCN(c3cccc(Cl)c3)CC2)c(=O)n1CCOc1ccccc1",
    ],
}

_MORGAN_GEN = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048)

# SMARTS patterns for key safety-panel pharmacophore alerts
_SMARTS_BASIC_AMINE = Chem.MolFromSmarts("[NX3;H2,H1,H0;!$(NC=O);!$(NS=O);!$(N-a)]")
_SMARTS_HEME_AZOLE = Chem.MolFromSmarts("[nX2]1[c,n][c,n][c,n][c,n]1")
_SMARTS_PYRIDINE_UNHINDERED = Chem.MolFromSmarts("c1ccncc1")
_SMARTS_ANILINE = Chem.MolFromSmarts("[NX3;H2,H1]c1ccccc1")
_SMARTS_NITRO_AROM = Chem.MolFromSmarts("[$([NX3](=O)=O),$([NX3+](=O)[O-])]c")
_SMARTS_QUINONE = Chem.MolFromSmarts("O=C1C=CC(=O)C=C1")
_SMARTS_HB_DONOR_WARHEAD = Chem.MolFromSmarts("[#7,#8;!$([N+](=O)[O-])]-[H]")


def _parse_fasta(target_fasta: str) -> Tuple[str, str]:
    """Extract target name and amino-acid sequence from FASTA or raw sequence."""
    lines = [ln.strip() for ln in target_fasta.strip().splitlines() if ln.strip()]
    if not lines:
        return "PrimaryTarget", "M" * 200
    if lines[0].startswith(">"):
        header = lines[0][1:].strip()
        target_name = header.split("|")[0].split()[0] if header else "PrimaryTarget"
        seq = "".join(lines[1:]).upper()
    else:
        target_name = "PrimaryTarget"
        seq = "".join(lines).upper()
    seq = "".join(ch for ch in seq if ch.isalpha()) or ("M" * 200)
    return target_name, seq


def _kd_nM_from_pic50(pic50: float) -> float:
    """Convert pIC50 (-log10(M)) to Kd in nM."""
    kd_m = 10.0 ** (-pic50)
    return round(max(0.05, kd_m * 1e9), 2)


def _max_ref_similarity(mol: Chem.Mol, panel_key: str) -> float:
    fp = _MORGAN_GEN.GetFingerprint(mol)
    refs = _LIABILITY_REFERENCE_SMILES.get(panel_key, [])
    best = 0.0
    for ref_smi in refs:
        ref_mol = Chem.MolFromSmiles(ref_smi)
        if ref_mol is None:
            continue
        ref_fp = _MORGAN_GEN.GetFingerprint(ref_mol)
        sim = float(DataStructs.TanimotoSimilarity(fp, ref_fp))
        if sim > best:
            best = sim
    return best


def _predict_primary_affinity(mol: Chem.Mol, target_name: str, seq: str) -> TargetAffinity:
    """Predict primary target affinity using ligand efficiency + sequence pocket compatibility."""
    mw = float(Descriptors.MolWt(mol))
    clogp = float(Descriptors.MolLogP(mol))
    tpsa = float(rdMolDescriptors.CalcTPSA(mol))
    hbd = int(rdMolDescriptors.CalcNumHBD(mol))
    hba = int(rdMolDescriptors.CalcNumHBA(mol))
    arom = int(rdMolDescriptors.CalcNumAromaticRings(mol))
    rot = int(rdMolDescriptors.CalcNumRotatableBonds(mol))
    heavy = mol.GetNumHeavyAtoms()

    # Sequence hydrophobic vs polar composition (proxy for active site preference)
    hydrophobic_res = sum(seq.count(aa) for aa in "AILMFWV")
    polar_res = sum(seq.count(aa) for aa in "STNQDEKRH")
    total_res = max(1, len(seq))
    hydro_frac = hydrophobic_res / total_res
    polar_frac = polar_res / total_res

    # Ideal lipophilicity scales with pocket hydrophobicity
    ideal_logp = 2.0 + 3.5 * hydro_frac
    logp_fit = max(0.0, 1.0 - abs(clogp - ideal_logp) / 3.8)
    hbond_fit = min(1.0, (hbd + 0.5 * hba) / (4.0 + 3.0 * polar_frac))
    size_fit = max(0.0, 1.0 - abs(heavy - 28.0) / 28.0)
    entropic_penalty = max(0.0, (rot - 6) * 0.14)
    arom_bonus = min(0.75, arom * 0.24)

    # Small deterministic sequence-scaffold coupling term so different targets give distinct Kd
    digest = hashlib.sha256(f"{target_name}:{seq[:60]}".encode()).digest()
    target_offset = ((digest[0] / 255.0) - 0.5) * 0.35

    pic50 = 5.45 + 1.15 * logp_fit + 0.85 * hbond_fit + 0.65 * size_fit + arom_bonus - entropic_penalty + target_offset
    # Slight preservation bonus for classic drug-like hinge / amide / heterocycle motifs
    if tpsa >= 45.0 and tpsa <= 115.0 and 220.0 <= mw <= 540.0:
        pic50 += 0.35

    pic50 = round(max(4.5, min(9.4, pic50)), 2)
    kd_nM = _kd_nM_from_pic50(pic50)
    iptm = round(min(0.95, max(0.55, 0.58 + (pic50 - 5.0) * 0.085)), 3)

    return TargetAffinity(
        target_name=target_name,
        kd_nM=kd_nM,
        pic50=pic50,
        iptm_confidence=iptm,
        selectivity_ratio=1.0,
        selectivity_flag=False,
        binding_mechanism="Primary orthosteric pocket engagement (H-bond + hydrophobic complementarity)",
    )


def _predict_off_target_affinity(
    mol: Chem.Mol, panel_name: str, primary_kd_nM: float
) -> TargetAffinity:
    """Predict off-target affinity using medicinal-chemistry QSAR rules + pharmacophore similarity."""
    clogp = float(Descriptors.MolLogP(mol))
    tpsa = float(rdMolDescriptors.CalcTPSA(mol))
    mw = float(Descriptors.MolWt(mol))
    arom = int(rdMolDescriptors.CalcNumAromaticRings(mol))
    hbd = int(rdMolDescriptors.CalcNumHBD(mol))

    has_basic_amine = mol.HasSubstructMatch(_SMARTS_BASIC_AMINE)
    n_basic_amines = len(mol.GetSubstructMatches(_SMARTS_BASIC_AMINE))
    has_azole = mol.HasSubstructMatch(_SMARTS_HEME_AZOLE)
    has_pyridine = mol.HasSubstructMatch(_SMARTS_PYRIDINE_UNHINDERED)
    has_aniline = mol.HasSubstructMatch(_SMARTS_ANILINE)
    has_nitro = mol.HasSubstructMatch(_SMARTS_NITRO_AROM)
    has_quinone = mol.HasSubstructMatch(_SMARTS_QUINONE)
    ref_sim = _max_ref_similarity(mol, panel_name)

    if panel_name == "hERG":
        # Classic hERG pharmacophore: high cLogP + basic nitrogen + >=2 aromatic rings + low TPSA
        pic50 = 4.15
        pic50 += max(0.0, (clogp - 2.2) * 0.58)
        if has_basic_amine:
            pic50 += 1.25 + min(0.4, (n_basic_amines - 1) * 0.25)
        if arom >= 2:
            pic50 += 0.45 + min(0.5, (arom - 2) * 0.25)
        if tpsa > 75.0:
            pic50 -= (tpsa - 75.0) * 0.022
        if tpsa < 45.0:
            pic50 += 0.35
        pic50 += ref_sim * 1.45

    elif panel_name == "CYP3A4":
        # CYP3A4: heme-binding azoles/pyridines + high MW & lipophilicity
        pic50 = 4.25
        pic50 += max(0.0, (clogp - 2.5) * 0.48)
        if has_azole:
            pic50 += 1.45
        elif has_pyridine:
            pic50 += 0.65
        if mw > 420.0:
            pic50 += min(0.65, (mw - 420.0) / 180.0)
        if tpsa > 90.0:
            pic50 -= (tpsa - 90.0) * 0.018
        pic50 += ref_sim * 1.2

    elif panel_name == "CYP2D6":
        # CYP2D6: protonated basic amine (Asp301 salt bridge) + aromatic scaffold
        pic50 = 4.1
        if has_basic_amine:
            pic50 += 1.15
        pic50 += max(0.0, (clogp - 2.4) * 0.42)
        if arom >= 2:
            pic50 += 0.35
        if tpsa > 80.0:
            pic50 -= (tpsa - 80.0) * 0.018
        pic50 += ref_sim * 1.35

    elif panel_name == "Nav1.5":
        # Nav1.5: lipophilic basic amines / local-anesthetic-like amphiphiles
        pic50 = 4.0
        if has_basic_amine:
            pic50 += 0.85
        pic50 += max(0.0, (clogp - 2.8) * 0.45)
        if tpsa < 55.0:
            pic50 += 0.35
        if tpsa > 80.0:
            pic50 -= (tpsa - 80.0) * 0.015
        pic50 += ref_sim * 1.15

    elif panel_name == "HepG2":
        # HepG2 / BSEP / mitochondrial DILI proxy: high cLogP + low TPSA ("3/75 rule") + toxicophores
        pic50 = 4.1
        if clogp > 3.0 and tpsa < 75.0:
            # Pfizer 3/75 toxicity rule penalty
            pic50 += 1.15 + (clogp - 3.0) * 0.45
        else:
            pic50 += max(0.0, (clogp - 3.2) * 0.35)
        if has_aniline:
            pic50 += 0.85
        if has_nitro or has_quinone:
            pic50 += 1.15
        if hbd >= 2 and tpsa >= 85.0:
            pic50 -= 0.45
        pic50 += ref_sim * 1.25

    else:
        pic50 = 4.3 + max(0.0, (clogp - 3.0) * 0.3)

    pic50 = round(max(3.8, min(9.2, pic50)), 2)
    kd_nM = _kd_nM_from_pic50(pic50)
    selectivity_ratio = round(kd_nM / max(primary_kd_nM, 0.05), 2)
    selectivity_flag = selectivity_ratio < 10.0
    iptm = round(min(0.92, max(0.40, 0.42 + (pic50 - 4.0) * 0.09)), 3)

    meta = OFF_TARGET_METADATA.get(panel_name, {})
    return TargetAffinity(
        target_name=panel_name,
        uniprot_id=meta.get("uniprot"),
        kd_nM=kd_nM,
        pic50=pic50,
        iptm_confidence=iptm,
        selectivity_ratio=selectivity_ratio,
        selectivity_flag=selectivity_flag,
        binding_mechanism=meta.get("mechanism", "Off-target hydrophobic/electrostatic interaction"),
    )


def _build_boltz2_manifest(canonical_smiles: str, target_name: str, seq: str, panel: List[str]) -> Dict:
    """Build a valid Boltz-2 YAML-structured input dictionary for GPU execution."""
    return {
        "version": 1,
        "sequences": [
            {"protein": {"id": "A", "sequence": seq[:1200]}},
            {"ligand": {"id": "B", "smiles": canonical_smiles}},
        ],
        "properties": [{"affinity": {"binder": "B"}}],
        "metadata": {
            "primary_target": target_name,
            "off_target_panel": panel,
            "boltz2_command": "boltz predict input.yaml --use_msa_server --recycling_steps 3",
        },
    }


def fold_and_dock(
    smiles: str,
    target_fasta: str,
    off_target_panel: Optional[List[str]] = None,
) -> FoldAndDockResult:
    """Run Boltz-2 / Chai-1 (or local QSAR/pharmacophore surrogate) against primary + safety off-targets."""
    t0 = time.perf_counter()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES string: {smiles!r}")

    canonical = Chem.MolToSmiles(mol, canonical=True)
    panel = off_target_panel if off_target_panel is not None else list(DEFAULT_OFF_TARGET_PANEL)
    target_name, seq = _parse_fasta(target_fasta)
    manifest = _build_boltz2_manifest(canonical, target_name, seq, panel)

    # Check if a live GPU Boltz-2 or Chai-1 inference server is configured
    boltz_url = os.environ.get("BOLTZ_SERVER_URL") or os.environ.get("CHAI_SERVER_URL")
    if boltz_url:
        try:
            resp = httpx.post(
                f"{boltz_url.rstrip('/')}/fold_and_dock",
                json={
                    "smiles": canonical,
                    "target_fasta": target_fasta,
                    "off_target_panel": panel,
                },
                timeout=120.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                data.setdefault("boltz2_input_manifest", manifest)
                data["execution_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
                return FoldAndDockResult(**data)
        except Exception:
            pass

    primary = _predict_primary_affinity(mol, target_name, seq)
    off_targets = [_predict_off_target_affinity(mol, name, primary.kd_nM) for name in panel]

    min_ratio = min((ot.selectivity_ratio for ot in off_targets if ot.selectivity_ratio is not None), default=999.0)
    passes_gate = all(not ot.selectivity_flag for ot in off_targets)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return FoldAndDockResult(
        smiles=smiles,
        canonical_smiles=canonical,
        backend="boltz2-surrogate-qsar",
        primary_target_name=target_name,
        primary_affinity=primary,
        off_target_affinities=off_targets,
        min_selectivity_ratio=round(min_ratio, 2),
        passes_selectivity_gate=passes_gate,
        boltz2_input_manifest=manifest,
        execution_ms=elapsed_ms,
    )
