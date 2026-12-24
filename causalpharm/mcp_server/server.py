"""CausalPharm-Sandbox FastMCP Tool Server.

Exposes the 4 core pharmaceutical simulation & verification tools over the Model Context
Protocol (MCP) via stdio (default for sandboxed subprocesses) or streamable-http/sse
(for Docker multi-container orchestration):
  1. fold_and_dock(smiles, target_fasta, off_target_panel)
  2. verify_admet_synthesis(smiles)
  3. simulate_transcriptome(smiles, cell_line, dose_uM)
  4. screen_cell_painting(smiles)
"""

from __future__ import annotations

import json
from typing import List, Optional

try:
    from mcp.server.mcpserver import MCPServer as _MCPServerCls
except ImportError:  # mcp 1.x fallback
    from mcp.server.fastmcp import FastMCP as _MCPServerCls  # type: ignore

from causalpharm.tools.admet import verify_admet_synthesis as _verify_admet_synthesis
from causalpharm.tools.cell_painting import screen_cell_painting as _screen_cell_painting
from causalpharm.tools.docking import DEFAULT_OFF_TARGET_PANEL, fold_and_dock as _fold_and_dock
from causalpharm.tools.transcriptome import simulate_transcriptome as _simulate_transcriptome

mcp = _MCPServerCls(
    "CausalPharm-Sandbox",
    instructions=(
        "Sandboxed pharmaceutical causal reasoning & drug safety MCP server. "
        "Provides 3D binding/off-target affinity prediction (Boltz-2/Chai-1), "
        "RDKit/AiZynthFinder ADMET & retrosynthesis verification, counterfactual "
        "transcriptome perturbation modeling, and JUMP-CP 5-channel Cell Painting screening."
    ),
)


@mcp.tool()
def fold_and_dock(
    smiles: str,
    target_fasta: str,
    off_target_panel: Optional[List[str]] = None,
) -> str:
    """Runs Boltz-2 / Chai-1 (or QSAR/pharmacophore surrogate) to predict 3D binding affinity
    (Kd in nM / pIC50 / ipTM) against the primary target and off-target safety panels
    (hERG, CYP3A4, CYP2D6, Nav1.5, HepG2). Returns JSON."""
    panel = off_target_panel if off_target_panel else list(DEFAULT_OFF_TARGET_PANEL)
    result = _fold_and_dock(smiles=smiles, target_fasta=target_fasta, off_target_panel=panel)
    return result.model_dump_json(indent=2)


@mcp.tool()
def verify_admet_synthesis(smiles: str) -> str:
    """Runs RDKit and AiZynthFinder (or BRICS retrosynthetic decomposition) to compute
    QED, SA Score, BBB permeability, CNS MPO, PAINS/Brenk alerts, and retrosynthetic step count.
    Returns JSON."""
    result = _verify_admet_synthesis(smiles=smiles)
    return result.model_dump_json(indent=2)


@mcp.tool()
def simulate_transcriptome(
    smiles: str,
    cell_line: str = "HepG2",
    dose_uM: float = 1.0,
    target_fasta: Optional[str] = None,
    compound_name: str = "Candidate",
) -> str:
    """Queries the causal perturbation model (Tahoe-100M / LINCS L1000 aligned) to predict
    differential gene expression (log2FC), KEGG pathway enrichment, and counterfactual
    toxicity chains in the specified human cell line (e.g., HepG2, iPSC-CM). Returns JSON."""
    docking_ctx = (
        _fold_and_dock(smiles=smiles, target_fasta=target_fasta, off_target_panel=list(DEFAULT_OFF_TARGET_PANEL))
        if target_fasta
        else None
    )
    result = _simulate_transcriptome(
        smiles=smiles,
        cell_line=cell_line,
        dose_uM=dose_uM,
        docking_context=docking_ctx,
        compound_name=compound_name,
    )
    return result.model_dump_json(indent=2)


@mcp.tool()
def screen_cell_painting(smiles: str) -> str:
    """Runs the multi-modal JUMP-CP phenotypic critic across 5 fluorescence channels
    (DNA, ER, RNA, AGP, Mito) to detect morphological markers of mitochondrial stress,
    ER stress, cytoskeletal disruption, or acute cellular apoptosis. Returns JSON."""
    result = _screen_cell_painting(smiles=smiles)
    return result.model_dump_json(indent=2)


@mcp.resource("causalpharm://datasets/core")
def core_datasets_catalog() -> str:
    """Return the CausalPharm-Sandbox core training & validation datasets catalog."""
    catalog = {
        "module_1_causal_reasoning": [
            {
                "name": "Tahoe-100M",
                "scale": "~95.6M quality-filtered single-cell transcriptomic profiles across 50 cancer cell lines and 1,135 drug-dose perturbations (379 drugs)",
                "access": "https://huggingface.co/datasets/tahoebio/Tahoe-100M",
            },
            {
                "name": "LINCS L1000 (CMap)",
                "scale": ">1.3M gene expression profiles (978 landmark + inferred genes) across small-molecule, CRISPR, and shRNA perturbations",
                "access": "https://clue.io/lincs (NCBI GEO GSE92742, GSE70138)",
            },
        ],
        "module_2_off_target_admet": [
            {
                "name": "ChEMBL 34 + BindingDB",
                "scale": ">2.4M bioactive molecules and >1.1M protein-ligand binding measurements (IC50, Ki, Kd)",
                "access": "ChEMBL SQLite / SDF dumps & BindingDB TSV",
            },
            {
                "name": "Therapeutics Data Commons (TDC)",
                "scale": "Curated ADMET & toxicity benchmarks (hERG, DILI, Ames, ClinTox, BBB)",
                "access": "PyTDC Python API",
            },
        ],
        "module_3_phenotypic_critic": [
            {
                "name": "JUMP-CP (cpg0016)",
                "scale": "~1.6B-1.8B single-cell 5-channel Cell Painting images across >116,000 compounds and ~20,000 genetic perturbations",
                "access": "https://jump-cellpainting.broadinstitute.org/",
            },
            {
                "name": "RxRx3 / BBBC021",
                "scale": "High-content cellular imaging with annotated Mechanism of Action (MoA) and cytotoxicity/apoptosis controls",
                "access": "Recursion RxRx Open Data & Broad Bioimage Benchmark Collection",
            },
        ],
    }
    return json.dumps(catalog, indent=2)


def run_server(transport: str = "stdio", host: str = "127.0.0.1", port: int = 8080) -> None:
    """Start the CausalPharm MCP server (compatible with both mcp 2.x and mcp 1.x)."""
    if transport == "stdio":
        mcp.run(transport="stdio")
        return

    # mcp 1.x FastMCP exposes host/port on mcp.settings; mcp 2.x MCPServer takes host/port kwargs in run()
    if hasattr(mcp, "settings") and hasattr(mcp.settings, "host") and hasattr(mcp.settings, "port"):
        mcp.settings.host = host
        mcp.settings.port = port
        mcp.run(transport=transport)  # type: ignore[arg-type]
    else:
        # In mcp 2.x, pass stateless_http=True for streamable-http so both stateful & stateless HTTP clients work
        kwargs = {"host": host, "port": port}
        if transport == "streamable-http":
            kwargs["stateless_http"] = True
            kwargs["json_response"] = True
        mcp.run(transport=transport, **kwargs)  # type: ignore[arg-type]


if __name__ == "__main__":
    run_server()
