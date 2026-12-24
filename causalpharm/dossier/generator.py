"""Generate JSON, Markdown, and Interactive HTML Counterfactual Safety & Efficacy Dossiers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from jinja2 import Template
from rdkit import Chem
from rdkit.Chem.Draw import rdMolDraw2D

from causalpharm.dossier.pdf_exporter import render_pdf_dossier
from causalpharm.schemas import CounterfactualDossier


def _smiles_to_svg(smiles: str, width: int = 300, height: int = 190) -> str:
    """Render a publication-style 2D chemical structure SVG via RDKit."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return "<svg></svg>"
    drawer = rdMolDraw2D.MolDraw2DSVG(width, height)
    opts = drawer.drawOptions()
    opts.addStereoAnnotation = True
    opts.bondLineWidth = 1.6
    drawer.DrawMolecule(mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


def render_markdown_dossier(dossier: CounterfactualDossier) -> str:
    """Render the complete Counterfactual Safety & Efficacy Dossier in Markdown."""
    lines = [
        f"# Counterfactual Safety & Efficacy Dossier — `{dossier.dossier_id}`",
        "",
        f"- **Platform:** {dossier.project_name}",
        f"- **Generated (UTC):** {dossier.created_at}",
        f"- **Disease Indication:** {dossier.disease_indication}",
        f"- **Primary Target:** `{dossier.primary_target_name}`",
        f"- **Final Convergence Status:** **{dossier.final_status}**",
        f"- **Initial SMILES:** `{dossier.initial_smiles}`",
        f"- **Final Recommended SMILES:** `{dossier.final_recommended_smiles or 'NONE (All Rejected)'}`",
        "",
        "## 1. Executive Summary",
        "",
        dossier.executive_summary,
        "",
        "## 2. Ranked Candidate Comparison Matrix",
        "",
        "| Rank | Candidate | Iter | Decision | Score | Primary Kd (nM) | Min Selectivity | QED | SA Score | cLogP | TPSA | Retro Steps | Cell Painting | Bottlenecks |",
        "|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for c in dossier.ranked_candidates:
        lines.append(
            f"| {c['rank']} | `{c['candidate_name']}` | {c['iteration']} | **{c['decision']}** | "
            f"{c['composite_score']:.1f} | {c['primary_kd_nM']} | {c['min_selectivity_x']}x | "
            f"{c['qed']} | {c['sa_score']} | {c['clogp']} | {c['tpsa']} | "
            f"{c['retrosynthetic_steps']} | {c['phenotypic_risk']} | {c['bottleneck_count']} |"
        )

    lines.append("")
    lines.append("## 3. Closed-Loop Iteration Traces")
    lines.append("")

    for rec in dossier.iterations:
        lines.append(f"### Iteration {rec.iteration}: `{rec.candidate_name}` — **{rec.decision}** (Score: {rec.composite_safety_efficacy_score}/100)")
        lines.append(f"- **Canonical SMILES:** `{rec.smiles}`")
        lines.append(
            f"- **ADMET & Synthesis:** Formula `{rec.admet.molecular_formula}`, MW `{rec.admet.molecular_weight}`, "
            f"cLogP `{rec.admet.clogp}`, TPSA `{rec.admet.tpsa} A^2`, QED `{rec.admet.qed}`, "
            f"SA Score `{rec.admet.sa_score}` (`{'PASS' if rec.admet.passes_sa_gate else 'FAIL >4.5'}`), "
            f"BBB `{rec.admet.bbb_permeability}` (logBB `{rec.admet.bbb_logbb_est}`, CNS MPO `{rec.admet.cns_mpo_score}`), "
            f"Retrosynthesis `{rec.admet.retrosynthetic_steps}` steps."
        )
        if rec.modification_applied:
            m = rec.modification_applied
            lines.append(
                f"- **Medicinal Chemistry Modification Applied:** *{m.rule_name}* "
                f"(Target bottleneck: `{m.target_bottleneck}`; ΔcLogP `{m.delta_clogp:+.2f}`, "
                f"ΔTPSA `{m.delta_tpsa:+.1f}`, ΔSA `{m.delta_sa_score:+.2f}`)"
            )
            lines.append(f"  - *Rationale:* {m.rationale}")
        if rec.bottlenecks:
            lines.append("- **Detected Safety / Synthesis Bottlenecks:**")
            for b in rec.bottlenecks:
                lines.append(f"  - ⚠️ {b}")
        else:
            lines.append("- **Detected Safety / Synthesis Bottlenecks:** None — all structural, causal, and phenotypic gates PASSED.")

        lines.append("")
        lines.append("#### 3D Primary & Off-Target Binding Affinity Matrix (Boltz-2 / Chai-1 Layer)")
        lines.append("| Target | UniProt | Predicted Kd (nM) | pIC50 | ipTM | Selectivity vs Primary | Gate (>=10x) |")
        lines.append("|---|---|---:|---:|---:|---:|---|")
        p = rec.docking.primary_affinity
        lines.append(f"| **{p.target_name} (Primary)** | — | {p.kd_nM} | {p.pic50} | {p.iptm_confidence} | 1.0x | PRIMARY |")
        for ot in rec.docking.off_target_affinities:
            gate = "FAIL (<10x)" if ot.selectivity_flag else "PASS"
            lines.append(
                f"| {ot.target_name} | {ot.uniprot_id or '—'} | {ot.kd_nM} | {ot.pic50} | "
                f"{ot.iptm_confidence} | {ot.selectivity_ratio}x | {gate} |"
            )

        lines.append("")
        lines.append("#### Counterfactual Transcriptome Perturbation Traces")
        for tx in rec.transcriptomics:
            lines.append(f"**Cell Context:** `{tx.cell_line}` | Dose `{tx.dose_uM} uM` | Timepoint `{tx.timepoint_hours}h` | Risk: **{tx.toxicity_risk_level.value}**")
            lines.append("```text")
            lines.append(tx.formatted_sft_response)
            lines.append("```")

        if rec.cell_painting:
            cp = rec.cell_painting
            lines.append("#### JUMP-CP 5-Channel Cell Painting Phenotypic Critic")
            lines.append(f"> {cp.visual_critic_summary}")
            lines.append("")
            lines.append("| Channel | Stain | Organelle | Morphology Z-Score | Status |")
            lines.append("|---|---|---|---:|---|")
            for ch in cp.channels:
                lines.append(f"| {ch.channel} | {ch.stain} | {ch.organelle} | {ch.z_score:+.2f} | {ch.status} |")
            lines.append("")

        lines.append("#### Retrosynthetic Feasibility Trace")
        for step_line in rec.admet.retrosynthetic_route:
            lines.append(f"- {step_line}")
        lines.append("")

    lines.append("## 4. Full MCP Tool Execution Audit Log")
    lines.append("")
    lines.append("| Iter | Timestamp (UTC) | MCP Tool | MCP Status | Safety Gate | Latency (ms) | Execution Summary |")
    lines.append("|---:|---|---|---|---|---:|---|")
    for log in dossier.tool_execution_logs:
        lines.append(
            f"| {log.iteration} | `{log.timestamp[:19]}Z` | `{log.tool_name}` | {log.status} | {log.safety_gate} | "
            f"{log.duration_ms:.2f} | {log.summary} |"
        )
    lines.append("")
    return "\n".join(lines)


_HTML_TEMPLATE = Template(
    """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CausalPharm Dossier — {{ dossier.dossier_id }}</title>
<style>
  :root {
    --bg: #FAF9F6; --card: #FFFFFF; --border: #E2DFD7;
    --text: #0F2744; --muted: #526071; --accent: #1E3A5F;
    --pass: #15803D; --warn: #B45309; --fail: #B91C1C;
  }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Inter', sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 32px; line-height: 1.55; }
  .container { max-width: 1200px; margin: 0 auto; }
  .header { background: linear-gradient(135deg, #1E3A5F 0%, #142842 100%); color: #FFFFFF; border: 1px solid #142842; border-radius: 14px; padding: 28px; margin-bottom: 24px; }
  .badge { display: inline-block; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; letter-spacing: 0.04em; }
  .badge-pass { background: #DCFCE7; color: #166534; border: 1px solid #86EFAC; }
  .badge-warn { background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }
  .badge-fail { background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 22px; margin-bottom: 20px; }
  h1, h2, h3 { margin-top: 0; }
  h1 { color: #FFFFFF; font-size: 26px; }
  h2 { color: var(--accent); font-size: 18px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }
  table { width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 13px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }
  th { color: #1E3A5F; background: #F4F2EC; font-weight: 700; text-transform: uppercase; font-size: 11px; }
  .grid-2 { display: grid; grid-template-columns: 320px 1fr; gap: 20px; align-items: start; }
  .mol-box { background: #FFFFFF; border: 1px solid var(--border); border-radius: 10px; padding: 10px; text-align: center; color: #0F2744; }
  code { background: #F4F2EC; color: #1E3A5F; padding: 2px 6px; border-radius: 4px; font-size: 12px; word-break: break-all; }
  pre { background: #FAF9F6; border: 1px solid var(--border); border-radius: 8px; padding: 14px; overflow-x: auto; font-size: 12px; color: #334155; white-space: pre-wrap; }
  .bar-wrap { background: #E2E8F0; height: 10px; border-radius: 99px; overflow: hidden; width: 140px; }
  .bar-fill { height: 100%; border-radius: 99px; }
  .footer { background: #1E3A5F; color: #E2E8F0; border-radius: 12px; padding: 16px 22px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; font-size: 13px; }
  .footer a { color: #FDE68A; font-weight: 700; text-decoration: none; }
  @media (max-width: 820px) { .grid-2 { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
      <div>
        <div style="color:#FDE68A; font-size:12px; font-weight:700; letter-spacing:0.12em;">CAUSALPHARM-SANDBOX BY AETHERMED // COUNTERFACTUAL SAFETY &amp; EFFICACY DOSSIER</div>
        <h1 style="margin:6px 0 4px;">{{ dossier.dossier_id }} — {{ dossier.primary_target_name }}</h1>
        <div style="color:#9ca3af; font-size:14px;">{{ dossier.disease_indication }} &middot; {{ dossier.total_iterations }} Closed-Loop Iteration(s) &middot; {{ dossier.created_at[:19] }} UTC</div>
      </div>
      <span class="badge {% if dossier.final_status == 'CONVERGED_SAFE_CANDIDATE' %}badge-pass{% elif dossier.final_status == 'PARTIALLY_IMPROVED' %}badge-warn{% else %}badge-fail{% endif %}">
        {{ dossier.final_status }}
      </span>
    </div>
    <p style="margin-top:16px; color:#d1d5db;">{{ dossier.executive_summary }}</p>
  </div>

  <div class="card">
    <h2>Ranked Candidate Comparison Matrix</h2>
    <table>
      <thead>
        <tr>
          <th>Rank</th><th>Candidate</th><th>Decision</th><th>Score</th>
          <th>Primary Kd</th><th>Min Selectivity</th><th>QED</th><th>SA</th>
          <th>cLogP</th><th>TPSA</th><th>Retro Steps</th><th>Cell Painting</th>
        </tr>
      </thead>
      <tbody>
        {% for c in dossier.ranked_candidates %}
        <tr>
          <td>#{{ c.rank }}</td>
          <td><strong>{{ c.candidate_name }}</strong></td>
          <td><span class="badge {% if c.decision == 'APPROVED' %}badge-pass{% elif c.decision == 'REDESIGN' %}badge-warn{% else %}badge-fail{% endif %}">{{ c.decision }}</span></td>
          <td><strong>{{ "%.1f"|format(c.composite_score) }}</strong></td>
          <td>{{ c.primary_kd_nM }} nM</td>
          <td>{{ c.min_selectivity_x }}x</td>
          <td>{{ c.qed }}</td>
          <td>{{ c.sa_score }}</td>
          <td>{{ c.clogp }}</td>
          <td>{{ c.tpsa }}</td>
          <td>{{ c.retrosynthetic_steps }}</td>
          <td>{{ c.phenotypic_risk }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>

  {% for rec in dossier.iterations %}
  <div class="card">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
      <h2>Iteration {{ rec.iteration }}: {{ rec.candidate_name }} (Composite Score: {{ rec.composite_safety_efficacy_score }}/100)</h2>
      <span class="badge {% if rec.decision == 'APPROVED' %}badge-pass{% elif rec.decision == 'REDESIGN' %}badge-warn{% else %}badge-fail{% endif %}">{{ rec.decision }}</span>
    </div>
    <div class="grid-2">
      <div class="mol-box">
        {{ svgs[rec.iteration]|safe }}
        <div style="font-size:11px; color:#4b5563; margin-top:4px;">{{ rec.admet.molecular_formula }} &middot; MW {{ rec.admet.molecular_weight }}</div>
      </div>
      <div>
        <div style="margin-bottom:8px;"><strong>SMILES:</strong> <code>{{ rec.smiles }}</code></div>
        {% if rec.modification_applied %}
        <div style="margin-bottom:10px; padding:10px; background:#FFFBEB; border:1px solid #FDE68A; border-left:3px solid #B45309; border-radius:6px; font-size:13px; color:#451A03;">
          <strong>MedChem Redesign Applied:</strong> {{ rec.modification_applied.rule_name }}
          (ΔcLogP {{ "%+.2f"|format(rec.modification_applied.delta_clogp) }}, ΔTPSA {{ "%+.1f"|format(rec.modification_applied.delta_tpsa) }})<br>
          <span style="color:#78350F;">{{ rec.modification_applied.rationale }}</span>
        </div>
        {% endif %}
        <div style="font-size:13px; color:#334155; margin-bottom:10px;">
          <strong>ADMET:</strong> QED {{ rec.admet.qed }} &middot; SA {{ rec.admet.sa_score }} &middot; cLogP {{ rec.admet.clogp }} &middot;
          TPSA {{ rec.admet.tpsa }} Å² &middot; BBB {{ rec.admet.bbb_permeability }} (CNS MPO {{ rec.admet.cns_mpo_score }}) &middot;
          Retrosynthesis {{ rec.admet.retrosynthetic_steps }} steps
        </div>
        {% if rec.bottlenecks %}
        <div style="font-size:13px; color:#991B1B;">
          <strong>Bottlenecks:</strong>
          <ul style="margin:6px 0 0 18px;">
            {% for b in rec.bottlenecks %}<li>{{ b }}</li>{% endfor %}
          </ul>
        </div>
        {% else %}
        <div style="color:#15803D; font-size:13px; font-weight:600;">✓ All structural, selectivity (&ge;10x), causal transcriptomic, and phenotypic safety gates passed.</div>
        {% endif %}
      </div>
    </div>

    <h3 style="margin-top:18px; font-size:14px; color:#B45309;">3D Binding Affinity &amp; Off-Target Selectivity Matrix</h3>
    <table>
      <thead><tr><th>Target</th><th>UniProt</th><th>Kd (nM)</th><th>pIC50</th><th>ipTM</th><th>Selectivity</th><th>Gate</th></tr></thead>
      <tbody>
        <tr>
          <td><strong>{{ rec.docking.primary_affinity.target_name }} (Primary)</strong></td>
          <td>—</td><td>{{ rec.docking.primary_affinity.kd_nM }}</td>
          <td>{{ rec.docking.primary_affinity.pic50 }}</td><td>{{ rec.docking.primary_affinity.iptm_confidence }}</td>
          <td>1.0x</td><td><span class="badge badge-pass">PRIMARY</span></td>
        </tr>
        {% for ot in rec.docking.off_target_affinities %}
        <tr>
          <td>{{ ot.target_name }}</td><td>{{ ot.uniprot_id or '—' }}</td>
          <td>{{ ot.kd_nM }}</td><td>{{ ot.pic50 }}</td><td>{{ ot.iptm_confidence }}</td>
          <td>{{ ot.selectivity_ratio }}x</td>
          <td><span class="badge {% if ot.selectivity_flag %}badge-fail{% else %}badge-pass{% endif %}">{% if ot.selectivity_flag %}FAIL (&lt;10x){% else %}PASS{% endif %}</span></td>
        </tr>
        {% endfor %}
      </tbody>
    </table>

    <h3 style="margin-top:18px; font-size:14px; color:#B45309;">Counterfactual Transcriptome Perturbations</h3>
    {% for tx in rec.transcriptomics %}
    <div style="margin-bottom:10px;">
      <div style="font-size:13px; margin-bottom:4px;">
        <strong>{{ tx.cell_line }}</strong> ({{ tx.dose_uM }} µM, {{ tx.timepoint_hours }}h) —
        <span class="badge {% if tx.toxicity_risk_level.value == 'LOW' %}badge-pass{% elif tx.toxicity_risk_level.value == 'MODERATE' %}badge-warn{% else %}badge-fail{% endif %}">{{ tx.toxicity_risk_level.value }}</span>
      </div>
      <pre>{{ tx.formatted_sft_response }}</pre>
    </div>
    {% endfor %}

    {% if rec.cell_painting %}
    <h3 style="margin-top:18px; font-size:14px; color:#B45309;">JUMP-CP 5-Channel Cell Painting Visual Critic</h3>
    <div style="font-size:13px; color:#334155; margin-bottom:8px;">{{ rec.cell_painting.visual_critic_summary }}</div>
    <table>
      <thead><tr><th>Channel</th><th>Stain</th><th>Organelle</th><th>Z-Score</th><th>Magnitude</th><th>Status</th></tr></thead>
      <tbody>
        {% for ch in rec.cell_painting.channels %}
        {% set pct = [100, (ch.z_score|abs / 4.5 * 100)|int]|min %}
        <tr>
          <td><strong>{{ ch.channel }}</strong></td><td>{{ ch.stain }}</td><td>{{ ch.organelle }}</td>
          <td>{{ "%+.2f"|format(ch.z_score) }}</td>
          <td><div class="bar-wrap"><div class="bar-fill" style="width:{{ pct }}%; background:{% if ch.status == 'CRITICAL' %}#ef4444{% elif ch.status == 'ELEVATED' %}#f59e0b{% else %}#10b981{% endif %};"></div></div></td>
          <td><span class="badge {% if ch.status == 'NORMAL' %}badge-pass{% elif ch.status == 'ELEVATED' %}badge-warn{% else %}badge-fail{% endif %}">{{ ch.status }}</span></td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
    {% endif %}
  </div>
  {% endfor %}

  <div class="card">
    <h2>MCP Tool Execution Audit Log</h2>
    <table>
      <thead><tr><th>Iter</th><th>Timestamp</th><th>Tool</th><th>MCP Status</th><th>Safety Gate</th><th>Latency</th><th>Summary</th></tr></thead>
      <tbody>
        {% for log in dossier.tool_execution_logs %}
        <tr>
          <td>{{ log.iteration }}</td>
          <td><code>{{ log.timestamp[:19] }}Z</code></td>
          <td><code>{{ log.tool_name }}</code></td>
          <td><span class="badge {% if log.status == 'SUCCESS' %}badge-pass{% else %}badge-fail{% endif %}">{{ log.status }}</span></td>
          <td><span class="badge {% if log.safety_gate == 'PASS' %}badge-pass{% else %}badge-warn{% endif %}">{{ log.safety_gate }}</span></td>
          <td>{{ "%.2f"|format(log.duration_ms) }} ms</td>
          <td>{{ log.summary }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
  <div class="footer">
    <div><strong>Developed by AetherMed</strong> &middot; CausalPharm-Sandbox Preclinical Safety Intelligence</div>
    <div><a href="https://www.linkedin.com/company/aethermedai/" target="_blank" rel="noopener noreferrer">LinkedIn: linkedin.com/company/aethermedai &nearr;</a></div>
  </div>
</div>
</body>
</html>
"""
)


def render_html_dossier(dossier: CounterfactualDossier) -> str:
    """Render an interactive, self-contained HTML dossier with RDKit 2D SVG structures."""
    svgs = {rec.iteration: _smiles_to_svg(rec.smiles) for rec in dossier.iterations}
    return _HTML_TEMPLATE.render(dossier=dossier, svgs=svgs)


def save_dossier_bundle(dossier: CounterfactualDossier, output_dir: str | Path) -> Dict[str, Path]:
    """Write dossier.pdf, dossier.json, dossier.md, dossier.html, and boltz2_input_manifest.json."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    json_path = out / "dossier.json"
    md_path = out / "dossier.md"
    html_path = out / "dossier.html"
    pdf_path = out / "dossier.pdf"
    boltz_path = out / "boltz2_input_manifest.json"

    json_path.write_text(dossier.model_dump_json(indent=2), encoding="utf-8")
    md_path.write_text(render_markdown_dossier(dossier), encoding="utf-8")
    html_path.write_text(render_html_dossier(dossier), encoding="utf-8")
    render_pdf_dossier(dossier, pdf_path)

    # Export Boltz-2 GPU input manifest for the best candidate
    best_iter = max(dossier.iterations, key=lambda r: r.composite_safety_efficacy_score)
    boltz_path.write_text(
        json.dumps(best_iter.docking.boltz2_input_manifest, indent=2),
        encoding="utf-8",
    )

    return {
        "pdf": pdf_path,
        "json": json_path,
        "markdown": md_path,
        "html": html_path,
        "boltz2_manifest": boltz_path,
    }
