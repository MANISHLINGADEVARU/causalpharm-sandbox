"""Command-Line Interface for CausalPharm-Sandbox."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from causalpharm.agent.orchestrator import CausalPharmAgent
from causalpharm.dossier.generator import save_dossier_bundle
from causalpharm.mcp_server.server import run_server
from causalpharm.schemas import CounterfactualDossier
from causalpharm.training.dataset_builder import export_sft_and_dpo_datasets

console = Console()

# Curated preclinical demonstration target (EGFR/ALK-like kinase domain FASTA) & Terfenadine-like
# hERG/HepG2-toxic repurposing lead to showcase closed-loop detection & medicinal chemistry rescue.
DEMO_TARGET_FASTA = """>EGFR_KINASE_DOMAIN|P00533
MRPSGTAGAALLALLAALCPASRALEEKKVCQGTSNKLTQLGTFEDHFLSLQRMFNNCEVVLGNLEITYVQRNYDLSFLKTIQEVAGYVLIALNTVERIPLENLQIIRGNMYYENSYALAVLSNYDANKTGLKELPMRNLQEILHGAVRFSNNPALCNVESIQWRDIVSSDFLSNMSMDFQNHLGSCQKCDPSCPNGSCWGAGEENCQKLTKIICAQQCSGRCRGKSPSDCCHNQCAAGCTGPRESDCLVCRKFRDEATCKDTCPPLMLYNPTTYQMDVNPEGKYSFGATCVKKCPRNYVVTDHGSCVRACGADSYEMEEDGVRKCKKCEGPCRKVCNGIGIGEFKDSLSINATNIKHFKNCTSISGDLHILPVAFRGDSFTHTPPLDPQELDILKTVKEITGFLLIQAWPENRTDLHAFENLEIIRGRTKQHGQFSLAVVSLNITSLGLRSLKEISDGDVIISGNKNLCYANTINWKKLFGTSGQKTKIISNRGENSCKATGQVCHALCSPEGCWGPEPRDCVSCRNVSRGRECVDKCNLLEGEPREFVENSECIQCHPECLPQAMNITCTGRGPDNCIQCAHYIDGPHCVKTCPAGVMGENNTLVWKYADAGHVCHLCHPNCTYGCTGPGLEGCPTNGPKIPSIATGMVGALLLLLVVALGIGLFMRRRHIVRKRTLRRLLQERELVEPLTPSGEAPNQALLRILKETEFKKIKVLGSGAFGTVYKGLWIPEGEKVKIPVAIKELREATSPKANKEILDEAYVMASVDNPHVCRLLGICLTSTVQLITQLMPFGCLLDYVREHKDNIGSQYLLNWCVQIAKGMNYLEDRRLVHRDLAARNVLVKTPQHVKITDFGLAKLLGAEEKEYHAEGGKVPIKWMALESILHRIYTHQSDVWSYGVTVWELMTFGSKPYDGIPASEISSILEKGERLPQPPICTIDVYMIMVKCWMIDADSRPKFRELIIEFSKMARDPQRYLVIQGDERMHLPSPTDSNFYRALMDEEDMDDVVDADEYLIPQQGFFSSPSTSRTPLLSSLSATSNNSTVACIDRNGLQSCPIKEDSFLQRYSSDPTGALTEDSIDDTFLPVPEYINQSVPKRPAGSVQNPVYHNQPLNPAPSRDPHYQDPHSTAVGNPEYLNTVQPTCVNSTFDSPAHWAQKGSHQISLDNPDYQQDFFPKEAKPNGIFKGSTAENAEYLRVAPQSSEFIGA"""

# Classic Haloperidol-like cardiac hERG / CYP2D6 / HepG2 liability lead for repurposing rescue
DEMO_LEAD_SMILES = "O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1"


def _print_dossier_summary(dossier: CounterfactualDossier, paths: dict) -> None:
    console.print(
        Panel.fit(
            f"[bold cyan]CausalPharm-Sandbox Dossier:[/bold cyan] {dossier.dossier_id}\n"
            f"[bold]Target:[/bold] {dossier.primary_target_name}  |  "
            f"[bold]Status:[/bold] [bold green]{dossier.final_status}[/bold green]\n"
            f"[bold]Initial SMILES:[/bold] {dossier.initial_smiles}\n"
            f"[bold]Recommended SMILES:[/bold] {dossier.final_recommended_smiles or 'NONE'}",
            title="Closed-Loop Evaluation Complete",
        )
    )

    table = Table(title="Ranked Candidate Trajectory")
    table.add_column("Rank", justify="right")
    table.add_column("Candidate")
    table.add_column("Decision")
    table.add_column("Score", justify="right")
    table.add_column("Primary Kd", justify="right")
    table.add_column("Min Sel.", justify="right")
    table.add_column("QED", justify="right")
    table.add_column("SA", justify="right")
    table.add_column("cLogP", justify="right")
    table.add_column("Cell Painting")
    table.add_column("Bottlenecks", justify="right")

    for c in dossier.ranked_candidates:
        table.add_row(
            f"#{c['rank']}",
            c["candidate_name"],
            c["decision"],
            f"{c['composite_score']:.1f}",
            f"{c['primary_kd_nM']} nM",
            f"{c['min_selectivity_x']}x",
            f"{c['qed']}",
            f"{c['sa_score']}",
            f"{c['clogp']}",
            c["phenotypic_risk"],
            str(c["bottleneck_count"]),
        )
    console.print(table)
    console.print("\n[bold]Artifacts saved:[/bold]")
    for k, p in paths.items():
        console.print(f"  - {k}: {p}")


@click.group()
def main() -> None:
    """CausalPharm-Sandbox: Autonomous Closed-Loop Causal Drug Repurposing & Toxicity Agent."""


@main.command()
@click.option("--smiles", required=True, help="Candidate small-molecule SMILES string.")
@click.option("--target-fasta", required=True, help="Path to FASTA file or raw FASTA string.")
@click.option("--indication", default="Rare Disease Drug Repurposing", help="Target clinical indication.")
@click.option("--dose", default=1.0, type=float, help="Simulated cellular dose in uM.")
@click.option("--max-iterations", default=4, type=int, help="Maximum closed-loop redesign iterations.")
@click.option("--out-dir", default="outputs/latest_dossier", help="Directory to save JSON/MD/HTML dossier.")
@click.option("--export-sft", is_flag=True, default=True, help="Also export SFT/DPO JSONL datasets.")
def run(
    smiles: str,
    target_fasta: str,
    indication: str,
    dose: float,
    max_iterations: int,
    out_dir: str,
    export_sft: bool,
) -> None:
    """Run the closed-loop CausalPharm evaluation & medicinal chemistry redesign loop."""
    fasta_path = Path(target_fasta)
    fasta_content = fasta_path.read_text(encoding="utf-8") if fasta_path.exists() else target_fasta

    agent = CausalPharmAgent(dose_uM=dose, max_iterations=max_iterations)
    dossier = agent.run(
        smiles=smiles,
        target_fasta=fasta_content,
        disease_indication=indication,
    )
    paths = save_dossier_bundle(dossier, out_dir)
    if export_sft:
        ds = export_sft_and_dpo_datasets([dossier], Path(out_dir) / "training_data")
        paths["sft_jsonl"] = ds["sft_path"]
        paths["dpo_jsonl"] = ds["dpo_path"]
    _print_dossier_summary(dossier, paths)


@main.command()
@click.option("--out-dir", default="outputs/demo_dossier", help="Directory to save demo dossier bundle.")
@click.option("--max-iterations", default=5, type=int, help="Maximum closed-loop iterations.")
def demo(out_dir: str, max_iterations: int) -> None:
    """Run a built-in preclinical drug-repurposing demo with hERG/DILI toxicity rescue."""
    agent = CausalPharmAgent(dose_uM=1.0, max_iterations=max_iterations)
    dossier = agent.run(
        smiles=DEMO_LEAD_SMILES,
        target_fasta=DEMO_TARGET_FASTA,
        disease_indication="Rare Kinase-Driven Oncology Repurposing (hERG/DILI De-Risking Demo)",
        compound_prefix="CP-EGFR",
    )
    paths = save_dossier_bundle(dossier, out_dir)
    ds = export_sft_and_dpo_datasets([dossier], Path(out_dir) / "training_data")
    paths["sft_jsonl"] = ds["sft_path"]
    paths["dpo_jsonl"] = ds["dpo_path"]
    _print_dossier_summary(dossier, paths)


@main.command("mcp-server")
@click.option(
    "--transport",
    type=click.Choice(["stdio", "sse", "streamable-http"]),
    default="stdio",
    help="MCP transport mode.",
)
@click.option("--host", default="0.0.0.0", help="Bind host for HTTP/SSE transport.")
@click.option("--port", default=8080, type=int, help="Bind port for HTTP/SSE transport.")
def mcp_server(transport: str, host: str, port: int) -> None:
    """Start the CausalPharm-Sandbox FastMCP tool server."""
    run_server(transport=transport, host=host, port=port)


@main.command("build-dataset")
@click.option("--dossier-json", required=True, type=click.Path(exists=True), help="Path to dossier.json.")
@click.option("--out-dir", default="outputs/training_data", help="Output directory for SFT/DPO JSONL.")
def build_dataset(dossier_json: str, out_dir: str) -> None:
    """Build SFT & DPO fine-tuning JSONL datasets from an existing Counterfactual Dossier."""
    raw = json.loads(Path(dossier_json).read_text(encoding="utf-8"))
    dossier = CounterfactualDossier(**raw)
    res = export_sft_and_dpo_datasets([dossier], out_dir)
    console.print(f"[green]Exported {res['sft_count']} SFT and {res['dpo_count']} DPO examples to {out_dir}[/green]")


@main.command()
@click.option("--host", default="127.0.0.1", help="Bind host for the web workbench.")
@click.option("--port", default=8500, type=int, help="Port for the web workbench.")
def web(host: str, port: int) -> None:
    """Launch the interactive CausalPharm-Sandbox Web Workbench."""
    from causalpharm.web import run_web_server

    console.print(f"[bold cyan]Starting CausalPharm-Sandbox Web Workbench at http://{host}:{port}[/bold cyan]")
    run_web_server(host=host, port=port)


if __name__ == "__main__":
    main()
