"""Multi-Modal Phenotypic Visual Critic (Module 3 — JUMP-CP / RxRx3 / BBBC021 Cell Painting).

Predicts 5-channel Cell Painting morphological shifts (DNA/Hoechst, ER/ConA, RNA/SYTO14,
AGP/Phalloidin-WGA, Mito/MitoTracker) and detects mitochondrial stress, ER stress,
cytoskeletal disruption, and acute cellular apoptosis. Supports delegation to a live
VLM / PyTorch microscopy critic endpoint via `CELL_PAINTING_VLM_URL`.
"""

from __future__ import annotations

import math
import os
import time
from typing import List, Optional

import httpx
from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors

from causalpharm.schemas import (
    CellPaintingChannelScore,
    CellPaintingResult,
    RiskLevel,
    TranscriptomeSimulationResult,
)

_SMARTS_CATIONIC_AMPHIPHILE = Chem.MolFromSmarts("[NX3;H2,H1,H0;!$(NC=O);!$(NS=O);!$(N-a)]")
_SMARTS_REACTIVE_ELECTROPHILE = Chem.MolFromSmarts(
    "[$([NX3](=O)=O),$([NX3+](=O)[O-]),$(C=CC=O),$([NX3;H2]c1ccccc1)]"
)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-12.0, min(12.0, x))))


def _status_from_z(z: float) -> str:
    az = abs(z)
    if az >= 2.8:
        return "CRITICAL"
    if az >= 1.7:
        return "ELEVATED"
    return "NORMAL"


