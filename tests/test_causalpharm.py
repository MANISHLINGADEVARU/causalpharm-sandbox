"""End-to-end unit and integration tests for CausalPharm-Sandbox."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from causalpharm.agent.orchestrator import CausalPharmAgent
from causalpharm.cli import DEMO_LEAD_SMILES, DEMO_TARGET_FASTA
from causalpharm.dossier.generator import save_dossier_bundle
from causalpharm.mcp_server import server as mcp_server
from causalpharm.schemas import RiskLevel
from causalpharm.tools.admet import verify_admet_synthesis
from causalpharm.tools.cell_painting import screen_cell_painting
from causalpharm.tools.docking import DEFAULT_OFF_TARGET_PANEL, fold_and_dock
from causalpharm.tools.transcriptome import simulate_transcriptome
from causalpharm.training.dataset_builder import export_sft_and_dpo_datasets

# Clean, polar, drug-like control compound (acetaminophen-like) vs classic hERG/lipophilic CAD blocker
CLEAN_CONTROL_SMILES = "CC(=O)Nc1ccc(O)cc1"
TOXIC_HERG_SMILES = DEMO_LEAD_SMILES  # Haloperidol-like basic piperidine + aryl-Cl/F
ANILINE_ALERT_SMILES = "Nc1ccc(Cc2ccccc2)cc1"


def test_admet_synthesis_real_rdkit_descriptors() -> None:
    res = verify_admet_synthesis(CLEAN_CONTROL_SMILES)
    assert res.molecular_formula == "C8H9NO2"
    assert 150.0 < res.molecular_weight < 152.0
    assert 1.0 <= res.sa_score <= 4.5
    assert res.passes_sa_gate is True
    assert 0.0 <= res.qed <= 1.0
    assert res.retrosynthetic_steps >= 1
    assert len(res.retrosynthetic_route) >= 1


def test_admet_detects_aniline_alert() -> None:
    res = verify_admet_synthesis(ANILINE_ALERT_SMILES)
    assert any("aniline" in a.description.lower() for a in res.structural_alerts)


def test_admet_invalid_smiles_raises() -> None:
    with pytest.raises(ValueError):
        verify_admet_synthesis("NOT_A_VALID_SMILES!!!")


def test_fold_and_dock_safety_panel_and_manifest() -> None:
    res = fold_and_dock(
        smiles=TOXIC_HERG_SMILES,
        target_fasta=DEMO_TARGET_FASTA,
        off_target_panel=DEFAULT_OFF_TARGET_PANEL,
    )
    assert res.primary_target_name == "EGFR_KINASE_DOMAIN"
    assert len(res.off_target_affinities) == 5
    panel_names = {ot.target_name for ot in res.off_target_affinities}
    assert panel_names == {"hERG", "CYP3A4", "CYP2D6", "Nav1.5", "HepG2"}

    # Haloperidol-like basic amine should have tight hERG binding (< 10x selectivity)
    herg = next(ot for ot in res.off_target_affinities if ot.target_name == "hERG")
    assert herg.kd_nM < 500.0
    assert herg.selectivity_flag is True
    assert res.passes_selectivity_gate is False
    assert res.boltz2_input_manifest["version"] == 1


def test_simulate_transcriptome_causal_trace_format() -> None:
    dock = fold_and_dock(TOXIC_HERG_SMILES, DEMO_TARGET_FASTA)
    tx_cardiac = simulate_transcriptome(
        smiles=TOXIC_HERG_SMILES,
        cell_line="iPSC-CM",
        dose_uM=1.0,
        docking_context=dock,
        compound_name="Haloperidol-Lead",
    )
    assert tx_cardiac.toxicity_risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
    assert "<think>" in tx_cardiac.formatted_sft_response
    assert "</think>" in tx_cardiac.formatted_sft_response
    assert "### Counterfactual Perturbation Summary" in tx_cardiac.formatted_sft_response
    assert len(tx_cardiac.causal_chain) >= 3
    assert any(p.pathway_id == "KEGG:hsa04261" for p in tx_cardiac.disrupted_pathways)


def test_cell_painting_separates_lipophilic_cad_from_clean_control() -> None:
    cp_toxic = screen_cell_painting(TOXIC_HERG_SMILES)
    cp_clean = screen_cell_painting(CLEAN_CONTROL_SMILES)
    assert len(cp_toxic.channels) == 5
    assert cp_toxic.mitochondrial_stress_prob > cp_clean.mitochondrial_stress_prob
    assert cp_clean.passes_phenotypic_gate is True


def test_closed_loop_agent_optimizes_toxic_lead_and_writes_dossier(tmp_path: Path) -> None:
    agent = CausalPharmAgent(dose_uM=1.0, max_iterations=4)
    dossier = agent.run(
        smiles=TOXIC_HERG_SMILES,
        target_fasta=DEMO_TARGET_FASTA,
        disease_indication="Preclinical Kinase Repurposing Test",
    )
    assert dossier.total_iterations >= 2
    assert len(dossier.tool_execution_logs) >= 8

    # Iterative optimization should strictly improve the composite score over iteration 1
    first_score = dossier.iterations[0].composite_safety_efficacy_score
    best_score = max(r.composite_safety_efficacy_score for r in dossier.iterations)
    assert best_score > first_score
    assert dossier.final_recommended_smiles is not None

    # All MCP tool calls should succeed cleanly; safety flags tracked separately in safety_gate
    assert all(log.status == "SUCCESS" for log in dossier.tool_execution_logs)
    assert any(log.safety_gate == "SAFETY_FLAG" for log in dossier.tool_execution_logs)
    assert any(log.safety_gate == "PASS" for log in dossier.tool_execution_logs)

    # Save full dossier bundle & verify all artifacts exist including pharmacist-only binary PDF
    bundle = save_dossier_bundle(dossier, tmp_path / "dossier_out")
    assert bundle["pdf"].exists()
    pdf_bytes = bundle["pdf"].read_bytes()
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 5000
    assert b"streamable-http" not in pdf_bytes
    assert b"MCP Tool Execution Audit Log" not in pdf_bytes
    assert bundle["json"].exists()
    assert bundle["markdown"].exists()
    assert bundle["html"].exists()
    assert bundle["boltz2_manifest"].exists()
    assert "<svg" in bundle["html"].read_text(encoding="utf-8")

    # Export SFT and DPO training datasets
    ds = export_sft_and_dpo_datasets([dossier], tmp_path / "training_out")
    assert ds["sft_count"] >= 2
    assert ds["dpo_count"] == ds["sft_count"]
    first_sft = json.loads(ds["sft_path"].read_text(encoding="utf-8").splitlines()[0])
    assert "<|system|>" in first_sft["chatml"]
    assert "<think>" in first_sft["chatml"]
    first_dpo = json.loads(ds["dpo_path"].read_text(encoding="utf-8").splitlines()[0])
    assert set(first_dpo.keys()) >= {"prompt", "chosen", "rejected"}


def test_mcp_server_tool_wrappers_return_valid_json() -> None:
    admet_json = mcp_server.verify_admet_synthesis(CLEAN_CONTROL_SMILES)
    assert json.loads(admet_json)["molecular_formula"] == "C8H9NO2"

    dock_json = mcp_server.fold_and_dock(CLEAN_CONTROL_SMILES, DEMO_TARGET_FASTA)
    assert json.loads(dock_json)["primary_target_name"] == "EGFR_KINASE_DOMAIN"

    tx_json = mcp_server.simulate_transcriptome(CLEAN_CONTROL_SMILES, "HepG2", 1.0)
    assert json.loads(tx_json)["cell_line"] == "HepG2"

    cp_json = mcp_server.screen_cell_painting(CLEAN_CONTROL_SMILES)
    assert len(json.loads(cp_json)["channels"]) == 5

    catalog_json = mcp_server.core_datasets_catalog()
    assert "Tahoe-100M" in catalog_json


@pytest.mark.asyncio
async def test_real_mcp_stdio_roundtrip_all_four_tools() -> None:
    import sys
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "causalpharm.mcp_server.server"],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            names = {t.name for t in listed.tools}
            assert names == {
                "fold_and_dock",
                "verify_admet_synthesis",
                "simulate_transcriptome",
                "screen_cell_painting",
            }
            r1 = await session.call_tool("verify_admet_synthesis", {"smiles": CLEAN_CONTROL_SMILES})
            assert json.loads(r1.content[0].text)["molecular_formula"] == "C8H9NO2"
            r2 = await session.call_tool(
                "fold_and_dock",
                {"smiles": CLEAN_CONTROL_SMILES, "target_fasta": DEMO_TARGET_FASTA},
            )
            assert json.loads(r2.content[0].text)["primary_target_name"] == "EGFR_KINASE_DOMAIN"
            r3 = await session.call_tool(
                "simulate_transcriptome",
                {"smiles": CLEAN_CONTROL_SMILES, "cell_line": "HepG2", "dose_uM": 1.0},
            )
            assert json.loads(r3.content[0].text)["cell_line"] == "HepG2"
            r4 = await session.call_tool("screen_cell_painting", {"smiles": CLEAN_CONTROL_SMILES})
            assert len(json.loads(r4.content[0].text)["channels"]) == 5


def test_web_workbench_and_mcp_api_routes() -> None:
    from starlette.testclient import TestClient
    from causalpharm.web import app

    client = TestClient(app)
    assert client.get("/favicon.ico").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200

    mcp_stat = client.get("/api/mcp/status")
    assert mcp_stat.status_code == 200
    assert mcp_stat.json()["tool_count"] == 4

    mcp_call = client.post(
        "/api/mcp/call",
        json={"tool_name": "verify_admet_synthesis", "arguments": {"smiles": "CC(=O)Nc1ccc(C(=O)N2CCOCC2)cc1"}},
    )
    assert mcp_call.status_code == 200
    assert mcp_call.json()["result"]["passes_admet_gate"] is True

    ev = client.post(
        "/api/evaluate",
        json={
            "smiles": "CC(=O)Nc1ccc(C(=O)N2CCOCC2)cc1",
            "indication": "PDF Export Verification",
            "dose_uM": 1.0,
            "max_iterations": 2,
            "target_fasta": DEMO_TARGET_FASTA,
        },
    )
    assert ev.status_code == 200
    pdf_url = ev.json()["downloads"]["pdf"]
    pdf_resp = client.get(pdf_url)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
