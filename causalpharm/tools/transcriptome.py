"""Counterfactual Transcriptome Perturbation Simulator (Module 1 Execution Backend).

Aligned to Tahoe-100M single-cell perturbation profiles and LINCS L1000 landmark genes.
Combines dose-dependent Hill fractional target occupancy with mechanistic causal DAG propagation,
and optionally refines reasoning via an OpenAI-compatible vLLM / Qwen-3 / Llama-4 endpoint
when `CAUSAL_LLM_BASE_URL` is configured.
"""

from __future__ import annotations

import math
import os
import time
from typing import Dict, List, Optional

import httpx
from rdkit import Chem

from causalpharm.knowledge.causal_graph import CAUSAL_CASCADES, CELL_LINE_SENSITIVITY
from causalpharm.reasoning.prompts import (
    SFT_SYSTEM_PROMPT,
    format_sft_assistant_response,
    format_sft_user_prompt,
)
from causalpharm.schemas import (
    CausalChainStep,
    FoldAndDockResult,
    GenePerturbation,
    PathwayEnrichment,
    RiskLevel,
    TranscriptomeSimulationResult,
)
from causalpharm.tools.docking import DEFAULT_OFF_TARGET_PANEL, fold_and_dock


def _hill_occupancy(dose_uM: float, kd_nM: float, hill_n: float = 1.0) -> float:
    """Compute fractional receptor occupancy at concentration `dose_uM` given `kd_nM`."""
    dose_nM = max(0.01, dose_uM * 1000.0)
    kd = max(0.05, kd_nM)
    return (dose_nM ** hill_n) / ((dose_nM ** hill_n) + (kd ** hill_n))


def _optional_llm_causal_trace(user_prompt: str) -> Optional[str]:
    """Query a local vLLM / Qwen-3 / Llama-4 OpenAI-compatible server if configured."""
    base_url = os.environ.get("CAUSAL_LLM_BASE_URL")
    if not base_url:
        return None
    model = os.environ.get("CAUSAL_LLM_MODEL", "Qwen/Qwen3-32B")
    api_key = os.environ.get("CAUSAL_LLM_API_KEY", "EMPTY")
    try:
        resp = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": SFT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.1,
                "max_tokens": 900,
            },
            timeout=60.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            return data["choices"][0]["message"]["content"]
    except Exception:
        return None
    return None


