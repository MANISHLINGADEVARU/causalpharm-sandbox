"""Closed-Loop Autonomous CausalPharm Agent Orchestrator.

Implements the exact 5-step execution protocol:
  1. Hypothesis & Structural Check (`fold_and_dock` + `verify_admet_synthesis`)
     - Flags for redesign if SA Score > 4.5 or any off-target Kd < 10x primary Kd.
  2. Counterfactual Intervention (`simulate_transcriptome` in HepG2 and iPSC-CM)
     - Deduces explicit causal chains linking off-target inhibition to pathway toxicity.
  3. Phenotypic Cross-Check (`screen_cell_painting`)
     - Verifies transcriptomic shifts do not manifest as acute mitochondrial/ER stress or apoptosis.
  4. Iterative Optimization (RDKit medicinal chemistry bioisosteric / pKa / logP redesign)
     - Loops Steps 1-3 until all safety/selectivity/synthesis gates converge or `max_iterations` is reached.
  5. Final Dossier Assembly (Counterfactual Safety & Efficacy Dossier + SFT training examples).
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional, Set

from rdkit import Chem

from causalpharm.mcp_server.client import DEFAULT_MCP_HTTP_URL, call_mcp_tool_sync
from causalpharm.reasoning.medchem_optimizer import propose_medchem_analogs
from causalpharm.reasoning.prompts import build_chatml_sft_example, format_sft_user_prompt
from causalpharm.schemas import (
    AdmetSynthesisResult,
    CellPaintingResult,
    CounterfactualDossier,
    FoldAndDockResult,
    IterationRecord,
    MedChemModification,
    RiskLevel,
    ToolExecutionLog,
    TranscriptomeSimulationResult,
)
from causalpharm.tools.admet import verify_admet_synthesis
from causalpharm.tools.cell_painting import screen_cell_painting
from causalpharm.tools.docking import DEFAULT_OFF_TARGET_PANEL, fold_and_dock
from causalpharm.tools.transcriptome import simulate_transcriptome


def compute_composite_score(
    docking: FoldAndDockResult,
    admet: AdmetSynthesisResult,
    tx_list: List[TranscriptomeSimulationResult],
    cp: CellPaintingResult,
) -> float:
    """Compute a 0-100 composite Safety & Efficacy score for candidate ranking."""
    # 1. Primary potency (0-25 pts): pIC50 from 5.0 -> 0 pts, 8.5 -> 25 pts
    potency_pts = max(0.0, min(25.0, (docking.primary_affinity.pic50 - 5.0) / 3.5 * 25.0))

    # 2. Off-target selectivity (0-30 pts): min_selectivity_ratio >= 30x -> full 30 pts
    ratio = docking.min_selectivity_ratio
    if ratio >= 30.0:
        selectivity_pts = 30.0
    elif ratio >= 10.0:
        selectivity_pts = 20.0 + (ratio - 10.0) / 20.0 * 10.0
    else:
        selectivity_pts = max(0.0, (ratio / 10.0) * 18.0)

    # 3. ADMET & Synthesis (0-20 pts)
    sa_pts = 8.0 if admet.sa_score <= 3.5 else (6.0 if admet.sa_score <= 4.5 else 0.0)
    qed_pts = admet.qed * 8.0
    alert_penalty = sum(4.0 if a.severity == "high" else 1.5 for a in admet.structural_alerts)
    admet_pts = max(0.0, min(20.0, sa_pts + qed_pts + (4.0 if admet.lipinski_violations == 0 else 1.0) - alert_penalty))

    # 4. Transcriptomic safety (0-15 pts)
    risk_scores = {RiskLevel.LOW: 15.0, RiskLevel.MODERATE: 10.0, RiskLevel.HIGH: 4.0, RiskLevel.CRITICAL: 0.0}
    tx_pts = min((risk_scores[t.toxicity_risk_level] for t in tx_list), default=10.0)

    # 5. Phenotypic Cell Painting safety (0-10 pts)
    cp_pts = max(0.0, 10.0 * (1.0 - max(cp.apoptosis_prob, cp.mitochondrial_stress_prob * 0.85, cp.er_stress_prob * 0.8)))

    return round(max(0.0, min(100.0, potency_pts + selectivity_pts + admet_pts + tx_pts + cp_pts)), 2)


class CausalPharmAgent:
    """Autonomous Closed-Loop Causal Drug Repurposing & Counterfactual Toxicity Agent."""

    def __init__(
        self,
        off_target_panel: Optional[List[str]] = None,
        cell_lines: Optional[List[str]] = None,
        dose_uM: float = 1.0,
        max_iterations: int = 4,
        use_mcp: bool = False,
        mcp_url: Optional[str] = None,
    ) -> None:
        self.off_target_panel = off_target_panel or list(DEFAULT_OFF_TARGET_PANEL)
        self.cell_lines = cell_lines or ["HepG2", "iPSC-CM"]
        self.dose_uM = dose_uM
        self.max_iterations = max(1, max_iterations)
        self.use_mcp = use_mcp
        self.mcp_url = mcp_url or DEFAULT_MCP_HTTP_URL

    def _invoke_docking(self, smiles: str, target_fasta: str) -> tuple[FoldAndDockResult, str]:
        if self.use_mcp:
            res = call_mcp_tool_sync(
                "fold_and_dock",
                {
                    "smiles": smiles,
                    "target_fasta": target_fasta,
                    "off_target_panel": self.off_target_panel,
                },
                mcp_url=self.mcp_url,
            )
            return FoldAndDockResult(**res["result"]), res["transport"]
        return (
            fold_and_dock(smiles=smiles, target_fasta=target_fasta, off_target_panel=self.off_target_panel),
            "direct",
        )

    def _invoke_admet(self, smiles: str) -> tuple[AdmetSynthesisResult, str]:
        if self.use_mcp:
            res = call_mcp_tool_sync("verify_admet_synthesis", {"smiles": smiles}, mcp_url=self.mcp_url)
            return AdmetSynthesisResult(**res["result"]), res["transport"]
        return verify_admet_synthesis(smiles=smiles), "direct"

    def _invoke_transcriptome(
        self,
        smiles: str,
        cell_line: str,
        docking_context: FoldAndDockResult,
        compound_name: str,
        target_fasta: str,
    ) -> tuple[TranscriptomeSimulationResult, str]:
        if self.use_mcp:
            res = call_mcp_tool_sync(
                "simulate_transcriptome",
                {
                    "smiles": smiles,
                    "cell_line": cell_line,
                    "dose_uM": self.dose_uM,
                    "target_fasta": target_fasta,
                    "compound_name": compound_name,
                },
                mcp_url=self.mcp_url,
            )
            return TranscriptomeSimulationResult(**res["result"]), res["transport"]
        return (
            simulate_transcriptome(
                smiles=smiles,
                cell_line=cell_line,
                dose_uM=self.dose_uM,
                docking_context=docking_context,
                compound_name=compound_name,
            ),
            "direct",
        )

    def _invoke_cell_painting(
        self,
        smiles: str,
        tx_list: List[TranscriptomeSimulationResult],
    ) -> tuple[CellPaintingResult, str]:
        if self.use_mcp:
            res = call_mcp_tool_sync("screen_cell_painting", {"smiles": smiles}, mcp_url=self.mcp_url)
            return CellPaintingResult(**res["result"]), res["transport"]
        return screen_cell_painting(smiles=smiles, transcriptome_results=tx_list), "direct"

    def _detect_bottlenecks(
        self,
        docking: FoldAndDockResult,
        admet: AdmetSynthesisResult,
        tx_list: List[TranscriptomeSimulationResult],
        cp: CellPaintingResult,
    ) -> List[str]:
        bottlenecks: List[str] = []
        if not admet.passes_sa_gate:
            bottlenecks.append(f"SA Score bottleneck: {admet.sa_score} > 4.5 (poor synthesizability)")
        for alert in admet.structural_alerts:
            if alert.severity == "high":
                bottlenecks.append(f"ADMET structural alert ({alert.alert_type}): {alert.description}")
        for ot in docking.off_target_affinities:
            if ot.selectivity_flag:
                bottlenecks.append(
                    f"Off-target selectivity failure ({ot.target_name}): Kd={ot.kd_nM} nM "
                    f"({ot.selectivity_ratio}x vs primary {docking.primary_affinity.kd_nM} nM; requires >=10x)"
                )
        for tx in tx_list:
            if tx.toxicity_risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
                top_pw = tx.disrupted_pathways[0].pathway_name if tx.disrupted_pathways else "stress cascade"
                bottlenecks.append(
                    f"Causal transcriptome toxicity in {tx.cell_line} ({tx.toxicity_risk_level.value}): {top_pw}"
                )
        if not cp.passes_phenotypic_gate:
            bottlenecks.append(
                f"Cell Painting phenotypic stress ({cp.overall_phenotypic_risk.value}): "
                f"Mito={cp.mitochondrial_stress_prob:.2f}, ER={cp.er_stress_prob:.2f}, Apoptosis={cp.apoptosis_prob:.2f}"
            )
        return bottlenecks

    def _quick_candidate_score(self, smiles: str, target_fasta: str) -> float:
        """Fast multi-objective evaluation used by the medchem optimizer to rank proposed analogs."""
        docking = fold_and_dock(smiles=smiles, target_fasta=target_fasta, off_target_panel=self.off_target_panel)
        admet = verify_admet_synthesis(smiles=smiles)
        tx_list = [
            simulate_transcriptome(
                smiles=smiles,
                cell_line=cl,
                dose_uM=self.dose_uM,
                docking_context=docking,
            )
            for cl in self.cell_lines
        ]
        cp = screen_cell_painting(smiles=smiles, transcriptome_results=tx_list)
        return compute_composite_score(docking, admet, tx_list, cp)

    def run(
        self,
        smiles: str,
        target_fasta: str,
        disease_indication: str = "Rare Disease / Oncology Repurposing",
        compound_prefix: str = "CP-Lead",
    ) -> CounterfactualDossier:
        """Execute the full closed-loop evaluation, optimization, and dossier generation pipeline."""
        init_mol = Chem.MolFromSmiles(smiles)
        if init_mol is None:
            raise ValueError(f"Invalid initial SMILES: {smiles!r}")
        current_smiles = Chem.MolToSmiles(init_mol, canonical=True)

        dossier_id = f"CPHARM-{uuid.uuid4().hex[:8].upper()}"
        iterations: List[IterationRecord] = []
        logs: List[ToolExecutionLog] = []
        sft_examples: List[Dict[str, Any]] = []
        visited_smiles: Set[str] = {current_smiles}
        current_mod: Optional[MedChemModification] = None
        primary_target_name = "PrimaryTarget"

        for step in range(1, self.max_iterations + 1):
            candidate_name = f"{compound_prefix}-v{step}"

            # --- STEP 1: Hypothesis & Structural Check ---
            docking, dock_transport = self._invoke_docking(current_smiles, target_fasta)
            primary_target_name = docking.primary_target_name
            logs.append(
                ToolExecutionLog(
                    iteration=step,
                    tool_name="fold_and_dock",
                    arguments={
                        "smiles": current_smiles,
                        "primary_target": primary_target_name,
                        "off_target_panel": self.off_target_panel,
                        "transport": dock_transport,
                    },
                    status="SUCCESS",
                    safety_gate="PASS" if docking.passes_selectivity_gate else "SAFETY_FLAG",
                    duration_ms=docking.execution_ms,
                    summary=(
                        f"[{dock_transport}] Primary {primary_target_name} Kd={docking.primary_affinity.kd_nM} nM "
                        f"(pIC50={docking.primary_affinity.pic50}); min off-target selectivity="
                        f"{docking.min_selectivity_ratio}x ({'PASS' if docking.passes_selectivity_gate else 'FLAGGED <10x'})."
                    ),
                )
            )

            admet, admet_transport = self._invoke_admet(current_smiles)
            logs.append(
                ToolExecutionLog(
                    iteration=step,
                    tool_name="verify_admet_synthesis",
                    arguments={"smiles": current_smiles, "transport": admet_transport},
                    status="SUCCESS",
                    safety_gate="PASS" if admet.passes_admet_gate else "SAFETY_FLAG",
                    duration_ms=admet.execution_ms,
                    summary=(
                        f"[{admet_transport}] QED={admet.qed}, SA={admet.sa_score} ({'PASS' if admet.passes_sa_gate else 'FLAGGED >4.5'}), "
                        f"cLogP={admet.clogp}, TPSA={admet.tpsa}, BBB={admet.bbb_permeability}, "
                        f"Retrosynthesis={admet.retrosynthetic_steps} steps, Alerts={len(admet.structural_alerts)}."
                    ),
                )
            )

            # --- STEP 2: Counterfactual Intervention (Transcriptome Simulation) ---
            tx_list: List[TranscriptomeSimulationResult] = []
            for cl in self.cell_lines:
                tx, tx_transport = self._invoke_transcriptome(
                    smiles=current_smiles,
                    cell_line=cl,
                    docking_context=docking,
                    compound_name=candidate_name,
                    target_fasta=target_fasta,
                )
                tx_list.append(tx)
                logs.append(
                    ToolExecutionLog(
                        iteration=step,
                        tool_name="simulate_transcriptome",
                        arguments={
                            "smiles": current_smiles,
                            "cell_line": cl,
                            "dose_uM": self.dose_uM,
                            "transport": tx_transport,
                        },
                        status="SUCCESS",
                        safety_gate="PASS"
                        if tx.toxicity_risk_level in (RiskLevel.LOW, RiskLevel.MODERATE)
                        else "SAFETY_FLAG",
                        duration_ms=tx.execution_ms,
                        summary=(
                            f"[{tx_transport}] {cl} @ {self.dose_uM} uM -> Risk={tx.toxicity_risk_level.value}, "
                            f"UP(>1.5)={sum(1 for g in tx.upregulated_genes if g.log2fc > 1.5)}, "
                            f"DOWN(<-1.5)={sum(1 for g in tx.downregulated_genes if g.log2fc < -1.5)}, "
                            f"Pathways={len(tx.disrupted_pathways)}."
                        ),
                    )
                )

                # Capture structured SFT training example for Module 1 fine-tuning
                user_prompt = format_sft_user_prompt(
                    smiles=current_smiles,
                    primary_target=primary_target_name,
                    primary_kd_nM=docking.primary_affinity.kd_nM,
                    off_targets=[
                        {"target": ot.target_name, "kd_nM": ot.kd_nM, "selectivity_x": ot.selectivity_ratio}
                        for ot in docking.off_target_affinities
                    ],
                    cell_line=cl,
                    dose_uM=self.dose_uM,
                    hours=tx.timepoint_hours,
                )
                sft_examples.append(
                    {
                        "candidate": candidate_name,
                        "cell_line": cl,
                        "risk_level": tx.toxicity_risk_level.value,
                        **build_chatml_sft_example(user_prompt, tx.formatted_sft_response),
                    }
                )

            # --- STEP 3: Phenotypic Cross-Check (Cell Painting Visual Critic) ---
            cp, cp_transport = self._invoke_cell_painting(current_smiles, tx_list)
            logs.append(
                ToolExecutionLog(
                    iteration=step,
                    tool_name="screen_cell_painting",
                    arguments={"smiles": current_smiles, "transport": cp_transport},
                    status="SUCCESS",
                    safety_gate="PASS" if cp.passes_phenotypic_gate else "SAFETY_FLAG",
                    duration_ms=cp.execution_ms,
                    summary=(
                        f"[{cp_transport}] Risk={cp.overall_phenotypic_risk.value} ({'PASS' if cp.passes_phenotypic_gate else 'FLAGGED'}); "
                        f"Mito={cp.mitochondrial_stress_prob:.2f}, ER={cp.er_stress_prob:.2f}, "
                        f"Cyto={cp.cytoskeletal_disruption_prob:.2f}, Apoptosis={cp.apoptosis_prob:.2f}."
                    ),
                )
            )

            bottlenecks = self._detect_bottlenecks(docking, admet, tx_list, cp)
            composite = compute_composite_score(docking, admet, tx_list, cp)

            if not bottlenecks:
                decision = "APPROVED"
            elif step < self.max_iterations:
                decision = "REDESIGN"
            else:
                decision = "DISCARDED" if composite < 65.0 else "REDESIGN"

            iterations.append(
                IterationRecord(
                    iteration=step,
                    candidate_name=candidate_name,
                    smiles=current_smiles,
                    modification_applied=current_mod,
                    docking=docking,
                    admet=admet,
                    transcriptomics=tx_list,
                    cell_painting=cp,
                    bottlenecks=bottlenecks,
                    decision=decision,  # type: ignore[arg-type]
                    composite_safety_efficacy_score=composite,
                )
            )

            if decision == "APPROVED":
                break

            # --- STEP 4: Iterative Medicinal Chemistry Optimization ---
            if step < self.max_iterations:
                proposals = propose_medchem_analogs(
                    parent_smiles=current_smiles,
                    bottlenecks=bottlenecks,
                    visited_smiles=visited_smiles,
                    scorer=lambda smi: self._quick_candidate_score(smi, target_fasta),
                    max_candidates=6,
                )
                if not proposals:
                    break
                best_mod = proposals[0]
                current_smiles = best_mod.proposed_smiles
                visited_smiles.add(current_smiles)
                current_mod = best_mod

        # --- STEP 5: Rank Candidates & Assemble Final Dossier ---
        ranked = sorted(iterations, key=lambda rec: rec.composite_safety_efficacy_score, reverse=True)
        best_rec = ranked[0]
        approved = [r for r in iterations if r.decision == "APPROVED"]

        if approved:
            final_status = "CONVERGED_SAFE_CANDIDATE"
            recommended_smiles = approved[-1].smiles
            best_rec = approved[-1]
        elif best_rec.composite_safety_efficacy_score > iterations[0].composite_safety_efficacy_score:
            final_status = "PARTIALLY_IMPROVED"
            recommended_smiles = best_rec.smiles
        else:
            final_status = "ALL_CANDIDATES_REJECTED"
            recommended_smiles = None

        ranked_summary = [
            {
                "rank": idx,
                "candidate_name": rec.candidate_name,
                "iteration": rec.iteration,
                "smiles": rec.smiles,
                "composite_score": rec.composite_safety_efficacy_score,
                "decision": rec.decision,
                "primary_kd_nM": rec.docking.primary_affinity.kd_nM,
                "min_selectivity_x": rec.docking.min_selectivity_ratio,
                "qed": rec.admet.qed,
                "sa_score": rec.admet.sa_score,
                "clogp": rec.admet.clogp,
                "tpsa": rec.admet.tpsa,
                "retrosynthetic_steps": rec.admet.retrosynthetic_steps,
                "phenotypic_risk": rec.cell_painting.overall_phenotypic_risk.value if rec.cell_painting else "N/A",
                "bottleneck_count": len(rec.bottlenecks),
            }
            for idx, rec in enumerate(ranked, start=1)
        ]

        init_rec = iterations[0]
        executive_summary = (
            f"Evaluated initial scaffold `{init_rec.smiles}` against primary target `{primary_target_name}` "
            f"for {disease_indication} across {len(iterations)} closed-loop iteration(s). "
            f"Initial candidate scored {init_rec.composite_safety_efficacy_score}/100 "
            f"(primary Kd={init_rec.docking.primary_affinity.kd_nM} nM, min off-target selectivity="
            f"{init_rec.docking.min_selectivity_ratio}x, SA={init_rec.admet.sa_score}, "
            f"{len(init_rec.bottlenecks)} bottleneck(s)). "
            f"Final status: {final_status}. Top candidate `{best_rec.candidate_name}` achieved "
            f"{best_rec.composite_safety_efficacy_score}/100 (primary Kd={best_rec.docking.primary_affinity.kd_nM} nM, "
            f"min selectivity={best_rec.docking.min_selectivity_ratio}x, SA={best_rec.admet.sa_score}, "
            f"QED={best_rec.admet.qed}, Cell Painting={best_rec.cell_painting.overall_phenotypic_risk.value if best_rec.cell_painting else 'N/A'})."
        )

        return CounterfactualDossier(
            dossier_id=dossier_id,
            disease_indication=disease_indication,
            primary_target_name=primary_target_name,
            target_fasta=target_fasta,
            initial_smiles=iterations[0].smiles,
            final_recommended_smiles=recommended_smiles,
            final_status=final_status,  # type: ignore[arg-type]
            total_iterations=len(iterations),
            iterations=iterations,
            ranked_candidates=ranked_summary,
            tool_execution_logs=logs,
            sft_training_examples=sft_examples,
            executive_summary=executive_summary,
        )
