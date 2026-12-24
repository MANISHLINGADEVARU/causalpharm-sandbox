"""SFT and DPO Dataset Pipeline for Causal Counterfactual Reasoning (Qwen-3 / Llama-4).

Exports:
  - `sft_counterfactual.jsonl`: Supervised Fine-Tuning trajectories following the exact
    `<|system|> / <|user|> / <|assistant|><think>...</think>` schema.
  - `dpo_counterfactual.jsonl`: Direct Preference Optimization pairs (`prompt`, `chosen`,
    `rejected`) contrasting mechanistic causal pathway deduction against naive static-binding
    or hallucinated safe classifications.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from causalpharm.reasoning.prompts import SFT_SYSTEM_PROMPT, format_sft_assistant_response
from causalpharm.schemas import CounterfactualDossier


def _build_rejected_correlative_response(example: Dict[str, Any]) -> str:
    """Synthesize a plausible but mechanistically flawed negative response for DPO training."""
    risk = example.get("risk_level", "HIGH")
    cell_line = example.get("cell_line", "HepG2")
    if risk in ("HIGH", "CRITICAL"):
        # Failure mode: ignoring off-target cascade because primary affinity looks strong
        return format_sft_assistant_response(
            think_steps=[
                "1. Target Engagement: The compound shows strong primary target binding affinity in the nanomolar range.",
                f"2. Causal Cascade: Static docking score is favorable, so downstream perturbations in {cell_line} are assumed negligible.",
                "3. Toxicity Mapping: No major clinical toxicity is anticipated based on primary target potency alone.",
            ],
            up_genes_list="None",
            down_genes_list="None",
            pathway_summary="None predicted",
            risk_level="LOW",
            mechanistic_rationale="Primary target affinity is strong; off-target binding ignored.",
        )
    # Failure mode: false-positive toxicity alarm without causal receptor occupancy justification
    return format_sft_assistant_response(
        think_steps=[
            "1. Target Engagement: Compound is a small molecule and may promiscuously bind cellular proteins.",
            f"2. Causal Cascade: Assumed broad cytotoxic stress in {cell_line} despite low off-target occupancy.",
            "3. Toxicity Mapping: Flagged as CRITICAL toxicity without checking selectivity margin or pathway evidence.",
        ],
        up_genes_list="TP53 (+3.50), CASP3 (+3.10)",
        down_genes_list="GAPDH (-2.80)",
        pathway_summary="KEGG:hsa04210 Apoptosis (unverified)",
        risk_level="CRITICAL",
        mechanistic_rationale="Unverified pan-assay cytotoxicity assumption ignoring >10x selectivity.",
    )


def export_sft_and_dpo_datasets(
    dossiers: List[CounterfactualDossier],
    output_dir: str | Path,
) -> Dict[str, Any]:
    """Export SFT and DPO JSONL datasets from one or more CausalPharm dossiers."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    sft_path = out / "sft_counterfactual.jsonl"
    dpo_path = out / "dpo_counterfactual.jsonl"

    sft_records: List[Dict[str, Any]] = []
    dpo_records: List[Dict[str, Any]] = []

    for dossier in dossiers:
        for ex in dossier.sft_training_examples:
            sft_records.append(
                {
                    "dossier_id": dossier.dossier_id,
                    "candidate": ex["candidate"],
                    "cell_line": ex["cell_line"],
                    "risk_level": ex["risk_level"],
                    "messages": ex["messages"],
                    "chatml": ex["chatml"],
                }
            )
            user_content = ex["messages"][1]["content"]
            chosen_content = ex["messages"][2]["content"]
            rejected_content = _build_rejected_correlative_response(ex)
            dpo_records.append(
                {
                    "dossier_id": dossier.dossier_id,
                    "candidate": ex["candidate"],
                    "cell_line": ex["cell_line"],
                    "prompt": f"<|system|>\n{SFT_SYSTEM_PROMPT}\n<|user|>\n{user_content}\n<|assistant|>\n",
                    "chosen": chosen_content,
                    "rejected": rejected_content,
                }
            )

    with sft_path.open("w", encoding="utf-8") as f:
        for rec in sft_records:
            f.write(json.dumps(rec) + "\n")

    with dpo_path.open("w", encoding="utf-8") as f:
        for rec in dpo_records:
            f.write(json.dumps(rec) + "\n")

    return {
        "sft_path": sft_path,
        "dpo_path": dpo_path,
        "sft_count": len(sft_records),
        "dpo_count": len(dpo_records),
    }