def simulate_transcriptome(
    smiles: str,
    cell_line: str = "HepG2",
    dose_uM: float = 1.0,
    timepoint_hours: int = 24,
    docking_context: Optional[FoldAndDockResult] = None,
    compound_name: str = "Candidate",
) -> TranscriptomeSimulationResult:
    """Predict counterfactual differential gene expression (log2FC) and causal toxicity chains."""
    t0 = time.perf_counter()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES string: {smiles!r}")
    canonical = Chem.MolToSmiles(mol, canonical=True)

    # If docking affinities were not passed in, run docking against safety panel automatically
    if docking_context is None:
        docking_context = fold_and_dock(
            smiles=canonical,
            target_fasta=">PrimaryTarget\nMTEYKLVVVGAGGVGKSALTIQLIQNHFVDEYDPTIEDSYRKQVVIDGETCLLDILDTAGQEEYSAMRDQYMRTGEGFLCVFAINNTKSFEDIHQYREQIKRVKDSDDVPMVLVGNKCDLAARTVESRQAQDLARSYGIPYIETSAKTRQGVEDAFYTLVREIRQHKLRKLNPPDESGPGCMSCKCVLS",
            off_target_panel=DEFAULT_OFF_TARGET_PANEL,
        )

    primary_occ = _hill_occupancy(dose_uM, docking_context.primary_affinity.kd_nM)
    sens_map = CELL_LINE_SENSITIVITY.get(
        cell_line, {"HepG2": 0.9, "CYP3A4": 0.8, "CYP2D6": 0.7, "hERG": 0.6, "Nav1.5": 0.5}
    )

    up_genes_by_symbol: Dict[str, GenePerturbation] = {}
    down_genes_by_symbol: Dict[str, GenePerturbation] = {}
    disrupted_pathways: List[PathwayEnrichment] = []
    causal_chain: List[CausalChainStep] = []

    ranked_drivers: List[tuple[float, str, float, float]] = []

    for ot in docking_context.off_target_affinities:
        occ = _hill_occupancy(dose_uM, ot.kd_nM)
        tissue_mult = sens_map.get(ot.target_name, 0.5)
        effective_signal = occ * tissue_mult
        ranked_drivers.append((effective_signal, ot.target_name, occ, ot.kd_nM))

        cascade = CAUSAL_CASCADES.get(ot.target_name)
        if cascade is None:
            continue

        # Only trigger major pathway dysregulation when effective off-target engagement is meaningful
        if effective_signal >= 0.22:
            # Scale log2FC smoothly with effective occupancy (range ~ 0.9 to 3.8)
            base_fc = 1.15 + 2.55 * min(1.0, effective_signal)
            nes = round(1.35 + 1.45 * min(1.0, effective_signal), 2)
            fdr = round(max(1e-5, 0.08 * math.exp(-4.5 * effective_signal)), 5)

            for idx, gene in enumerate(cascade.up_genes):
                fc = round(base_fc * (1.0 - idx * 0.08), 2)
                if gene not in up_genes_by_symbol or fc > up_genes_by_symbol[gene].log2fc:
                    up_genes_by_symbol[gene] = GenePerturbation(
                        gene_symbol=gene,
                        log2fc=fc,
                        adj_p_value=round(max(1e-6, fdr * (1 + idx * 0.2)), 6),
                        direction="UP",
                        causal_driver=ot.target_name,
                        pathway_id=cascade.pathway_id,
                    )

            for idx, gene in enumerate(cascade.down_genes):
                fc = round(-base_fc * 0.92 * (1.0 - idx * 0.08), 2)
                if gene not in down_genes_by_symbol or fc < down_genes_by_symbol[gene].log2fc:
                    down_genes_by_symbol[gene] = GenePerturbation(
                        gene_symbol=gene,
                        log2fc=fc,
                        adj_p_value=round(max(1e-6, fdr * (1 + idx * 0.2)), 6),
                        direction="DOWN",
                        causal_driver=ot.target_name,
                        pathway_id=cascade.pathway_id,
                    )

            disrupted_pathways.append(
                PathwayEnrichment(
                    pathway_id=cascade.pathway_id,
                    pathway_name=cascade.pathway_name,
                    nes=nes,
                    fdr=fdr,
                    leading_edge_genes=cascade.up_genes[:3] + cascade.down_genes[:2],
                    associated_toxicity=cascade.toxicity_phenotype,
                )
            )

    ranked_drivers.sort(key=lambda x: x[0], reverse=True)
    top_signal, top_ot_name, top_occ, top_ot_kd = (
        ranked_drivers[0] if ranked_drivers else (0.0, "None", 0.0, 99999.0)
    )

    # Sort genes by absolute log2FC
    up_genes = sorted(up_genes_by_symbol.values(), key=lambda g: g.log2fc, reverse=True)
    down_genes = sorted(down_genes_by_symbol.values(), key=lambda g: g.log2fc)
    disrupted_pathways.sort(key=lambda p: p.nes, reverse=True)

    # Determine toxicity risk level from max tissue-adjusted causal signal
    if top_signal >= 0.72:
        risk = RiskLevel.CRITICAL
    elif top_signal >= 0.48:
        risk = RiskLevel.HIGH
    elif top_signal >= 0.25:
        risk = RiskLevel.MODERATE
    else:
        risk = RiskLevel.LOW

    # Build explicit step-by-step causal chain
    top_cascade = CAUSAL_CASCADES.get(top_ot_name)
    if top_cascade and top_signal >= 0.22:
        causal_chain = [
            CausalChainStep(
                step_index=1,
                source_node=f"{compound_name} ({dose_uM} uM)",
                relation="INHIBITS_OFF_TARGET",
                target_node=top_ot_name,
                quantitative_evidence=(
                    f"Kd = {top_ot_kd} nM -> {top_occ * 100:.1f}% occupancy "
                    f"(vs primary {docking_context.primary_target_name} Kd = {docking_context.primary_affinity.kd_nM} nM, "
                    f"{primary_occ * 100:.1f}% occupancy)"
                ),
                mechanism=f"Off-target engagement in {cell_line} context (tissue sensitivity={sens_map.get(top_ot_name, 0.5):.2f}).",
            ),
            CausalChainStep(
                step_index=2,
                source_node=top_ot_name,
                relation="DISRUPTS_REGULATOR",
                target_node=top_cascade.upstream_regulator,
                quantitative_evidence=f"Pathway {top_cascade.pathway_id} NES={disrupted_pathways[0].nes}, FDR={disrupted_pathways[0].fdr}",
                mechanism=top_cascade.clinical_risk_mechanism,
            ),
            CausalChainStep(
                step_index=3,
                source_node=top_cascade.pathway_id,
                relation="TRIGGERS_PHENOTYPE",
                target_node=top_cascade.toxicity_phenotype,
                quantitative_evidence=(
                    f"Top UP: {', '.join(f'{g.gene_symbol}(+{g.log2fc})' for g in up_genes[:3])}; "
                    f"Top DOWN: {', '.join(f'{g.gene_symbol}({g.log2fc})' for g in down_genes[:3])}"
                ),
                mechanism=f"Sustained {timepoint_hours}h transcriptional stress in {cell_line} predicts {risk.value} clinical toxicity risk.",
            ),
        ]
        think_steps = [
            (
                f"1. Target Engagement: At {dose_uM} uM, {compound_name} achieves {primary_occ * 100:.1f}% occupancy of "
                f"{docking_context.primary_target_name} (Kd={docking_context.primary_affinity.kd_nM} nM) and exhibits "
                f"{top_occ * 100:.1f}% off-target inhibition of {top_ot_name} (Kd={top_ot_kd} nM)."
            ),
            (
                f"2. Causal Cascade: Inhibition of {top_ot_name} disrupts {top_cascade.upstream_regulator}, "
                f"leading to significant upregulation of {', '.join(g.gene_symbol for g in up_genes[:4])} and "
                f"suppression of {', '.join(g.gene_symbol for g in down_genes[:4])} ({top_cascade.pathway_id})."
            ),
            (
                f"3. Toxicity Mapping: Sustained activation of {top_cascade.pathway_id} in {cell_line} at {timepoint_hours}h "
                f"correlates with {top_cascade.toxicity_phenotype}."
            ),
        ]
        mechanistic_rationale = top_cascade.clinical_risk_mechanism
    else:
        causal_chain = [
            CausalChainStep(
                step_index=1,
                source_node=f"{compound_name} ({dose_uM} uM)",
                relation="SELECTIVELY_ENGAGES",
                target_node=docking_context.primary_target_name,
                quantitative_evidence=(
                    f"Primary Kd = {docking_context.primary_affinity.kd_nM} nM ({primary_occ * 100:.1f}% occupancy); "
                    f"max off-target tissue-weighted signal = {top_signal:.2f}"
                ),
                mechanism=f"All cardiac and hepatic off-targets remain below perturbation threshold in {cell_line}.",
            ),
            CausalChainStep(
                step_index=2,
                source_node="Homeostatic Transcriptome",
                relation="PRESERVES",
                target_node=f"{cell_line} Cellular Viability",
                quantitative_evidence="Zero stress pathways above |log2FC| > 1.5 threshold",
                mechanism="No causal activation of DILI, ER stress, mitochondrial apoptosis, or ion-channel remodeling cascades.",
            ),
        ]
        think_steps = [
            (
                f"1. Target Engagement: At {dose_uM} uM, {compound_name} selectively saturates "
                f"{docking_context.primary_target_name} ({primary_occ * 100:.1f}% occupancy) while maintaining "
                f"minimal off-target engagement across the safety panel (highest {top_ot_name} occupancy={top_occ * 100:.1f}%)."
            ),
            (
                f"2. Causal Cascade: No off-target reaches the {cell_line} perturbation threshold; "
                "xenobiotic oxidative stress (Nrf2), ER stress (CHOP/DDIT3), and cardiac repolarization pathways remain homeostatic."
            ),
            (
                f"3. Toxicity Mapping: Absence of causal pathway disruption in {cell_line} predicts LOW systemic toxicity risk."
            ),
        ]
        mechanistic_rationale = (
            f"Clean selectivity profile in {cell_line} at {dose_uM} uM: primary target is engaged without "
            "triggering off-target hepatotoxic or cardiotoxic transcriptional cascades."
        )

    up_sig = [g for g in up_genes if g.log2fc > 1.5]
    down_sig = [g for g in down_genes if g.log2fc < -1.5]
    up_str = ", ".join(f"{g.gene_symbol} (+{g.log2fc:.2f})" for g in up_sig[:6]) or "None (all below +1.5)"
    down_str = ", ".join(f"{g.gene_symbol} ({g.log2fc:.2f})" for g in down_sig[:6]) or "None (all above -1.5)"
    pathway_str = (
        "; ".join(f"{p.pathway_id} {p.pathway_name} (NES={p.nes}, FDR={p.fdr})" for p in disrupted_pathways[:3])
        or "None (homeostatic transcriptional state)"
    )

    off_targets_summary = [
        {"target": ot.target_name, "kd_nM": ot.kd_nM, "selectivity_ratio": ot.selectivity_ratio}
        for ot in docking_context.off_target_affinities
    ]
    user_prompt = format_sft_user_prompt(
        smiles=canonical,
        primary_target=docking_context.primary_target_name,
        primary_kd_nM=docking_context.primary_affinity.kd_nM,
        off_targets=off_targets_summary,
        cell_line=cell_line,
        dose_uM=dose_uM,
        hours=timepoint_hours,
    )

    # Optionally use a fine-tuned Qwen-3 / Llama-4 causal model if configured
    llm_resp = _optional_llm_causal_trace(user_prompt)
    if llm_resp:
        formatted_sft = llm_resp
        backend = f"vllm-causal-engine ({os.environ.get('CAUSAL_LLM_MODEL', 'Qwen3')})"
    else:
        formatted_sft = format_sft_assistant_response(
            think_steps=think_steps,
            up_genes_list=up_str,
            down_genes_list=down_str,
            pathway_summary=pathway_str,
            risk_level=risk.value,
            mechanistic_rationale=mechanistic_rationale,
        )
        backend = "causal-dag-l1000-tahoe-surrogate"

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return TranscriptomeSimulationResult(
        smiles=canonical,
        cell_line=cell_line,
        dose_uM=dose_uM,
        timepoint_hours=timepoint_hours,
        model_backend=backend,
        upregulated_genes=up_genes,
        downregulated_genes=down_genes,
        disrupted_pathways=disrupted_pathways,
        causal_chain=causal_chain,
        counterfactual_reasoning_trace="\n".join(think_steps),
        formatted_sft_response=formatted_sft,
        toxicity_risk_level=risk,
        mechanistic_rationale=mechanistic_rationale,
        execution_ms=elapsed_ms,
    )