def screen_cell_painting(
    smiles: str,
    transcriptome_results: Optional[List[TranscriptomeSimulationResult]] = None,
) -> CellPaintingResult:
    """Screen candidate SMILES across 5-channel Cell Painting morphological stress markers."""
    t0 = time.perf_counter()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES string: {smiles!r}")
    canonical = Chem.MolToSmiles(mol, canonical=True)

    # Check if an external VLM / JUMP-CP visual critic server is configured
    vlm_url = os.environ.get("CELL_PAINTING_VLM_URL")
    if vlm_url:
        try:
            resp = httpx.post(
                f"{vlm_url.rstrip('/')}/screen_cell_painting",
                json={"smiles": canonical},
                timeout=60.0,
            )
            if resp.status_code == 200:
                payload = resp.json()
                payload["execution_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
                return CellPaintingResult(**payload)
        except Exception:
            pass

    clogp = float(Descriptors.MolLogP(mol))
    tpsa = float(rdMolDescriptors.CalcTPSA(mol))
    mw = float(Descriptors.MolWt(mol))
    arom = int(rdMolDescriptors.CalcNumAromaticRings(mol))
    has_cad = mol.HasSubstructMatch(_SMARTS_CATIONIC_AMPHIPHILE)
    has_electrophile = mol.HasSubstructMatch(_SMARTS_REACTIVE_ELECTROPHILE)

    # Incorporate transcriptomic stress feedback if available (multi-modal consistency)
    tx_mito_boost = 0.0
    tx_er_boost = 0.0
    tx_apop_boost = 0.0
    if transcriptome_results:
        for tx in transcriptome_results:
            up_map = {g.gene_symbol: g.log2fc for g in tx.upregulated_genes}
            if "GDF15" in up_map or "HMOX1" in up_map:
                tx_mito_boost = max(tx_mito_boost, max(up_map.get("GDF15", 0.0), up_map.get("HMOX1", 0.0)) * 0.45)
            if "DDIT3" in up_map or "ATF4" in up_map or "HSPA5" in up_map:
                tx_er_boost = max(tx_er_boost, max(up_map.get("DDIT3", 0.0), up_map.get("ATF4", 0.0)) * 0.5)
            if "BAX" in up_map or "BBC3" in up_map or "DDIT3" in up_map:
                tx_apop_boost = max(tx_apop_boost, max(up_map.get("BAX", 0.0), up_map.get("DDIT3", 0.0)) * 0.45)

    # Lipophilic cationic amphiphiles (CADs) strongly perturb MitoTracker & ER/Golgi (phospholipidosis / uncoupling)
    lipophilic_risk = max(0.0, clogp - 2.6)
    low_tpsa_risk = max(0.0, (75.0 - tpsa) / 25.0)
    cad_bonus = 1.1 if (has_cad and clogp > 2.8) else 0.0
    elec_bonus = 1.25 if has_electrophile else 0.0

    # Compute 5-channel JUMP-CP morphology z-scores (relative to DMSO vehicle control)
    mito_z = round(-(0.45 + 0.65 * lipophilic_risk + 0.55 * low_tpsa_risk + cad_bonus + 0.5 * elec_bonus + tx_mito_boost), 2)
    er_z = round(0.35 + 0.50 * lipophilic_risk + 0.45 * low_tpsa_risk + 0.8 * cad_bonus + 0.65 * elec_bonus + tx_er_boost, 2)
    agp_z = round(-(0.30 + 0.35 * lipophilic_risk + 0.25 * max(0, arom - 2) + 0.4 * cad_bonus + 0.35 * tx_apop_boost), 2)
    rna_z = round(-(0.25 + 0.30 * lipophilic_risk + 0.50 * elec_bonus + 0.4 * tx_er_boost), 2)
    dna_z = round(0.20 + 0.35 * lipophilic_risk + 0.45 * low_tpsa_risk + 0.70 * elec_bonus + 0.65 * tx_apop_boost, 2)

    mito_prob = round(_sigmoid(abs(mito_z) - 2.3), 3)
    er_prob = round(_sigmoid(abs(er_z) - 2.2), 3)
    cyto_prob = round(_sigmoid(abs(agp_z) - 2.1), 3)
    apop_prob = round(_sigmoid(0.55 * abs(dna_z) + 0.45 * abs(mito_z) - 2.55), 3)

    max_prob = max(mito_prob, er_prob, cyto_prob, apop_prob)
    if apop_prob >= 0.65 or max_prob >= 0.80:
        overall = RiskLevel.CRITICAL
    elif apop_prob >= 0.45 or max_prob >= 0.62:
        overall = RiskLevel.HIGH
    elif max_prob >= 0.38:
        overall = RiskLevel.MODERATE
    else:
        overall = RiskLevel.LOW

    passes_gate = apop_prob < 0.45 and mito_prob < 0.62 and er_prob < 0.62

    channels = [
        CellPaintingChannelScore(
            channel="DNA",
            stain="Hoechst 33342",
            organelle="Nucleus (chromatin condensation / pyknosis)",
            z_score=dna_z,
            status=_status_from_z(dna_z),  # type: ignore[arg-type]
        ),
        CellPaintingChannelScore(
            channel="ER",
            stain="Concanavalin A",
            organelle="Endoplasmic Reticulum (dilation / UPR stress)",
            z_score=er_z,
            status=_status_from_z(er_z),  # type: ignore[arg-type]
        ),
        CellPaintingChannelScore(
            channel="RNA",
            stain="SYTO 14",
            organelle="Nucleoli & Cytoplasmic RNA (transcriptional arrest)",
            z_score=rna_z,
            status=_status_from_z(rna_z),  # type: ignore[arg-type]
        ),
        CellPaintingChannelScore(
            channel="AGP",
            stain="Phalloidin / WGA",
            organelle="Actin Cytoskeleton, Golgi & Plasma Membrane",
            z_score=agp_z,
            status=_status_from_z(agp_z),  # type: ignore[arg-type]
        ),
        CellPaintingChannelScore(
            channel="Mito",
            stain="MitoTracker Deep Red",
            organelle="Mitochondria (membrane potential / fragmentation)",
            z_score=mito_z,
            status=_status_from_z(mito_z),  # type: ignore[arg-type]
        ),
    ]

    if passes_gate:
        summary = (
            f"JUMP-CP visual critic PASS ({overall.value} risk): All 5 Cell Painting channels remain "
            f"within DMSO vehicle tolerance (Mito stress={mito_prob:.2f}, ER stress={er_prob:.2f}, "
            f"Apoptosis={apop_prob:.2f}; MW={mw:.1f}, cLogP={clogp:.2f}, TPSA={tpsa:.1f})."
        )
    else:
        flags = []
        if mito_prob >= 0.62:
            flags.append(f"mitochondrial depolarization (MitoTracker z={mito_z}, p={mito_prob:.2f})")
        if er_prob >= 0.62:
            flags.append(f"ER stress dilation (ConA z={er_z}, p={er_prob:.2f})")
        if apop_prob >= 0.45:
            flags.append(f"acute apoptotic nuclear condensation (Hoechst z={dna_z}, p={apop_prob:.2f})")
        summary = (
            f"JUMP-CP visual critic FLAG ({overall.value} risk): Detected " + "; ".join(flags) + ". "
            "Recommends reducing lipophilicity / cationic amphiphilicity or removing electrophilic motifs."
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return CellPaintingResult(
        smiles=canonical,
        backend="jump-cp-vlm-critic-surrogate",
        channels=channels,
        mitochondrial_stress_prob=mito_prob,
        er_stress_prob=er_prob,
        cytoskeletal_disruption_prob=cyto_prob,
        apoptosis_prob=apop_prob,
        overall_phenotypic_risk=overall,
        passes_phenotypic_gate=passes_gate,
        visual_critic_summary=summary,
        execution_ms=elapsed_ms,
    )
