"""Typed Pydantic data models for CausalPharm-Sandbox."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class TargetAffinity(BaseModel):
    target_name: str
    uniprot_id: Optional[str] = None
    kd_nM: float = Field(..., description="Predicted dissociation constant Kd in nanomolar (nM)")
    pic50: float = Field(..., description="Predicted pIC50 (-log10(IC50 in M))")
    iptm_confidence: float = Field(..., ge=0.0, le=1.0, description="Predicted 3D complex confidence (ipTM)")
    selectivity_ratio: Optional[float] = Field(
        default=None,
        description="Off-target Kd / Primary-target Kd (>10x required for safety margin)",
    )
    selectivity_flag: bool = Field(
        default=False,
        description="True if off-target affinity is within 10x of primary target affinity",
    )
    binding_mechanism: str = ""


class FoldAndDockResult(BaseModel):
    smiles: str
    canonical_smiles: str
    backend: str = "boltz2-surrogate-qsar"
    primary_target_name: str
    primary_affinity: TargetAffinity
    off_target_affinities: List[TargetAffinity]
    min_selectivity_ratio: float
    passes_selectivity_gate: bool
    boltz2_input_manifest: Dict[str, Any] = Field(
        default_factory=dict,
        description="Ready-to-run Boltz-2 / Chai-1 YAML/JSON structure manifest for GPU execution",
    )
    execution_ms: float = 0.0


class StructuralAlert(BaseModel):
    alert_type: str
    description: str
    severity: Literal["low", "medium", "high"] = "medium"


class AdmetSynthesisResult(BaseModel):
    smiles: str
    canonical_smiles: str
    molecular_formula: str
    molecular_weight: float
    clogp: float
    tpsa: float
    hbd: int
    hba: int
    rotatable_bonds: int
    aromatic_rings: int
    fsp3: float
    qed: float = Field(..., ge=0.0, le=1.0)
    sa_score: float = Field(..., ge=1.0, le=10.0)
    bbb_permeability: Literal["HIGH", "MODERATE", "LOW"]
    bbb_logbb_est: float
    cns_mpo_score: float = Field(..., ge=0.0, le=6.0)
    lipinski_violations: int
    retrosynthetic_steps: int
    retrosynthetic_route: List[str] = Field(default_factory=list)
    retrosynthesis_backend: str = "rdkit-brics-aizynth-surrogate"
    structural_alerts: List[StructuralAlert] = Field(default_factory=list)
    passes_sa_gate: bool
    passes_admet_gate: bool
    execution_ms: float = 0.0


class GenePerturbation(BaseModel):
    gene_symbol: str
    log2fc: float
    adj_p_value: float
    direction: Literal["UP", "DOWN"]
    causal_driver: str
    pathway_id: str


class PathwayEnrichment(BaseModel):
    pathway_id: str
    pathway_name: str
    nes: float = Field(..., description="Normalized Enrichment Score")
    fdr: float
    leading_edge_genes: List[str]
    associated_toxicity: str


class CausalChainStep(BaseModel):
    step_index: int
    source_node: str
    relation: str
    target_node: str
    quantitative_evidence: str
    mechanism: str


class TranscriptomeSimulationResult(BaseModel):
    smiles: str
    cell_line: str
    dose_uM: float
    timepoint_hours: int = 24
    model_backend: str = "causal-dag-l1000-tahoe-surrogate"
    upregulated_genes: List[GenePerturbation]
    downregulated_genes: List[GenePerturbation]
    disrupted_pathways: List[PathwayEnrichment]
    causal_chain: List[CausalChainStep]
    counterfactual_reasoning_trace: str
    formatted_sft_response: str
    toxicity_risk_level: RiskLevel
    mechanistic_rationale: str
    execution_ms: float = 0.0


class CellPaintingChannelScore(BaseModel):
    channel: str
    stain: str
    organelle: str
    z_score: float
    status: Literal["NORMAL", "ELEVATED", "CRITICAL"]


class CellPaintingResult(BaseModel):
    smiles: str
    backend: str = "jump-cp-vlm-critic-surrogate"
    channels: List[CellPaintingChannelScore]
    mitochondrial_stress_prob: float = Field(..., ge=0.0, le=1.0)
    er_stress_prob: float = Field(..., ge=0.0, le=1.0)
    cytoskeletal_disruption_prob: float = Field(..., ge=0.0, le=1.0)
    apoptosis_prob: float = Field(..., ge=0.0, le=1.0)
    overall_phenotypic_risk: RiskLevel
    passes_phenotypic_gate: bool
    visual_critic_summary: str
    execution_ms: float = 0.0


class MedChemModification(BaseModel):
    rule_name: str
    rationale: str
    target_bottleneck: str
    parent_smiles: str
    proposed_smiles: str
    delta_clogp: float
    delta_tpsa: float
    delta_sa_score: float


class ToolExecutionLog(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    iteration: int
    tool_name: str
    arguments: Dict[str, Any]
    status: Literal["SUCCESS", "FAILED"] = "SUCCESS"
    safety_gate: Literal["PASS", "SAFETY_FLAG", "INFO"] = "PASS"
    duration_ms: float
    summary: str


class IterationRecord(BaseModel):
    iteration: int
    candidate_name: str
    smiles: str
    modification_applied: Optional[MedChemModification] = None
    docking: FoldAndDockResult
    admet: AdmetSynthesisResult
    transcriptomics: List[TranscriptomeSimulationResult] = Field(default_factory=list)
    cell_painting: Optional[CellPaintingResult] = None
    bottlenecks: List[str] = Field(default_factory=list)
    decision: Literal["APPROVED", "REDESIGN", "DISCARDED"]
    composite_safety_efficacy_score: float = Field(..., ge=0.0, le=100.0)


class CounterfactualDossier(BaseModel):
    dossier_id: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    project_name: str = "CausalPharm-Sandbox"
    disease_indication: str
    primary_target_name: str
    target_fasta: str
    initial_smiles: str
    final_recommended_smiles: Optional[str] = None
    final_status: Literal["CONVERGED_SAFE_CANDIDATE", "PARTIALLY_IMPROVED", "ALL_CANDIDATES_REJECTED"]
    total_iterations: int
    iterations: List[IterationRecord]
    ranked_candidates: List[Dict[str, Any]]
    tool_execution_logs: List[ToolExecutionLog]
    sft_training_examples: List[Dict[str, Any]] = Field(default_factory=list)
    executive_summary: str
