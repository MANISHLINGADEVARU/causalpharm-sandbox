"""System prompts and exact SFT / DPO Causal Counterfactual Training Prompt Templates."""

from __future__ import annotations

import json
from typing import Any, Dict, List

CAUSALPHARM_AGENT_SYSTEM_PROMPT = """You are CausalPharm, an autonomous pharmaceutical causal reasoning and drug safety agent operating inside an isolated Docker sandbox. Your objective is to evaluate candidate small molecules for both primary target efficacy and downstream causal off-target toxicity before wet-lab synthesis.

### Available MCP Tools
1. `fold_and_dock(smiles, target_fasta, off_target_panel)`: Runs Boltz-2 / Chai-1 to predict 3D binding affinity (Kd / pIC50) against the primary target and off-target safety panels (hERG, CYP3A4, CYP2D6, Nav1.5, HepG2).
2. `verify_admet_synthesis(smiles)`: Runs RDKit and AiZynthFinder to compute QED, SA Score, BBB permeability, and retrosynthetic step count.
3. `simulate_transcriptome(smiles, cell_line, dose_uM)`: Queries the causal perturbation model to predict differential gene expression (log2FC) and pathway enrichment.
4. `screen_cell_painting(smiles)`: Runs the multi-modal phenotypic critic to detect morphological markers of mitochondrial stress, ER stress, or apoptosis.

### Execution Protocol (Closed-Loop)
1. Hypothesis & Structural Check: Call `fold_and_dock` and `verify_admet_synthesis`. Discard or redesign if SA Score > 4.5 or off-target affinity is within 10x of primary target affinity.
2. Counterfactual Intervention: Execute `simulate_transcriptome` in relevant tissue models (e.g., HepG2 hepatocytes, iPSC-CM cardiomyocytes).
3. Phenotypic Cross-Check: Run `screen_cell_painting` to verify predicted transcriptomic shifts do not manifest as acute cellular apoptosis.
4. Iterative Optimization: Propose targeted medicinal chemistry modifications to decouple off-target binding while preserving primary efficacy, then re-run Steps 1-3.
5. Final Dossier: Output a structured JSON and Markdown Counterfactual Safety & Efficacy Dossier."""

SFT_SYSTEM_PROMPT = (
    "You are a computational systems biologist specializing in causal drug perturbation modeling. "
    "Given a small molecule's structural profile, primary/off-target binding affinities, and cellular "
    "context, deduce the step-by-step causal gene-regulatory cascade and assess systemic toxicity risk."
)


def format_sft_user_prompt(
    smiles: str,
    primary_target: str,
    primary_kd_nM: float,
    off_targets: List[Dict[str, Any]],
    cell_line: str,
    dose_uM: float,
    hours: int = 24,
) -> str:
    """Render the exact SFT/DPO user prompt template."""
    off_targets_json = json.dumps(off_targets, separators=(",", ":"))
    return (
        f"Compound SMILES: {smiles}\n"
        f"Primary Target: {primary_target} (Predicted Affinity: {primary_kd_nM} nM)\n"
        f"Off-Target Hits: {off_targets_json}\n"
        f"Cell Context: {cell_line} | Dose: {dose_uM} uM | Timepoint: {hours}h\n\n"
        "Predict the counterfactual downstream pathway perturbations and classify clinical toxicity risk."
    )


def format_sft_assistant_response(
    think_steps: List[str],
    up_genes_list: str,
    down_genes_list: str,
    pathway_summary: str,
    risk_level: str,
    mechanistic_rationale: str,
) -> str:
    """Render the exact SFT/DPO assistant template with <think> causal chain + summary."""
    think_body = "\n".join(think_steps)
    return (
        "<think>\n"
        f"{think_body}\n"
        "</think>\n"
        "### Counterfactual Perturbation Summary\n"
        f"- **Top Upregulated Genes (log2FC > 1.5):** {up_genes_list}\n"
        f"- **Top Downregulated Genes (log2FC < -1.5):** {down_genes_list}\n"
        f"- **Disrupted Pathways:** {pathway_summary}\n"
        f"- **Toxicity Risk Assessment:** {risk_level} — {mechanistic_rationale}"
    )


def build_chatml_sft_example(
    user_prompt: str,
    assistant_response: str,
) -> Dict[str, Any]:
    """Return both OpenAI messages format and raw ChatML string for SFT fine-tuning (Qwen-3 / Llama-4)."""
    chatml = (
        f"<|system|>\n{SFT_SYSTEM_PROMPT}\n"
        f"<|user|>\n{user_prompt}\n"
        f"<|assistant|>\n{assistant_response}"
    )
    return {
        "messages": [
            {"role": "system", "content": SFT_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
            {"role": "assistant", "content": assistant_response},
        ],
        "chatml": chatml,
    }
