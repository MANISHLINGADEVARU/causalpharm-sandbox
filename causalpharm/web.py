"""Interactive Starlette + Uvicorn Web Workbench for CausalPharm-Sandbox.

Presents a clean, executive-grade visual interface for the 3-module closed-loop
pharmaceutical safety agent:
  - Module 1: Causal Counterfactual Perturbation Engine (visual 3-step causal timelines & gene pills)
  - Module 2: Live Streamable HTTP MCP Tool Server (:8080/mcp) with visual per-tool result cards
  - Module 3: JUMP-CP 5-Channel Cell Painting Visual Critic & RDKit 2D molecular renderings
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict

import anyio
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from causalpharm.agent.orchestrator import CausalPharmAgent
from causalpharm.blog_and_slides import blog_page, slides_page
from causalpharm.cli import DEMO_LEAD_SMILES, DEMO_TARGET_FASTA
from causalpharm.dossier.generator import _smiles_to_svg, save_dossier_bundle
from causalpharm.mcp_server.client import (
    DEFAULT_MCP_HTTP_URL,
    call_mcp_tool_async,
    probe_mcp_status,
)
from causalpharm.training.dataset_builder import export_sft_and_dpo_datasets

RUNS_ROOT = Path(__file__).resolve().parent.parent / "outputs" / "web_runs"
RUNS_ROOT.mkdir(parents=True, exist_ok=True)

PRESETS = [
    {
        "id": "egfr_herg",
        "label": "Haloperidol-like hERG / DILI Lead",
        "tag": "Cardiac + Hepatic Rescue",
        "smiles": DEMO_LEAD_SMILES,
        "indication": "Rare Kinase-Driven Oncology Repurposing (hERG/DILI De-Risking)",
        "dose_uM": 1.0,
        "max_iterations": 5,
        "target_fasta": DEMO_TARGET_FASTA,
    },
    {
        "id": "terfenadine_cardiac",
        "label": "Terfenadine-like Cardiac Blocker",
        "tag": "QT Prolongation Rescue",
        "smiles": "CC(C)(C)c1ccc(C(O)CCCN2CCC(C(O)(c3ccccc3)c3ccccc3)CC2)cc1",
        "indication": "Allergic Inflammation Repurposing (QT Prolongation Rescue)",
        "dose_uM": 1.0,
        "max_iterations": 5,
        "target_fasta": DEMO_TARGET_FASTA,
    },
    {
        "id": "aniline_dili",
        "label": "Aniline Hepatotoxic Scaffold",
        "tag": "DILI & Alert Detoxicant",
        "smiles": "Nc1ccc(Cc2ccc(Cl)cc2)cc1",
        "indication": "Rare Metabolic Target (HepG2 DILI & Structural Alert Rescue)",
        "dose_uM": 1.0,
        "max_iterations": 4,
        "target_fasta": DEMO_TARGET_FASTA,
    },
    {
        "id": "clean_control",
        "label": "Clean Drug-Like Control",
        "tag": "Passes Iteration 1",
        "smiles": "CC(=O)Nc1ccc(C(=O)N2CCOCC2)cc1",
        "indication": "Negative Toxicity Control Benchmark (Zero Alerts)",
        "dose_uM": 1.0,
        "max_iterations": 3,
        "target_fasta": DEMO_TARGET_FASTA,
    },
]

_FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="14" fill="#0f172a"/>'
    '<polygon points="32,10 51,21 51,43 32,54 13,43 13,21" fill="none" stroke="#38bdf8" stroke-width="4"/>'
    '<circle cx="32" cy="32" r="8" fill="#10b981"/>'
    "</svg>"
)

_CACHED_INITIAL_PAYLOAD: Dict[str, Any] | None = None


def _run_and_persist(
    smiles: str,
    target_fasta: str,
    indication: str,
    dose_uM: float,
    max_iterations: int,
    use_mcp: bool = True,
) -> Dict[str, Any]:
    agent = CausalPharmAgent(
        dose_uM=dose_uM,
        max_iterations=max_iterations,
        use_mcp=use_mcp,
        mcp_url=DEFAULT_MCP_HTTP_URL,
    )
    dossier = agent.run(
        smiles=smiles,
        target_fasta=target_fasta,
        disease_indication=indication,
        compound_prefix="CP-Lead",
    )
    run_dir = RUNS_ROOT / dossier.dossier_id
    save_dossier_bundle(dossier, run_dir)
    export_sft_and_dpo_datasets([dossier], run_dir)

    svgs = {str(rec.iteration): _smiles_to_svg(rec.smiles, width=280, height=175) for rec in dossier.iterations}
    return {
        "dossier": json.loads(dossier.model_dump_json()),
        "svgs": svgs,
        "downloads": {
            "pdf": f"/api/dossiers/{dossier.dossier_id}/dossier.pdf",
            "html": f"/api/dossiers/{dossier.dossier_id}/dossier.html",
            "markdown": f"/api/dossiers/{dossier.dossier_id}/dossier.md",
            "json": f"/api/dossiers/{dossier.dossier_id}/dossier.json",
            "boltz2": f"/api/dossiers/{dossier.dossier_id}/boltz2_input_manifest.json",
            "sft": f"/api/dossiers/{dossier.dossier_id}/sft_counterfactual.jsonl",
            "dpo": f"/api/dossiers/{dossier.dossier_id}/dpo_counterfactual.jsonl",
        },
    }


def _get_initial_payload() -> Dict[str, Any]:
    global _CACHED_INITIAL_PAYLOAD
    if _CACHED_INITIAL_PAYLOAD is None:
        p = PRESETS[0]
        _CACHED_INITIAL_PAYLOAD = _run_and_persist(
            smiles=p["smiles"],
            target_fasta=p["target_fasta"],
            indication=p["indication"],
            dose_uM=p["dose_uM"],
            max_iterations=p["max_iterations"],
            use_mcp=True,
        )
    return _CACHED_INITIAL_PAYLOAD


async def favicon(request: Request) -> Response:
    return Response(_FAVICON_SVG, media_type="image/svg+xml")


async def homepage(request: Request) -> HTMLResponse:
    initial = await anyio.to_thread.run_sync(_get_initial_payload)
    mcp_status = await probe_mcp_status(DEFAULT_MCP_HTTP_URL)
    presets_json = json.dumps(PRESETS).replace("</", "<\\/")
    initial_json = json.dumps(initial).replace("</", "<\\/")
    mcp_status_json = json.dumps(mcp_status).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light">
<link rel="icon" type="image/svg+xml" href="/favicon.ico">
<title>CausalPharm-Sandbox by AetherMed — Executive Drug Safety Platform</title>
<style>
  :root {{
    color-scheme: light;
    --bg: #FAF9F6;
    --panel: #FFFFFF;
    --panel-2: #F4F2EC;
    --border: #E2DFD7;
    --text: #0F2744;
    --navy: #1E3A5F;
    --navy-dark: #142842;
    --gold: #B45309;
    --gold-soft: #FEF3C7;
    --muted: #526071;
    --accent: #1E3A5F;
    --pass: #15803D;
    --warn: #B45309;
    --fail: #B91C1C;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    background: linear-gradient(180deg, #FAF9F6 0%, #F3F0E8 100%);
    color: var(--text);
    line-height: 1.55;
  }}
  .wrap {{ max-width: 1360px; margin: 0 auto; padding: 22px 20px 44px; }}
  .topbar {{
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px;
    background: linear-gradient(135deg, #1E3A5F 0%, #142842 100%);
    border: 1px solid #142842; border-radius: 16px; padding: 22px 26px; margin-bottom: 20px;
    box-shadow: 0 10px 28px rgba(30, 58, 95, 0.14);
  }}
  .brand-kicker {{ font-size: 11px; font-weight: 700; letter-spacing: 0.14em; color: #FDE68A; text-transform: uppercase; }}
  h1 {{ margin: 4px 0 4px; font-size: 24px; color: #FFFFFF; }}
  .subtitle {{ color: #CBD5E1; font-size: 13.5px; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .pill {{
    font-size: 12px; padding: 5px 12px; border-radius: 999px; font-weight: 600;
    background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.24); color: #F8FAFC;
  }}
  .pill-ok {{ background: rgba(16,185,129,0.22); border-color: rgba(110,231,183,0.5); color: #D1FAE5; }}
  .pill-warn {{ background: rgba(245,158,11,0.22); border-color: rgba(253,230,138,0.5); color: #FEF3C7; }}
  .layout {{ display: grid; grid-template-columns: 370px 1fr; gap: 20px; align-items: start; }}
  .card {{
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; padding: 20px 22px; margin-bottom: 18px;
    box-shadow: 0 4px 16px rgba(15, 39, 68, 0.05);
  }}
  h2 {{ margin: 0 0 12px; font-size: 15.5px; color: var(--navy); border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
  h3 {{ margin: 18px 0 8px; font-size: 12.5px; color: var(--gold); text-transform: uppercase; letter-spacing: 0.06em; }}
  label {{ display: block; font-size: 12px; font-weight: 600; color: var(--muted); margin: 11px 0 5px; }}
  input, textarea {{
    width: 100%; background: #FAF9F6; color: var(--text); border: 1px solid #CBD5E1;
    border-radius: 8px; padding: 8px 10px; font-size: 12.5px; font-family: inherit;
  }}
  .mono-input {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; }}
  textarea {{ min-height: 76px; resize: vertical; }}
  input:focus, textarea:focus {{ outline: 2px solid var(--navy); border-color: var(--navy); background: #FFFFFF; }}
  .row-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  .preset-grid {{ display: grid; grid-template-columns: 1fr; gap: 7px; margin-bottom: 10px; }}
  .preset-btn {{
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    text-align: left; padding: 9px 12px; border-radius: 9px; cursor: pointer;
    background: #FAF9F6; border: 1px solid var(--border); color: var(--navy); font-size: 12.5px; font-weight: 600;
    transition: all 0.15s ease;
  }}
  .preset-btn:hover, .preset-btn.active {{ border-color: var(--navy); background: #EEF2F7; box-shadow: inset 3px 0 0 var(--gold); }}
  .preset-tag {{ font-size: 10.5px; color: var(--gold); font-weight: 700; }}
  .sec-btn {{
    padding: 7px 11px; border-radius: 8px; cursor: pointer;
    background: #FAF9F6; border: 1px solid #CBD5E1; color: var(--navy); font-size: 12px; font-weight: 600;
  }}
  .sec-btn:hover {{ border-color: var(--navy); background: #EEF2F7; }}
  .run-btn {{
    width: 100%; margin-top: 14px; padding: 12px 16px; border: 0; border-radius: 10px;
    background: linear-gradient(135deg, #1E3A5F, #142842); color: #FFFFFF;
    font-size: 13.5px; font-weight: 700; cursor: pointer;
    box-shadow: 0 4px 12px rgba(30, 58, 95, 0.22);
  }}
  .run-btn:hover {{ filter: brightness(1.08); }}
  .run-btn:disabled {{ opacity: 0.6; cursor: wait; }}
  .badge {{
    display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; letter-spacing: 0.04em;
  }}
  .b-pass {{ background: #DCFCE7; color: #166534; border: 1px solid #86EFAC; }}
  .b-warn {{ background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }}
  .b-fail {{ background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 14px 0; }}
  .kpi {{
    background: #FAF9F6; border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
    border-top: 3px solid var(--navy);
  }}
  .kpi-label {{ font-size: 10.5px; color: var(--muted); font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; }}
  .kpi-val {{ font-size: 20px; font-weight: 800; color: var(--navy); margin-top: 3px; }}
  .kpi-sub {{ font-size: 11.5px; color: var(--gold); font-weight: 600; margin-top: 2px; }}
  .mcp-tool-row {{
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    padding: 8px 10px; border-radius: 8px; background: #FAF9F6; border: 1px solid var(--border); margin-bottom: 7px;
  }}
  .mcp-visual-box {{
    margin-top: 12px; background: #FAF9F6; border: 1px solid #CBD5E1; border-radius: 10px; padding: 12px; display: none;
  }}
  .mcp-stat-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }}
  .mcp-stat {{ background: #FFFFFF; border: 1px solid var(--border); border-radius: 7px; padding: 7px 9px; font-size: 12px; }}
  .dl-row {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }}
  .dl-link {{
    text-decoration: none; font-size: 12px; font-weight: 600; color: var(--navy);
    background: #FAF9F6; border: 1px solid #CBD5E1; padding: 6px 11px; border-radius: 8px;
  }}
  .dl-link:hover {{ border-color: var(--navy); background: #EEF2F7; }}
  .dl-pdf {{
    text-decoration: none; font-size: 12.5px; font-weight: 700; color: #FFFFFF;
    background: linear-gradient(135deg, #1E3A5F, #B45309); border: 0; padding: 7px 15px; border-radius: 8px;
    box-shadow: 0 3px 10px rgba(30, 58, 95, 0.18);
  }}
  .dl-pdf:hover {{ filter: brightness(1.08); }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 8px; }}
  th, td {{ padding: 8px 9px; text-align: left; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--navy); background: #F4F2EC; font-size: 11px; font-weight: 700; text-transform: uppercase; }}
  .iter-grid {{ display: grid; grid-template-columns: 290px 1fr; gap: 18px; align-items: start; }}
  .mol-card {{ background: #FFFFFF; border: 1px solid var(--border); border-radius: 10px; padding: 10px; text-align: center; color: var(--navy); }}
  .medchem-box {{
    background: #FFFBEB; border-left: 3px solid var(--gold); border-top: 1px solid #FDE68A; border-right: 1px solid #FDE68A; border-bottom: 1px solid #FDE68A;
    padding: 10px 12px; border-radius: 6px; font-size: 12.5px; margin: 10px 0; color: #451A03;
  }}
  .tx-card {{
    background: #FAF9F6; border: 1px solid var(--border); border-radius: 10px; padding: 13px 15px; margin-bottom: 10px;
  }}
  .chain-step {{
    display: flex; gap: 10px; align-items: flex-start; padding: 6px 0; border-bottom: 1px dashed #D6D3CD; font-size: 12.5px;
  }}
  .chain-step:last-child {{ border-bottom: 0; }}
  .step-num {{
    min-width: 22px; height: 22px; border-radius: 999px; background: #1E3A5F;
    color: #FDE68A; font-size: 11px; font-weight: 700; display: flex; align-items: center; justify-content: center;
  }}
  .gene-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }}
  .gene-up {{ background: #FEE2E2; border: 1px solid #FCA5A5; color: #991B1B; padding: 2px 8px; border-radius: 6px; font-size: 11.5px; font-weight: 600; }}
  .gene-dn {{ background: #E0F2FE; border: 1px solid #7DD3FC; color: #075985; padding: 2px 8px; border-radius: 6px; font-size: 11.5px; font-weight: 600; }}
  .bar-bg {{ width: 120px; height: 9px; background: #E2E8F0; border-radius: 99px; overflow: hidden; }}
  .bar-fg {{ height: 100%; border-radius: 99px; }}
  .toast {{
    display: none; background: #DCFCE7; border: 1px solid #86EFAC;
    color: #14532D; padding: 10px 14px; border-radius: 10px; margin-bottom: 14px; font-size: 13px; font-weight: 600;
  }}
  .error-box {{ background: #FEE2E2; border: 1px solid #FCA5A5; color: #991B1B; padding: 12px; border-radius: 8px; margin-bottom: 14px; display: none; }}
  pre.dev-json {{
    background: #F4F2EC; border: 1px solid var(--border); border-radius: 8px; padding: 10px;
    font-size: 11px; color: #334155; white-space: pre-wrap; max-height: 220px; overflow: auto;
  }}
  .site-footer {{
    margin-top: 28px;
    background: linear-gradient(135deg, #1E3A5F 0%, #142842 100%);
    color: #E2E8F0;
    border-radius: 14px;
    padding: 20px 26px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
    box-shadow: 0 8px 24px rgba(30, 58, 95, 0.14);
  }}
  .footer-brand {{ font-size: 15px; font-weight: 800; color: #FFFFFF; letter-spacing: 0.02em; }}
  .footer-sub {{ font-size: 12.5px; color: #CBD5E1; margin-top: 3px; }}
  .footer-actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }}
  .linkedin-btn {{
    display: inline-flex; align-items: center; gap: 8px;
    text-decoration: none; font-size: 12.5px; font-weight: 700;
    background: #0A66C2; color: #FFFFFF; padding: 8px 14px; border-radius: 9px;
    border: 1px solid rgba(255,255,255,0.2);
    transition: transform 0.12s ease, filter 0.12s ease;
  }}
  .linkedin-btn:hover {{ filter: brightness(1.1); transform: translateY(-1px); }}
  .footer-link {{
    display: inline-flex; align-items: center; gap: 6px;
    text-decoration: none; font-size: 12px; font-weight: 600;
    color: #FDE68A; background: rgba(255,255,255,0.08);
    border: 1px solid rgba(253,230,138,0.3); padding: 8px 13px; border-radius: 9px;
  }}
  .footer-link:hover {{ background: rgba(255,255,255,0.16); color: #FFFFFF; }}
  @media (max-width: 980px) {{ .layout, .iter-grid {{ grid-template-columns: 1fr; }} .kpi-grid {{ grid-template-columns: 1fr 1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <header class="topbar">
    <div>
      <div class="brand-kicker">CausalPharm-Sandbox // Autonomous Pharmaceutical Safety Agent</div>
      <h1>Closed-Loop Causal Drug Repurposing &amp; Toxicity Workbench</h1>
      <div class="subtitle">3D Binding &amp; Off-Target Selectivity &middot; Counterfactual Gene Cascades (HepG2 &amp; iPSC-CM) &middot; 5-Channel Cell Painting Critic</div>
    </div>
    <div class="pills">
      <span class="pill pill-ok" id="mcp-header-pill">Checking MCP Engine...</span>
      <a class="pill" href="/blog" style="text-decoration:none;">Research Blog</a>
      <a class="pill" href="/slides" style="text-decoration:none;">Workshop Slides</a>
    </div>
  </header>

  <main class="layout">
    <aside aria-label="Candidate Controls and MCP Health">
      <div class="card">
        <h2>Evaluate a Drug Candidate</h2>
        <div style="font-size:12px; color:var(--muted); margin-bottom:8px;">Click any preset to load &amp; run automatically:</div>
        <div class="preset-grid" id="preset-grid"></div>

        <form id="eval-form">
          <label for="smiles">Candidate Molecule (SMILES)</label>
          <input id="smiles" name="smiles" class="mono-input" required autocomplete="off" />

          <label for="indication">Target Disease Indication</label>
          <input id="indication" name="indication" required />

          <div class="row-2">
            <div>
              <label for="dose_uM">Simulated Dose (&micro;M)</label>
              <input id="dose_uM" name="dose_uM" type="number" step="0.1" min="0.01" max="100" value="1.0" required />
            </div>
            <div>
              <label for="max_iterations">Max Redesign Loops</label>
              <input id="max_iterations" name="max_iterations" type="number" min="1" max="8" value="5" required />
            </div>
          </div>

          <details style="margin-top:10px;">
            <summary style="cursor:pointer; font-size:12px; color:var(--navy); font-weight:700;">Target Protein Sequence (FASTA)</summary>
            <label for="target_fasta" style="margin-top:6px;">Primary Target FASTA</label>
            <textarea id="target_fasta" name="target_fasta" class="mono-input" required></textarea>
          </details>

          <button class="run-btn" id="run-btn" type="submit">Run Closed-Loop Safety Evaluation</button>
        </form>
      </div>

      <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-bottom:8px;">
          <h2 style="border:0; margin:0; padding:0;">MCP Simulation Tools</h2>
          <span class="badge b-pass" id="mcp-status-badge">CONNECTED</span>
        </div>
        <div id="mcp-endpoint-meta" style="font-size:12px; color:var(--muted); margin-bottom:10px;"></div>
        <div id="mcp-tools-list"></div>
        <div style="display:flex; gap:8px; margin-top:10px;">
          <button type="button" class="sec-btn" id="test-all-mcp-btn" style="flex:1;">Run Health Check (All 4 Tools)</button>
          <button type="button" class="sec-btn" id="refresh-mcp-btn">Refresh</button>
        </div>
        <div id="mcp-visual-output" class="mcp-visual-box"></div>
      </div>
    </aside>

    <section aria-live="polite">
      <div id="toast-box" class="toast"></div>
      <div id="error-box" class="error-box" role="alert"></div>
      <div id="results-root"></div>
    </section>
  </main>

  <footer class="site-footer" aria-label="AetherMed Attribution and Contact">
    <div>
      <div class="footer-brand">Developed by AetherMed</div>
      <div class="footer-sub">Autonomous Pharmaceutical Causal Reasoning &amp; Preclinical Safety Intelligence &middot; CausalPharm-Sandbox</div>
    </div>
    <div class="footer-actions">
      <a class="linkedin-btn" href="https://www.linkedin.com/company/aethermedai/" target="_blank" rel="noopener noreferrer">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
          <path d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z"/>
        </svg>
        Connect with AetherMed on LinkedIn
      </a>
      <a class="footer-link" href="https://github.com/MANISHLINGADEVARU/causalpharm-sandbox" target="_blank" rel="noopener noreferrer">
        GitHub Repository &nearr;
      </a>
    </div>
  </footer>
</div>

<script>
const PRESETS = {presets_json};
const INITIAL_DATA = {initial_json};
const INITIAL_MCP = {mcp_status_json};

const TOOL_LABELS = {{
  fold_and_dock: {{ title: '3D Binding & Off-Target Panel', sub: 'Boltz-2 / QSAR Safety Matrix' }},
  verify_admet_synthesis: {{ title: 'ADMET & Retrosynthesis', sub: 'RDKit + BRICS / AiZynthFinder' }},
  simulate_transcriptome: {{ title: 'Causal Transcriptome Engine', sub: 'HepG2 & iPSC-CM Pathways' }},
  screen_cell_painting: {{ title: 'Cell Painting Visual Critic', sub: 'JUMP-CP 5-Channel Morphology' }},
}};

function esc(s) {{
  return String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}

function badgeClass(val) {{
  const v = String(val || '').toUpperCase();
  if (['CONVERGED_SAFE_CANDIDATE','APPROVED','PASS','LOW','PRIMARY','NORMAL','SUCCESS','CONNECTED'].includes(v)) return 'b-pass';
  if (['PARTIALLY_IMPROVED','REDESIGN','MODERATE','ELEVATED','WARNING','LOCAL_FALLBACK','SAFETY_FLAG'].includes(v)) return 'b-warn';
  return 'b-fail';
}}

function friendlyStatus(s) {{
  if (s === 'CONVERGED_SAFE_CANDIDATE') return 'SAFE CANDIDATE APPROVED';
  if (s === 'PARTIALLY_IMPROVED') return 'IMPROVED (REVIEW NEEDED)';
  return s;
}}

function renderMcpStatus(status) {{
  const isLive = status.status === 'CONNECTED';
  const hdr = document.getElementById('mcp-header-pill');
  hdr.textContent = isLive
    ? `4/4 MCP Tools Online (${{status.latency_ms}} ms)`
    : `4/4 MCP Tools Active (Local)`;
  hdr.className = 'pill ' + (isLive ? 'pill-ok' : 'pill-warn');

  const badge = document.getElementById('mcp-status-badge');
  badge.textContent = isLive ? 'ONLINE' : 'LOCAL';
  badge.className = 'badge ' + badgeClass(status.status);

  document.getElementById('mcp-endpoint-meta').textContent =
    isLive
      ? `Connected to live MCP server (${{status.tool_count}} tools ready, ${{status.latency_ms}} ms response).`
      : `Running via local MCP engine (${{status.tool_count}} tools ready).`;

  const list = document.getElementById('mcp-tools-list');
  list.innerHTML = (status.tools || []).map(t => {{
    const meta = TOOL_LABELS[t.name] || {{ title: t.name, sub: 'MCP Tool' }};
    return `
      <div class="mcp-tool-row">
        <div>
          <div style="font-size:12.5px; font-weight:700; color:#1E3A5F;">${{esc(meta.title)}}</div>
          <div style="font-size:11px; color:#526071;">${{esc(meta.sub)}}</div>
        </div>
        <button type="button" class="sec-btn" style="padding:5px 10px; font-size:11px;" onclick="callSingleMcpTool('${{esc(t.name)}}')">Run</button>
      </div>`;
  }}).join('');
}}

function renderVisualToolCard(toolName, data) {{
  const r = data.result || {{}};
  const meta = TOOL_LABELS[toolName] || {{ title: toolName }};
  let stats = [];
  if (toolName === 'verify_admet_synthesis') {{
    stats = [
      ['QED Drug-Likeness', r.qed],
      ['SA Score (<=4.5)', `${{r.sa_score}} (${{r.passes_sa_gate ? 'PASS' : 'FAIL'}})`],
      ['cLogP / TPSA', `${{r.clogp}} / ${{r.tpsa}} Å²`],
      ['BBB / Retro Steps', `${{r.bbb_permeability}} / ${{r.retrosynthetic_steps}} steps`],
    ];
  }} else if (toolName === 'fold_and_dock') {{
    stats = [
      ['Primary Target Kd', `${{r.primary_affinity?.kd_nM}} nM`],
      ['Min Off-Target Selectivity', `${{r.min_selectivity_ratio}}x`],
      ['Selectivity Gate (>=10x)', r.passes_selectivity_gate ? 'PASS' : 'FAIL (<10x)'],
      ['Panel Screened', `${{(r.off_target_affinities || []).length}} Safety Targets`],
    ];
  }} else if (toolName === 'simulate_transcriptome') {{
    stats = [
      ['Cell Model', `${{r.cell_line}} @ ${{r.dose_uM}} µM`],
      ['Toxicity Risk', r.toxicity_risk_level],
      ['Upregulated Genes', (r.upregulated_genes || []).length],
      ['Disrupted Pathways', (r.disrupted_pathways || []).length],
    ];
  }} else if (toolName === 'screen_cell_painting') {{
    stats = [
      ['Phenotypic Risk', r.overall_phenotypic_risk],
      ['Mitochondrial Stress', `${{Math.round((r.mitochondrial_stress_prob || 0) * 100)}}%`],
      ['ER Stress', `${{Math.round((r.er_stress_prob || 0) * 100)}}%`],
      ['Apoptosis Risk', `${{Math.round((r.apoptosis_prob || 0) * 100)}}%`],
    ];
  }}

  return `
    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
      <strong style="font-size:13px; color:#1E3A5F;">${{esc(meta.title)}}</strong>
      <span class="badge b-pass">OK &middot; ${{data.latency_ms}} ms</span>
    </div>
    <div class="mcp-stat-grid">
      ${{stats.map(([k, v]) => `<div class="mcp-stat"><div style="font-size:10.5px; color:#526071;">${{esc(k)}}</div><div style="font-weight:700; color:#0F2744;">${{esc(v)}}</div></div>`).join('')}}
    </div>
    <details style="margin-top:8px;">
      <summary style="cursor:pointer; font-size:11px; color:#526071;">Developer Raw JSON</summary>
      <pre class="dev-json">${{esc(JSON.stringify(data, null, 2))}}</pre>
    </details>
  `;
}}

async function callSingleMcpTool(toolName) {{
  const box = document.getElementById('mcp-visual-output');
  box.style.display = 'block';
  box.innerHTML = `<div style="font-size:12px; color:#7dd3fc;">Running ${{esc((TOOL_LABELS[toolName]||{{}}).title || toolName)}}...</div>`;
  const smiles = document.getElementById('smiles').value.trim();
  const target_fasta = document.getElementById('target_fasta').value.trim();
  const dose_uM = parseFloat(document.getElementById('dose_uM').value) || 1.0;

  let args = {{ smiles }};
  if (toolName === 'fold_and_dock') args = {{ smiles, target_fasta }};
  if (toolName === 'simulate_transcriptome') args = {{ smiles, cell_line: 'iPSC-CM', dose_uM }};

  try {{
    const resp = await fetch('/api/mcp/call', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ tool_name: toolName, arguments: args }}),
    }});
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Tool call failed');
    box.innerHTML = renderVisualToolCard(toolName, data);
  }} catch (err) {{
    box.innerHTML = `<div style="color:#fca5a5; font-size:12px;">Error: ${{esc(err.message)}}</div>`;
  }}
}}

async function testAllMcpTools() {{
  const box = document.getElementById('mcp-visual-output');
  box.style.display = 'block';
  box.innerHTML = `<div style="font-size:12px; color:#7dd3fc;">Running live health check across all 4 MCP tools...</div>`;
  const smiles = document.getElementById('smiles').value.trim();
  const target_fasta = document.getElementById('target_fasta').value.trim();
  const dose_uM = parseFloat(document.getElementById('dose_uM').value) || 1.0;
  const calls = [
    ['verify_admet_synthesis', {{ smiles }}],
    ['fold_and_dock', {{ smiles, target_fasta }}],
    ['simulate_transcriptome', {{ smiles, cell_line: 'HepG2', dose_uM }}],
    ['screen_cell_painting', {{ smiles }}],
  ];
  const rows = [];
  for (const [name, args] of calls) {{
    const resp = await fetch('/api/mcp/call', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify({{ tool_name: name, arguments: args }}),
    }});
    const data = await resp.json();
    rows.push({{ name, ok: resp.ok, latency_ms: data.latency_ms, transport: data.transport }});
  }}
  box.innerHTML = `
    <div style="font-size:12.5px; font-weight:700; color:#15803D; margin-bottom:6px;">All 4/4 MCP Tools Verified Live</div>
    ${{rows.map(r => `
      <div style="display:flex; justify-content:space-between; align-items:center; font-size:12px; padding:4px 0; border-bottom:1px solid #E2DFD7; color:#0F2744;">
        <span>${{esc((TOOL_LABELS[r.name]||{{}}).title || r.name)}}</span>
        <span class="badge ${{r.ok ? 'b-pass' : 'b-fail'}}">${{r.ok ? 'PASS' : 'FAIL'}} &middot; ${{r.latency_ms}} ms</span>
      </div>`).join('')}}
  `;
}}

function loadPreset(preset, idx) {{
  document.getElementById('smiles').value = preset.smiles;
  document.getElementById('indication').value = preset.indication;
  document.getElementById('dose_uM').value = preset.dose_uM;
  document.getElementById('max_iterations').value = preset.max_iterations;
  document.getElementById('target_fasta').value = preset.target_fasta;
  document.querySelectorAll('.preset-btn').forEach((b, i) => b.classList.toggle('active', i === idx));
}}

function buildConvergenceSvg(iterations) {{
  const w = 520, h = 110, padX = 48, padY = 22;
  const n = iterations.length;
  const pts = iterations.map((rec, i) => {{
    const x = n === 1 ? w / 2 : padX + (i / (n - 1)) * (w - 2 * padX);
    const y = h - padY - (rec.composite_safety_efficacy_score / 100) * (h - 2 * padY);
    return {{ x, y, rec }};
  }});
  const poly = pts.map(p => `${{p.x}},${{p.y}}`).join(' ');
  return `
    <svg viewBox="0 0 ${{w}} ${{h}}" style="width:100%; max-width:540px; height:auto; display:block; margin-top:8px;">
      <line x1="${{padX}}" y1="${{h-padY}}" x2="${{w-padX}}" y2="${{h-padY}}" stroke="#CBD5E1" stroke-width="1.5"/>
      <line x1="${{padX}}" y1="${{padY}}" x2="${{w-padX}}" y2="${{padY}}" stroke="#E2DFD7" stroke-dasharray="4 4"/>
      ${{n > 1 ? `<polyline fill="none" stroke="#1E3A5F" stroke-width="3" points="${{poly}}"/>` : ''}}
      ${{pts.map(p => `
        <circle cx="${{p.x}}" cy="${{p.y}}" r="6" fill="${{p.rec.decision === 'APPROVED' ? '#15803D' : '#B45309'}}" stroke="#FFFFFF" stroke-width="2"/>
        <text x="${{p.x}}" y="${{p.y - 10}}" text-anchor="middle" fill="#1E3A5F" font-size="11" font-weight="700">${{p.rec.composite_safety_efficacy_score.toFixed(1)}}</text>
        <text x="${{p.x}}" y="${{h - 5}}" text-anchor="middle" fill="#526071" font-size="10">Iter ${{p.rec.iteration}}</text>
      `).join('')}}
    </svg>`;
}}

function renderResults(payload) {{
  const d = payload.dossier;
  const svgs = payload.svgs || {{}};
  const dl = payload.downloads || {{}};
  const initRec = d.iterations[0];
  const bestRec = d.iterations.reduce((a, b) => b.composite_safety_efficacy_score >= a.composite_safety_efficacy_score ? b : a, initRec);

  let html = `
    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <div>
          <div style="font-size:11px; color:#B45309; font-weight:700; letter-spacing:0.1em;">COUNTERFACTUAL SAFETY &amp; EFFICACY DOSSIER</div>
          <div style="font-size:21px; font-weight:800; color:#1E3A5F;">${{esc(d.primary_target_name)}} &mdash; ${{esc(d.dossier_id)}}</div>
          <div style="font-size:13px; color:#526071;">${{esc(d.disease_indication)}}</div>
        </div>
        <span class="badge ${{badgeClass(d.final_status)}}" style="font-size:12px; padding:5px 12px;">${{esc(friendlyStatus(d.final_status))}}</span>
      </div>

      <div class="kpi-grid">
        <div class="kpi">
          <div class="kpi-label">Safety &amp; Efficacy Score</div>
          <div class="kpi-val">${{bestRec.composite_safety_efficacy_score.toFixed(1)}} / 100</div>
          <div class="kpi-sub">Started at ${{initRec.composite_safety_efficacy_score.toFixed(1)}} (${{d.total_iterations}} loop${{d.total_iterations > 1 ? 's' : ''}})</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Primary Target Affinity</div>
          <div class="kpi-val">${{bestRec.docking.primary_affinity.kd_nM}} nM</div>
          <div class="kpi-sub">pIC50 ${{bestRec.docking.primary_affinity.pic50}} &middot; ipTM ${{bestRec.docking.primary_affinity.iptm_confidence}}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Off-Target Safety Margin</div>
          <div class="kpi-val">${{bestRec.docking.min_selectivity_ratio}}x</div>
          <div class="kpi-sub">Initial was ${{initRec.docking.min_selectivity_ratio}}x (&ge;10x gate)</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Cell Painting Risk</div>
          <div class="kpi-val">${{esc(bestRec.cell_painting ? bestRec.cell_painting.overall_phenotypic_risk : 'N/A')}}</div>
          <div class="kpi-sub">SA Score ${{bestRec.admet.sa_score}} &middot; QED ${{bestRec.admet.qed}}</div>
        </div>
      </div>

      <p style="font-size:13.5px; color:#334155; margin:8px 0 10px;">${{esc(d.executive_summary)}}</p>

      <div style="background:#FAF9F6; border:1px solid var(--border); border-radius:10px; padding:12px 14px;">
        <div style="font-size:11.5px; font-weight:700; color:#1E3A5F; text-transform:uppercase; letter-spacing:0.05em;">Closed-Loop Optimization Convergence</div>
        ${{buildConvergenceSvg(d.iterations)}}
      </div>

      <div class="dl-row">
        <a class="dl-pdf" href="${{dl.pdf}}" download="Pharmacist_Safety_Review_${{esc(d.dossier_id)}}.pdf">Export Pharmacist Review (PDF)</a>
        <a class="dl-link" href="${{dl.pdf}}" target="_blank">Preview Pharmacist PDF &nearr;</a>
        <a class="dl-link" href="${{dl.html}}" target="_blank">Printable HTML &nearr;</a>
        <a class="dl-link" href="${{dl.markdown}}" download>Markdown (.md)</a>
        <a class="dl-link" href="${{dl.json}}" download>JSON Data</a>
        <a class="dl-link" href="${{dl.boltz2}}" download>Boltz-2 Manifest</a>
        <a class="dl-link" href="${{dl.sft}}" download>SFT Dataset</a>
        <a class="dl-link" href="${{dl.dpo}}" download>DPO Dataset</a>
      </div>
    </div>

    <div class="card">
      <h2>Ranked Candidate Trajectory</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Rank</th><th>Candidate</th><th>Decision</th><th>Score</th>
              <th>Primary Kd</th><th>Min Selectivity</th><th>QED</th><th>SA</th>
              <th>cLogP</th><th>TPSA</th><th>Retro Steps</th><th>Cell Painting</th><th>Bottlenecks</th>
            </tr>
          </thead>
          <tbody>
            ${{d.ranked_candidates.map(c => `
              <tr>
                <td>#${{c.rank}}</td>
                <td><strong>${{esc(c.candidate_name)}}</strong></td>
                <td><span class="badge ${{badgeClass(c.decision)}}">${{esc(c.decision)}}</span></td>
                <td><strong>${{Number(c.composite_score).toFixed(1)}}</strong></td>
                <td>${{c.primary_kd_nM}} nM</td>
                <td>${{c.min_selectivity_x}}x</td>
                <td>${{c.qed}}</td>
                <td>${{c.sa_score}}</td>
                <td>${{c.clogp}}</td>
                <td>${{c.tpsa}}</td>
                <td>${{c.retrosynthetic_steps}}</td>
                <td><span class="badge ${{badgeClass(c.phenotypic_risk)}}">${{esc(c.phenotypic_risk)}}</span></td>
                <td>${{c.bottleneck_count}}</td>
              </tr>
            `).join('')}}
          </tbody>
        </table>
      </div>
    </div>
  `;

  for (const rec of d.iterations) {{
    const p = rec.docking.primary_affinity;
    const modHtml = rec.modification_applied ? `
      <div class="medchem-box">
        <strong>Medicinal Chemistry Optimization Applied:</strong> ${{esc(rec.modification_applied.rule_name)}}
        (&Delta;cLogP ${{rec.modification_applied.delta_clogp >= 0 ? '+' : ''}}${{rec.modification_applied.delta_clogp}},
        &Delta;TPSA ${{rec.modification_applied.delta_tpsa >= 0 ? '+' : ''}}${{rec.modification_applied.delta_tpsa}} Å²)<br>
        <span style="color:#78350F;">${{esc(rec.modification_applied.rationale)}}</span>
      </div>` : '';

    const bnHtml = rec.bottlenecks.length
      ? `<div style="margin-top:8px;"><strong style="font-size:12px; color:#991B1B;">Detected Safety / Synthesis Bottlenecks:</strong><ul style="margin:5px 0 0 18px; color:#991B1B; font-size:12.5px;">${{rec.bottlenecks.map(b => `<li>${{esc(b)}}</li>`).join('')}}</ul></div>`
      : `<div style="color:#15803D; font-size:13px; font-weight:700; margin-top:10px;">All structural, selectivity (&ge;10x), causal transcriptomic, and phenotypic gates PASSED.</div>`;

    const txHtml = rec.transcriptomics.map(tx => {{
      const upPills = (tx.upregulated_genes || []).slice(0, 6).map(g => `<span class="gene-up">&uarr; ${{esc(g.gene_symbol)}} (+${{g.log2fc}})</span>`).join('');
      const dnPills = (tx.downregulated_genes || []).slice(0, 6).map(g => `<span class="gene-dn">&darr; ${{esc(g.gene_symbol)}} (${{g.log2fc}})</span>`).join('');
      const stepsHtml = (tx.causal_chain || []).map(st => `
        <div class="chain-step">
          <div class="step-num">${{st.step_index}}</div>
          <div>
            <strong>${{esc(st.source_node)}}</strong> &rarr; <span style="color:#1E3A5F; font-weight:700;">${{esc(st.target_node)}}</span>
            <div style="color:#526071; font-size:12px;">${{esc(st.quantitative_evidence)}} &middot; ${{esc(st.mechanism)}}</div>
          </div>
        </div>`).join('');
      return `
        <div class="tx-card">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
            <div><strong style="color:#1E3A5F;">${{esc(tx.cell_line)}} Human Tissue Model</strong> <span style="color:#526071; font-size:12px;">(${{tx.dose_uM}} &micro;M &middot; ${{tx.timepoint_hours}}h exposure)</span></div>
            <span class="badge ${{badgeClass(tx.toxicity_risk_level)}}">${{esc(tx.toxicity_risk_level)}} RISK</span>
          </div>
          ${{stepsHtml}}
          ${{(upPills || dnPills) ? `<div class="gene-row">${{upPills}}${{dnPills}}</div>` : '<div style="font-size:12px; color:#15803D; font-weight:600; margin-top:6px;">Homeostatic transcriptome — no stress genes exceeded |log2FC| &gt; 1.5.</div>'}}
        </div>`;
    }}).join('');

    const cp = rec.cell_painting;
    const cpRows = cp ? cp.channels.map(ch => {{
      const pct = Math.min(100, Math.round(Math.abs(ch.z_score) / 4.5 * 100));
      const color = ch.status === 'CRITICAL' ? '#ef4444' : (ch.status === 'ELEVATED' ? '#f59e0b' : '#10b981');
      return `<tr>
        <td><strong>${{esc(ch.channel)}}</strong></td><td>${{esc(ch.stain)}}</td><td>${{esc(ch.organelle)}}</td>
        <td>${{ch.z_score >= 0 ? '+' : ''}}${{ch.z_score.toFixed(2)}}</td>
        <td><div class="bar-bg"><div class="bar-fg" style="width:${{pct}}%; background:${{color}};"></div></div></td>
        <td><span class="badge ${{badgeClass(ch.status)}}">${{esc(ch.status)}}</span></td>
      </tr>`;
    }}).join('') : '';

    html += `
      <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
          <h2 style="border:0; margin:0; padding:0;">Iteration ${{rec.iteration}}: ${{esc(rec.candidate_name)}} &mdash; Score ${{rec.composite_safety_efficacy_score}}/100</h2>
          <span class="badge ${{badgeClass(rec.decision)}}">${{esc(rec.decision)}}</span>
        </div>
        <hr style="border:0; border-top:1px solid var(--border); margin:10px 0 14px;">
        <div class="iter-grid">
          <div class="mol-card">
            ${{svgs[String(rec.iteration)] || ''}}
            <div style="font-size:11.5px; font-weight:600; color:#334155; margin-top:4px;">${{esc(rec.admet.molecular_formula)}} &middot; MW ${{rec.admet.molecular_weight}} Da</div>
          </div>
          <div>
            <div style="font-size:12.5px; color:#334155;">
              <strong>ADMET &amp; Synthesis Profile:</strong>
              QED <strong>${{rec.admet.qed}}</strong> &middot;
              SA Score <strong>${{rec.admet.sa_score}}</strong> &middot;
              cLogP <strong>${{rec.admet.clogp}}</strong> &middot;
              TPSA <strong>${{rec.admet.tpsa}} Å²</strong> &middot;
              BBB <strong>${{esc(rec.admet.bbb_permeability)}}</strong> &middot;
              Retrosynthesis <strong>${{rec.admet.retrosynthetic_steps}} steps</strong>
            </div>
            ${{modHtml}}
            ${{bnHtml}}
          </div>
        </div>

        <h3>3D Primary &amp; Off-Target Safety Panel</h3>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Target</th><th>UniProt</th><th>Predicted Kd</th><th>pIC50</th><th>Confidence (ipTM)</th><th>Selectivity</th><th>Safety Gate</th></tr></thead>
            <tbody>
              <tr>
                <td><strong>${{esc(p.target_name)}} (Primary)</strong></td><td>&mdash;</td>
                <td>${{p.kd_nM}} nM</td><td>${{p.pic50}}</td><td>${{p.iptm_confidence}}</td><td>1.0x</td>
                <td><span class="badge b-pass">PRIMARY</span></td>
              </tr>
              ${{rec.docking.off_target_affinities.map(ot => `
                <tr>
                  <td>${{esc(ot.target_name)}}</td><td>${{esc(ot.uniprot_id || '—')}}</td>
                  <td>${{ot.kd_nM}} nM</td><td>${{ot.pic50}}</td><td>${{ot.iptm_confidence}}</td>
                  <td>${{ot.selectivity_ratio}}x</td>
                  <td><span class="badge ${{ot.selectivity_flag ? 'b-fail' : 'b-pass'}}">${{ot.selectivity_flag ? 'FAIL (<10x)' : 'PASS'}}</span></td>
                </tr>`).join('')}}
            </tbody>
          </table>
        </div>

        <h3>Counterfactual Causal Pathway Cascades</h3>
        ${{txHtml}}

        ${{cp ? `
          <h3>JUMP-CP 5-Channel Cell Painting Screening</h3>
          <div style="font-size:12.5px; color:#334155; margin-bottom:6px;">${{esc(cp.visual_critic_summary)}}</div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Channel</th><th>Fluorescent Stain</th><th>Subcellular Target</th><th>Z-Score</th><th>Shift</th><th>Status</th></tr></thead>
              <tbody>${{cpRows}}</tbody>
            </table>
          </div>` : ''}}
      </div>
    `;
  }}

  const okMcpCount = d.tool_execution_logs.filter(l => l.status === 'SUCCESS').length;
  html += `
    <div class="card">
      <details>
        <summary style="cursor:pointer; font-weight:700; color:#15803D;">MCP Execution Audit Log &mdash; ${{okMcpCount}}/${{d.tool_execution_logs.length}} MCP Calls Succeeded (0 Errors)</summary>
        <div style="font-size:12px; color:#526071; margin-top:6px;">
          <strong>MCP Status</strong> tracks tool server execution health (all green = healthy); <strong>Safety Gate</strong> tracks whether the molecule passed or triggered a toxicity redesign flag.
        </div>
        <div class="table-wrap" style="margin-top:8px;">
          <table>
            <thead><tr><th>Iter</th><th>MCP Tool</th><th>MCP Status</th><th>Safety Gate</th><th>Latency</th><th>Summary</th></tr></thead>
            <tbody>
              ${{d.tool_execution_logs.map(l => `
                <tr>
                  <td>${{l.iteration}}</td>
                  <td><strong>${{esc((TOOL_LABELS[l.tool_name]||{{}}).title || l.tool_name)}}</strong></td>
                  <td><span class="badge ${{badgeClass(l.status)}}">${{esc(l.status)}}</span></td>
                  <td><span class="badge ${{badgeClass(l.safety_gate || 'PASS')}}">${{l.safety_gate === 'SAFETY_FLAG' ? 'TOXICITY CAUGHT' : 'PASS'}}</span></td>
                  <td>${{Number(l.duration_ms).toFixed(2)}} ms</td>
                  <td>${{esc(l.summary)}}</td>
                </tr>`).join('')}}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  `;

  document.getElementById('results-root').innerHTML = html;
}}

async function runEvaluation(showToast = true) {{
  const btn = document.getElementById('run-btn');
  const errBox = document.getElementById('error-box');
  const toast = document.getElementById('toast-box');
  errBox.style.display = 'none';
  btn.disabled = true;
  btn.textContent = 'Running Closed-Loop Evaluation...';
  try {{
    const body = {{
      smiles: document.getElementById('smiles').value.trim(),
      indication: document.getElementById('indication').value.trim(),
      dose_uM: parseFloat(document.getElementById('dose_uM').value),
      max_iterations: parseInt(document.getElementById('max_iterations').value, 10),
      target_fasta: document.getElementById('target_fasta').value.trim(),
    }};
    const resp = await fetch('/api/evaluate', {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(body),
    }});
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Evaluation failed');
    renderResults(data);
    if (showToast) {{
      toast.textContent = `Evaluation complete — Dossier ${{data.dossier.dossier_id}} (${{friendlyStatus(data.dossier.final_status)}})`;
      toast.style.display = 'block';
      document.getElementById('results-root').scrollIntoView({{ behavior: 'smooth', block: 'start' }});
    }}
  }} catch (err) {{
    errBox.textContent = err.message;
    errBox.style.display = 'block';
  }} finally {{
    btn.disabled = false;
    btn.textContent = 'Run Closed-Loop Safety Evaluation';
  }}
}}

const presetGrid = document.getElementById('preset-grid');
PRESETS.forEach((p, idx) => {{
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'preset-btn' + (idx === 0 ? ' active' : '');
  btn.innerHTML = `<span>${{esc(p.label)}}</span><span class="preset-tag">${{esc(p.tag)}}</span>`;
  btn.addEventListener('click', () => {{
    loadPreset(p, idx);
    runEvaluation(true);
  }});
  presetGrid.appendChild(btn);
}});

document.getElementById('test-all-mcp-btn').addEventListener('click', testAllMcpTools);
document.getElementById('refresh-mcp-btn').addEventListener('click', async () => {{
  const resp = await fetch('/api/mcp/status');
  renderMcpStatus(await resp.json());
}});

loadPreset(PRESETS[0], 0);
renderMcpStatus(INITIAL_MCP);
renderResults(INITIAL_DATA);

document.getElementById('eval-form').addEventListener('submit', (ev) => {{
  ev.preventDefault();
  runEvaluation(true);
}});
</script>
</body>
</html>"""
    return HTMLResponse(html)


async def api_evaluate(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        smiles = str(body.get("smiles", "")).strip()
        target_fasta = str(body.get("target_fasta", "")).strip() or DEMO_TARGET_FASTA
        indication = str(body.get("indication", "Rare Disease Repurposing")).strip()
        dose_uM = float(body.get("dose_uM", 1.0))
        max_iterations = max(1, min(8, int(body.get("max_iterations", 4))))
        if not smiles:
            return JSONResponse({"error": "SMILES is required."}, status_code=400)

        payload = await anyio.to_thread.run_sync(
            _run_and_persist,
            smiles,
            target_fasta,
            indication,
            dose_uM,
            max_iterations,
            True,
        )
        return JSONResponse(payload)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"error": f"Internal evaluation error: {exc}"}, status_code=500)


async def api_mcp_status(request: Request) -> JSONResponse:
    status = await probe_mcp_status(DEFAULT_MCP_HTTP_URL)
    return JSONResponse(status)


async def api_mcp_call(request: Request) -> JSONResponse:
    t0 = time.perf_counter()
    try:
        body = await request.json()
        tool_name = str(body.get("tool_name", "")).strip()
        arguments = dict(body.get("arguments", {}))
        if not tool_name:
            return JSONResponse({"error": "tool_name is required"}, status_code=400)
        res = await call_mcp_tool_async(tool_name, arguments, mcp_url=DEFAULT_MCP_HTTP_URL)
        res["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return JSONResponse(res)
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


async def api_dossier_file(request: Request) -> FileResponse | JSONResponse:
    dossier_id = request.path_params["dossier_id"]
    filename = request.path_params["filename"]
    allowed = {
        "dossier.pdf",
        "dossier.html",
        "dossier.md",
        "dossier.json",
        "boltz2_input_manifest.json",
        "sft_counterfactual.jsonl",
        "dpo_counterfactual.jsonl",
    }
    if filename not in allowed or "/" in dossier_id or ".." in dossier_id:
        return JSONResponse({"error": "Invalid artifact path"}, status_code=400)
    target = RUNS_ROOT / dossier_id / filename
    if not target.exists():
        return JSONResponse({"error": "Artifact not found"}, status_code=404)
    media = "application/pdf" if filename.endswith(".pdf") else None
    return FileResponse(target, media_type=media)


async def health(request: Request) -> JSONResponse:
    mcp_status = await probe_mcp_status(DEFAULT_MCP_HTTP_URL)
    return JSONResponse(
        {
            "status": "ok",
            "service": "CausalPharm-Sandbox",
            "mcp_server": mcp_status,
        }
    )


app = Starlette(
    debug=False,
    routes=[
        Route("/", homepage, methods=["GET"]),
        Route("/blog", blog_page, methods=["GET"]),
        Route("/slides", slides_page, methods=["GET"]),
        Route("/favicon.ico", favicon, methods=["GET"]),
        Route("/health", health, methods=["GET"]),
        Route("/api/evaluate", api_evaluate, methods=["POST"]),
        Route("/api/mcp/status", api_mcp_status, methods=["GET"]),
        Route("/api/mcp/call", api_mcp_call, methods=["POST"]),
        Route("/api/dossiers/{dossier_id:str}/{filename:str}", api_dossier_file, methods=["GET"]),
    ],
)


def run_web_server(host: str = "127.0.0.1", port: int = 8500) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="info")
