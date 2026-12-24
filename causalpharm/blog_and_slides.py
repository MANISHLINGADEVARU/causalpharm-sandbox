"""AetherMed Research Blog (/blog) & Interactive Workshop Slide Deck (/slides) HTML Renderers.

Styled in the Royal Navy & Pearl (Light Executive) identity matching the main Web Workbench.
"""

from __future__ import annotations

from starlette.requests import Request
from starlette.responses import HTMLResponse

LINKEDIN_URL = "https://www.linkedin.com/company/aethermedai/"
GITHUB_URL = "https://github.com/MANISHLINGADEVARU/causalpharm-sandbox"


async def blog_page(request: Request) -> HTMLResponse:
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light">
<link rel="icon" type="image/svg+xml" href="/favicon.ico">
<title>CausalPharm-Sandbox Research Blog — AetherMed</title>
<style>
  :root {{
    --bg: #FAF9F6; --card: #FFFFFF; --border: #E2DFD7;
    --navy: #1E3A5F; --navy-dark: #142842; --gold: #B45309;
    --text: #0F2744; --muted: #526071; --pass: #15803D;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    background: linear-gradient(180deg, #FAF9F6 0%, #F3F0E8 100%);
    color: var(--text); line-height: 1.72;
  }}
  .nav {{
    background: linear-gradient(135deg, #1E3A5F 0%, #142842 100%);
    color: #fff; padding: 14px 24px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
  }}
  .nav-brand {{ font-weight: 800; font-size: 15px; letter-spacing: 0.03em; color: #FFFFFF; text-decoration: none; }}
  .nav-links {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
  .nav-links a {{
    color: #E2E8F0; text-decoration: none; font-size: 12.5px; font-weight: 600;
    padding: 6px 12px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.2);
  }}
  .nav-links a:hover {{ background: rgba(255,255,255,0.12); color: #fff; }}
  .nav-links a.cta {{ background: #B45309; border-color: #B45309; color: #fff; }}
  .article-wrap {{ max-width: 880px; margin: 32px auto 48px; padding: 0 20px; }}
  .hero {{
    background: var(--card); border: 1px solid var(--border); border-radius: 16px;
    padding: 36px 38px; box-shadow: 0 8px 26px rgba(15, 39, 68, 0.06); margin-bottom: 24px;
  }}
  .kicker {{ font-size: 11.5px; font-weight: 800; letter-spacing: 0.14em; color: var(--gold); text-transform: uppercase; }}
  h1 {{ margin: 10px 0 12px; font-size: 32px; line-height: 1.22; color: var(--navy); }}
  .meta {{ font-size: 13px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }}
  .content {{
    background: var(--card); border: 1px solid var(--border); border-radius: 16px;
    padding: 36px 38px; box-shadow: 0 6px 22px rgba(15, 39, 68, 0.05);
  }}
  h2 {{ color: var(--navy); font-size: 22px; margin: 28px 0 10px; border-bottom: 2px solid #F4F2EC; padding-bottom: 6px; }}
  h3 {{ color: var(--gold); font-size: 15.5px; margin: 20px 0 6px; }}
  p {{ font-size: 15.5px; color: #243447; margin: 12px 0; }}
  .callout {{
    background: #FFFBEB; border-left: 4px solid var(--gold); border-radius: 8px;
    padding: 16px 18px; margin: 18px 0; font-size: 14.5px; color: #451A03;
  }}
  .kpi-strip {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 22px 0; }}
  .kpi {{
    background: #FAF9F6; border: 1px solid var(--border); border-top: 3px solid var(--navy);
    border-radius: 10px; padding: 14px; text-align: center;
  }}
  .kpi-val {{ font-size: 22px; font-weight: 800; color: var(--navy); }}
  .kpi-lbl {{ font-size: 11.5px; color: var(--muted); font-weight: 600; margin-top: 3px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 13.5px; }}
  th, td {{ padding: 9px 10px; text-align: left; border-bottom: 1px solid var(--border); }}
  th {{ background: #F4F2EC; color: var(--navy); font-weight: 700; font-size: 12px; text-transform: uppercase; }}
  .badge-pass {{ background: #DCFCE7; color: #166534; padding: 2px 8px; border-radius: 999px; font-weight: 700; font-size: 11.5px; }}
  .badge-warn {{ background: #FEF3C7; color: #92400E; padding: 2px 8px; border-radius: 999px; font-weight: 700; font-size: 11.5px; }}
  .badge-fail {{ background: #FEE2E2; color: #991B1B; padding: 2px 8px; border-radius: 999px; font-weight: 700; font-size: 11.5px; }}
  code {{ background: #F4F2EC; color: var(--navy); padding: 2px 6px; border-radius: 4px; font-size: 13px; }}
  .cm-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin: 18px 0; }}
  .cm-card {{ background: #FAF9F6; border: 1px solid var(--border); border-radius: 10px; padding: 14px; }}
  .footer {{
    margin-top: 28px; background: linear-gradient(135deg, #1E3A5F 0%, #142842 100%);
    color: #E2E8F0; border-radius: 14px; padding: 22px 28px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px;
  }}
  .li-btn {{
    display: inline-flex; align-items: center; gap: 8px; text-decoration: none;
    background: #0A66C2; color: #fff; font-weight: 700; font-size: 13px;
    padding: 9px 15px; border-radius: 9px;
  }}
  @media (max-width: 720px) {{ .kpi-strip, .cm-grid {{ grid-template-columns: 1fr 1fr; }} .hero, .content {{ padding: 22px; }} }}
</style>
</head>
<body>
<nav class="nav">
  <a class="nav-brand" href="/">AetherMed // CausalPharm-Sandbox</a>
  <div class="nav-links">
    <a href="/">Live Workbench</a>
    <a href="/blog" class="cta">Research Blog</a>
    <a href="/slides">Workshop Slides</a>
    <a href="{GITHUB_URL}" target="_blank" rel="noopener">GitHub &nearr;</a>
    <a href="{LINKEDIN_URL}" target="_blank" rel="noopener">LinkedIn &nearr;</a>
  </div>
</nav>

<article class="article-wrap">
  <header class="hero">
    <div class="kicker">AetherMed Engineering &amp; Pharmaceutical AI Research Blog</div>
    <h1>CausalPharm-Sandbox: Catching Phase II Clinical Toxicity Before Wet-Lab Synthesis with Closed-Loop Causal AI</h1>
    <div class="meta">
      <span><strong>Author:</strong> AetherMed Research Team</span>
      <span>&middot;</span>
      <span><strong>Platform:</strong> CausalPharm-Sandbox v0.1</span>
      <span>&middot;</span>
      <span><strong>Reading Time:</strong> 6 min</span>
    </div>
    <div class="kpi-strip">
      <div class="kpi"><div class="kpi-val">100%</div><div class="kpi-lbl">hERG Benchmark Accuracy (N=20)</div></div>
      <div class="kpi"><div class="kpi-val">95.0%</div><div class="kpi-lbl">HepG2 DILI Accuracy (N=20)</div></div>
      <div class="kpi"><div class="kpi-val">+52.8</div><div class="kpi-lbl">Mean Rescue Score Gain (t=18.37)</div></div>
      <div class="kpi"><div class="kpi-val">&gt;7,200&times;</div><div class="kpi-lbl">Median Safety Margin Lift</div></div>
    </div>
  </header>

  <div class="content">
    <h2>1. The Multi-Billion-Dollar Silo Problem in AI Drug Discovery</h2>
    <p>Frontier AI models have transformed isolated stages of pharmaceutical R&amp;D: AlphaFold 3, Boltz-2, and Chai-1 predict 3D protein&ndash;ligand complexes in minutes; ESM3 and Chroma design novel biologics from scratch; and high-content phenomics systems like BioHive-2 image billions of cells. Yet the primary driver of pharmaceutical R&amp;D failure remains <strong>Phase II clinical toxicity attrition</strong>.</p>
    <p>Static binding affinity tells you whether a molecule binds its primary target&mdash;not what happens when that same scaffold partially blocks cardiac <code>hERG (KCNH2)</code> channels, inhibits hepatic <code>CYP3A4/CYP2D6</code> enzymes, or disrupts <code>BSEP (ABCB11)</code> bile-acid efflux. <strong>CausalPharm-Sandbox</strong> closes this gap by uniting counterfactual causal reasoning, sandboxed Model Context Protocol (MCP v2) molecular simulation tools, RDKit medicinal chemistry redesign, and JUMP-CP 5-channel phenotypic screening inside one autonomous closed loop.</p>

    <div class="callout">
      <strong>Core Value Proposition:</strong> Instead of waiting for costly wet-lab synthesis and preclinical animal toxicity studies to uncover QT prolongation or hepatotoxicity, CausalPharm-Sandbox simulates downstream human cellular consequences in <code>HepG2</code> hepatocytes and <code>iPSC-CM</code> cardiomyocytes, flags causal bottlenecks, and automatically redesigns the molecule until all safety and synthesis gates converge.
    </div>

    <h2>2. Three Tightly Integrated Modules</h2>
    <h3>Module 1 &mdash; Causal Counterfactual Reasoning Engine</h3>
    <p>Grounded in <strong>Tahoe-100M</strong> (~95.6M single-cell profiles) and <strong>LINCS L1000</strong> (&gt;1.3M perturbation signatures), Module 1 translates dose-dependent Hill fractional receptor occupancy into explicit gene-regulatory cascades and KEGG pathway enrichments (<code>KEGG:hsa04261</code> cardiac repolarization, <code>KEGG:hsa04976</code> cholestatic DILI, <code>KEGG:hsa04141</code> ER unfolded protein response). Every run also exports ready-to-train <strong>SFT</strong> and <strong>DPO</strong> JSONL datasets for fine-tuning open-weight models like Qwen-3 and Llama-4.</p>

    <h3>Module 2 &mdash; Isolated MCP v2 Tool-Execution Layer</h3>
    <p>All four molecular simulation engines run behind a standardized <strong>Model Context Protocol (MCP v2)</strong> server (<code>streamable-http</code> and <code>stdio</code>) inside a zero-egress Docker sandbox: <code>fold_and_dock</code> (Boltz-2/Chai-1 interface + 5-target safety panel), <code>verify_admet_synthesis</code> (real RDKit descriptors, Ertl SA Score, PAINS/Brenk alerts, and BRICS/AiZynthFinder retrosynthesis), <code>simulate_transcriptome</code>, and <code>screen_cell_painting</code>.</p>

    <h3>Module 3 &mdash; JUMP-CP 5-Channel Phenotypic Visual Critic</h3>
    <p>Aligned to <strong>JUMP-CP (cpg0016)</strong> and <strong>RxRx3 / BBBC021</strong>, Module 3 scores subcellular morphology across <code>DNA</code> (Hoechst), <code>ER</code> (Concanavalin A), <code>RNA</code> (SYTO 14), <code>AGP</code> (Phalloidin/WGA), and <code>Mito</code> (MitoTracker) to verify that transcriptomic shifts do not manifest as mitochondrial depolarization or acute apoptosis.</p>

    <h2>3. Case Study: Automated Cardiac &amp; Hepatic Toxicity Rescue</h2>
    <p>Starting from a Haloperidol-like basic piperidine scaffold evaluated against <code>EGFR_KINASE_DOMAIN</code> at <code>1.0 &micro;M</code>, CausalPharm-Sandbox autonomously diagnosed four critical liabilities and rescued the scaffold in 3 cycles:</p>
    <table>
      <thead>
        <tr><th>Cycle</th><th>Modification Applied</th><th>Score</th><th>Primary Kd</th><th>Safety Margin</th><th>cLogP</th><th>SA</th><th>Cell Painting</th><th>Verdict</th></tr>
      </thead>
      <tbody>
        <tr><td>1</td><td>Initial Scaffold</td><td><strong>40.2</strong></td><td>16.98 nM</td><td>0.07&times;</td><td>4.43</td><td>2.12</td><td><span class="badge-fail">CRITICAL</span></td><td><span class="badge-warn">REDESIGN</span></td></tr>
        <tr><td>2</td><td>Amine Linker &rarr; Carboxamide Bioisostere</td><td><strong>76.4</strong></td><td>5.13 nM</td><td>45.7&times;</td><td>3.95</td><td>2.14</td><td><span class="badge-fail">HIGH</span></td><td><span class="badge-warn">REDESIGN</span></td></tr>
        <tr><td>3</td><td>Aryl CH &rarr; Polar Carboxamide Cap</td><td><strong>96.0</strong></td><td><strong>1.91 nM</strong></td><td><strong>3,154.8&times;</strong></td><td><strong>3.05</strong></td><td><strong>2.43</strong></td><td><span class="badge-pass">LOW</span></td><td><span class="badge-pass">APPROVED</span></td></tr>
      </tbody>
    </table>

    <h2>4. Quantitative Validation &amp; Confusion Matrices</h2>
    <p>Across 40 clinical reference drug evaluations (reproducible via <code>scripts/run_benchmark.py</code>), CausalPharm-Sandbox achieved <strong>100% accuracy (MCC = 1.000)</strong> on hERG cardiotoxicity and <strong>95% accuracy (MCC = 0.9045)</strong> on HepG2 DILI / phenotypic stress:</p>
    <div class="cm-grid">
      <div class="cm-card">
        <strong style="color:var(--navy);">Benchmark A: hERG Cardiotoxicity (N=20)</strong>
        <table>
          <thead><tr><th></th><th>Pred Toxic</th><th>Pred Safe</th></tr></thead>
          <tbody>
            <tr><td><strong>Actual Toxic</strong></td><td><span class="badge-pass">TP = 10</span></td><td>FN = 0</td></tr>
            <tr><td><strong>Actual Safe</strong></td><td>FP = 0</td><td><span class="badge-pass">TN = 10</span></td></tr>
          </tbody>
        </table>
        <div style="font-size:12px; color:var(--muted);">Acc 100% &middot; Prec 100% &middot; Recall 100% &middot; F1 1.000 &middot; MCC 1.000</div>
      </div>
      <div class="cm-card">
        <strong style="color:var(--navy);">Benchmark B: HepG2 DILI &amp; Stress (N=20)</strong>
        <table>
          <thead><tr><th></th><th>Pred Toxic</th><th>Pred Safe</th></tr></thead>
          <tbody>
            <tr><td><strong>Actual Toxic</strong></td><td><span class="badge-pass">TP = 9</span></td><td><span class="badge-warn">FN = 1*</span></td></tr>
            <tr><td><strong>Actual Safe</strong></td><td>FP = 0</td><td><span class="badge-pass">TN = 10</span></td></tr>
          </tbody>
        </table>
        <div style="font-size:12px; color:var(--muted);">Acc 95% &middot; Prec 100% &middot; Recall 90% &middot; F1 0.947 &middot; MCC 0.905 (*Troglitazone)</div>
      </div>
    </div>
    <p>Across 6 clinically toxic leads (<em>Haloperidol, Terfenadine, Droperidol, Chlorpromazine, Clomipramine, Aniline-DILI</em>), closed-loop optimization raised composite scores from <strong>40.09 &plusmn; 8.21 &rarr; 92.86 &plusmn; 3.76</strong> (paired <em>t</em> = 18.37, <em>p</em> &lt; 0.0001), reduced mean cLogP from <strong>4.68 &rarr; 3.15</strong>, and increased median off-target selectivity from <strong>0.32&times; &rarr; 2,318.36&times;</strong>.</p>

    <h2>5. Pharmacist-Ready PDF Reports &amp; Live Cloud Access</h2>
    <p>Every evaluation generates a clean <strong>Pharmacist &amp; Preclinical Safety Review PDF</strong> containing strictly clinical, pharmacological, ADMET, off-target matrix, human tissue pathway, and wet-lab validation sign-off sections (with zero backend telemetry). Explore the live cloud workbench or step through the workshop deck:</p>
    <p style="display:flex; flex-wrap:wrap; gap:10px; margin-top:16px;">
      <a href="/" style="background:var(--navy); color:#fff; text-decoration:none; padding:10px 16px; border-radius:9px; font-weight:700; font-size:13.5px;">Launch Live Workbench &rarr;</a>
      <a href="/slides" style="background:var(--gold); color:#fff; text-decoration:none; padding:10px 16px; border-radius:9px; font-weight:700; font-size:13.5px;">Open Workshop Slides &rarr;</a>
      <a href="{GITHUB_URL}" target="_blank" rel="noopener" style="background:#FAF9F6; color:var(--navy); border:1px solid #CBD5E1; text-decoration:none; padding:10px 16px; border-radius:9px; font-weight:700; font-size:13.5px;">View Source on GitHub &nearr;</a>
    </p>
  </div>

  <footer class="footer">
    <div>
      <div style="font-size:15px; font-weight:800; color:#fff;">Developed by AetherMed</div>
      <div style="font-size:12.5px; color:#CBD5E1;">Autonomous Pharmaceutical Causal Reasoning &amp; Preclinical Safety Intelligence</div>
    </div>
    <a class="li-btn" href="{LINKEDIN_URL}" target="_blank" rel="noopener noreferrer">
      Connect with AetherMed on LinkedIn &nearr;
    </a>
  </footer>
</article>
</body>
</html>"""
    return HTMLResponse(html)


async def slides_page(request: Request) -> HTMLResponse:
    """Serve an interactive 12-slide Royal Navy & Pearl Workshop Deck at /slides."""
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="icon" type="image/svg+xml" href="/favicon.ico">
<title>CausalPharm-Sandbox Workshop Slides — AetherMed</title>
<style>
  :root {{ --bg: #FAF9F6; --navy: #1E3A5F; --navy2: #142842; --gold: #B45309; --pass: #15803D; --text: #0F2744; --muted: #526071; --border: #E2DFD7; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Inter", sans-serif; background: #142842; color: var(--text); height: 100vh; display: flex; flex-direction: column; overflow: hidden; }}
  .bar {{ display: flex; justify-content: space-between; align-items: center; padding: 10px 20px; background: #0E1D31; color: #E2E8F0; font-size: 12.5px; }}
  .bar a, .bar button {{ color: #FDE68A; background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.18); padding: 5px 11px; border-radius: 7px; text-decoration: none; cursor: pointer; font-weight: 600; font-size: 12px; }}
  .stage {{ flex: 1; display: flex; align-items: center; justify-content: center; padding: 18px; overflow: hidden; }}
  .slide {{
    width: min(1160px, 100%); aspect-ratio: 16 / 9; max-height: 100%;
    background: var(--bg); border-radius: 16px; box-shadow: 0 24px 60px rgba(0,0,0,0.45);
    padding: 44px 54px; display: none; flex-direction: column; justify-content: space-between; position: relative; overflow: auto;
  }}
  .slide.active {{ display: flex; }}
  .slide.dark-cover {{ background: linear-gradient(135deg, #1E3A5F 0%, #102138 100%); color: #FFFFFF; }}
  .kicker {{ font-size: 12px; font-weight: 800; letter-spacing: 0.14em; text-transform: uppercase; color: var(--gold); }}
  .dark-cover .kicker {{ color: #FDE68A; }}
  h1 {{ margin: 8px 0 12px; font-size: clamp(26px, 3.6vw, 44px); line-height: 1.15; color: var(--navy); }}
  .dark-cover h1 {{ color: #FFFFFF; }}
  h2 {{ margin: 4px 0 14px; font-size: clamp(20px, 2.5vw, 31px); color: var(--navy); border-bottom: 2px solid #E2DFD7; padding-bottom: 8px; }}
  .cols-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }}
  .cols-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
  .box {{ background: #FFFFFF; border: 1px solid var(--border); border-top: 3px solid var(--navy); border-radius: 11px; padding: 16px 18px; }}
  .box.gold {{ border-top-color: var(--gold); }}
  .box.green {{ border-top-color: var(--pass); }}
  .big-num {{ font-size: clamp(24px, 3vw, 36px); font-weight: 800; color: var(--navy); }}
  ul {{ margin: 8px 0; padding-left: 20px; font-size: clamp(13px, 1.3vw, 16px); line-height: 1.6; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; background: #fff; border-radius: 8px; overflow: hidden; }}
  th, td {{ padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ background: #1E3A5F; color: #fff; font-size: 11.5px; text-transform: uppercase; }}
  .s-foot {{ display: flex; justify-content: space-between; font-size: 11.5px; color: var(--muted); border-top: 1px solid var(--border); padding-top: 10px; }}
  .dark-cover .s-foot {{ color: #CBD5E1; border-top-color: rgba(255,255,255,0.2); }}
  .prog {{ height: 4px; background: #0E1D31; }}
  .prog-fill {{ height: 100%; background: linear-gradient(90deg, #B45309, #FDE68A); transition: width 0.2s; }}
</style>
</head>
<body>
<div class="bar">
  <div><strong>AetherMed Workshop Deck</strong> &mdash; CausalPharm-Sandbox</div>
  <div style="display:flex; gap:8px; align-items:center;">
    <button onclick="prev()">&larr; Prev</button>
    <span id="counter">1 / 12</span>
    <button onclick="next()">Next &rarr;</button>
    <a href="/">Workbench</a>
    <a href="/blog">Blog</a>
  </div>
</div>
<div class="prog"><div class="prog-fill" id="prog"></div></div>

<main class="stage">
  <!-- Slide 1 -->
  <section class="slide dark-cover active">
    <div>
      <div class="kicker">AetherMed Workshop Presentation // Preclinical AI Safety</div>
      <h1>CausalPharm-Sandbox</h1>
      <p style="font-size:21px; color:#CBD5E1; max-width:780px; line-height:1.5;">An Autonomous Closed-Loop Causal Drug Repurposing &amp; Counterfactual Toxicity Agent</p>
    </div>
    <div style="display:flex; gap:14px; flex-wrap:wrap;">
      <span style="background:rgba(255,255,255,0.12); padding:8px 14px; border-radius:9px; font-size:13px;">MCP v2 Tool Sandbox</span>
      <span style="background:rgba(255,255,255,0.12); padding:8px 14px; border-radius:9px; font-size:13px;">Tahoe-100M &amp; LINCS L1000 Causal DAG</span>
      <span style="background:rgba(255,255,255,0.12); padding:8px 14px; border-radius:9px; font-size:13px;">JUMP-CP 5-Channel Critic</span>
      <span style="background:#B45309; padding:8px 14px; border-radius:9px; font-size:13px; font-weight:700;">Live on Railway Cloud</span>
    </div>
    <div class="s-foot"><span>Developed by AetherMed</span><span>linkedin.com/company/aethermedai</span></div>
  </section>

  <!-- Slide 2 -->
  <section class="slide">
    <div>
      <div class="kicker">01 // The Core Bottleneck</div>
      <h2>Why Static 3D Binding Scores Fail in Phase II Trials</h2>
      <div class="cols-2">
        <div class="box gold">
          <div class="big-num">~90% Attrition</div>
          <p>Clinical candidates frequently achieve nanomolar primary target affinity yet fail due to unforeseen off-target organ toxicity:</p>
          <ul>
            <li><strong>Cardiotoxicity:</strong> hERG (KCNH2) block &rarr; QT prolongation &amp; Torsades de Pointes</li>
            <li><strong>Hepatotoxicity (DILI):</strong> CYP3A4/2D6 DDI, BSEP inhibition &amp; cholestatic ER stress</li>
            <li><strong>Cellular Apoptosis:</strong> Lipophilic cationic amphiphile mitochondrial collapse</li>
          </ul>
        </div>
        <div class="box">
          <div class="big-num">Siloed AI Today</div>
          <ul>
            <li>Structure models (AlphaFold 3, Boltz-2) score <strong>static binding</strong> only</li>
            <li>LLM agents summarize literature without executing live chemistry simulations</li>
            <li>Imaging &amp; transcriptomics run as <strong>post-hoc filters</strong>, not closed-loop designers</li>
          </ul>
        </div>
      </div>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 2 of 12</span></div>
  </section>

  <!-- Slide 3 -->
  <section class="slide">
    <div>
      <div class="kicker">02 // Landscape Context</div>
      <h2>Bridging Frontier Pharmaceutical AI Foundation Models</h2>
      <table>
        <thead><tr><th>Domain</th><th>Leading Systems</th><th>Strength</th><th>Gap Filled by CausalPharm</th></tr></thead>
        <tbody>
          <tr><td><strong>Small Molecules</strong></td><td>Pharma.AI, Chemistry42, AlphaFold 3</td><td>Rapid 3D binding &amp; hit design</td><td>Adds multi-target safety panel &amp; causal toxicity loops</td></tr>
          <tr><td><strong>Biologics &amp; Co-Folding</strong></td><td>Boltz-2, Chai-1, ESM3, Chroma</td><td>High-accuracy 3D complex prediction</td><td>Connects poses to downstream human tissue cascades</td></tr>
          <tr><td><strong>Phenomics &amp; Virtual Cells</strong></td><td>BioHive-2, Tahoe-100M, LINCS L1000</td><td>Massive imaging &amp; gene perturbation data</td><td>Operationalizes data inside an autonomous redesign agent</td></tr>
        </tbody>
      </table>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 3 of 12</span></div>
  </section>

  <!-- Slide 4 -->
  <section class="slide">
    <div>
      <div class="kicker">03 // System Architecture</div>
      <h2>Three-Module Closed-Loop Agentic Architecture</h2>
      <div class="cols-3">
        <div class="box">
          <div class="kicker">Module 1</div>
          <h3>Causal Reasoning Engine</h3>
          <ul>
            <li>Hill receptor occupancy across primary &amp; off-targets</li>
            <li>Mechanistic causal DAG (HepG2 &amp; iPSC-CM)</li>
            <li>SFT &amp; DPO dataset pipeline for Qwen-3 / Llama-4</li>
          </ul>
        </div>
        <div class="box gold">
          <div class="kicker">Module 2</div>
          <h3>Sandboxed MCP v2 Layer</h3>
          <ul>
            <li>Isolated zero-egress Docker sandbox</li>
            <li>Streamable HTTP &amp; stdio MCP server</li>
            <li>4 standardized molecular tools + Boltz-2 manifests</li>
          </ul>
        </div>
        <div class="box green">
          <div class="kicker">Module 3</div>
          <h3>JUMP-CP Visual Critic</h3>
          <ul>
            <li>5-channel Cell Painting morphology z-scores</li>
            <li>Mitochondrial, ER, cytoskeleton &amp; apoptosis gates</li>
            <li>Pharmacist-ready PDF review dossiers</li>
          </ul>
        </div>
      </div>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 4 of 12</span></div>
  </section>

  <!-- Slide 5 -->
  <section class="slide">
    <div>
      <div class="kicker">04 // Module 2 Deep Dive</div>
      <h2>Four Standardized MCP v2 Simulation Tools</h2>
      <div class="cols-2">
        <div class="box"><h3>1. fold_and_dock</h3><p>Predicts primary target Kd / pIC50 / ipTM alongside 5 safety off-targets (hERG, CYP3A4, CYP2D6, Nav1.5, HepG2) with an automated <strong>&ge;10&times; selectivity gate</strong> and Boltz-2 GPU manifest export.</p></div>
        <div class="box"><h3>2. verify_admet_synthesis</h3><p>Computes real <strong>RDKit</strong> QED, Ertl SA Score (&le;4.5 gate), BOILED-Egg / CNS MPO BBB permeability, PAINS/Brenk alerts, and <strong>BRICS / AiZynthFinder</strong> retrosynthetic steps.</p></div>
        <div class="box gold"><h3>3. simulate_transcriptome</h3><p>Predicts differential gene expression (log2FC), KEGG enrichment (NES/FDR), and explicit 3-step counterfactual causal chains in HepG2 &amp; iPSC-CM.</p></div>
        <div class="box green"><h3>4. screen_cell_painting</h3><p>Scores DNA, ER, RNA, AGP, and MitoTracker channels to verify predicted pathway shifts do not trigger acute cellular apoptosis.</p></div>
      </div>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 5 of 12</span></div>
  </section>

  <!-- Slide 6 -->
  <section class="slide">
    <div>
      <div class="kicker">05 // Module 1 Deep Dive</div>
      <h2>Counterfactual Biological Causal Cascades &amp; SFT/DPO Training</h2>
      <div class="cols-2">
        <div class="box">
          <h3>Mechanistic Off-Target Mapping</h3>
          <ul>
            <li><strong>hERG &rarr;</strong> IKr block &rarr; <code>KEGG:hsa04261</code> (NPPA/NPPB &uarr;, KCNH2 &darr;) &rarr; QT Prolongation</li>
            <li><strong>CYP3A4 &rarr;</strong> PXR / Nrf2 ROS &rarr; <code>KEGG:hsa00982</code> (HMOX1/NQO1 &uarr;) &rarr; DDI &amp; DILI</li>
            <li><strong>CYP2D6 &rarr;</strong> PERK/ATF4 UPR &rarr; <code>KEGG:hsa04141</code> (DDIT3/ATF4 &uarr;) &rarr; ER Injury</li>
            <li><strong>HepG2/BSEP &rarr;</strong> Bile retention &rarr; <code>KEGG:hsa04976</code> (GDF15/BAX &uarr;) &rarr; Cholestasis</li>
          </ul>
        </div>
        <div class="box gold">
          <h3>SFT &amp; DPO Training Pipeline</h3>
          <ul>
            <li>Aligned to <strong>Tahoe-100M</strong> (~95.6M profiles) &amp; <strong>LINCS L1000</strong> (&gt;1.3M profiles)</li>
            <li>Emits ChatML <code>&lt;think&gt;...&lt;/think&gt;</code> trajectories automatically</li>
            <li>Generates DPO <em>chosen vs. rejected</em> pairs penalizing static-affinity blind spots</li>
          </ul>
        </div>
      </div>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 6 of 12</span></div>
  </section>

  <!-- Slide 7 -->
  <section class="slide">
    <div>
      <div class="kicker">06 // Module 3 Deep Dive</div>
      <h2>JUMP-CP 5-Channel Cell Painting Visual Critic</h2>
      <table>
        <thead><tr><th>Channel</th><th>Fluorescent Stain</th><th>Subcellular Organelle</th><th>Toxicity Biomarker Detected</th></tr></thead>
        <tbody>
          <tr><td><strong>DNA</strong></td><td>Hoechst 33342</td><td>Nucleus</td><td>Chromatin condensation / apoptotic pyknosis</td></tr>
          <tr><td><strong>ER</strong></td><td>Concanavalin A</td><td>Endoplasmic Reticulum</td><td>ER lumen dilation &amp; unfolded protein response (UPR)</td></tr>
          <tr><td><strong>RNA</strong></td><td>SYTO 14</td><td>Nucleoli &amp; Cytoplasmic RNA</td><td>Transcriptional arrest &amp; nucleolar stress</td></tr>
          <tr><td><strong>AGP</strong></td><td>Phalloidin / WGA</td><td>Actin, Golgi &amp; Membrane</td><td>Cytoskeletal collapse &amp; phospholipidosis</td></tr>
          <tr><td><strong>Mito</strong></td><td>MitoTracker Deep Red</td><td>Mitochondria</td><td>Membrane depolarization &amp; ETC fragmentation</td></tr>
        </tbody>
      </table>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 7 of 12</span></div>
  </section>

  <!-- Slide 8 -->
  <section class="slide">
    <div>
      <div class="kicker">07 // Live Case Study</div>
      <h2>Closed-Loop Rescue: Haloperidol-like Cardiac Lead (3 Cycles)</h2>
      <table>
        <thead><tr><th>Cycle</th><th>MedChem Transform Applied</th><th>Score</th><th>Primary Kd</th><th>Safety Margin</th><th>cLogP</th><th>SA</th><th>Cell Painting</th><th>Verdict</th></tr></thead>
        <tbody>
          <tr><td><strong>1</strong></td><td>Starting Basic Piperidine Lead</td><td>40.2</td><td>16.98 nM</td><td><strong>0.07&times;</strong></td><td>4.43</td><td>2.12</td><td>CRITICAL</td><td>REDESIGN</td></tr>
          <tr><td><strong>2</strong></td><td>Amine Linker &rarr; Carboxamide Bioisostere</td><td>76.4</td><td>5.13 nM</td><td>45.7&times;</td><td>3.95</td><td>2.14</td><td>HIGH</td><td>REDESIGN</td></tr>
          <tr><td><strong>3</strong></td><td>Aryl CH &rarr; Polar Carboxamide Cap</td><td><strong>96.0</strong></td><td><strong>1.91 nM</strong></td><td><strong>3,154.8&times;</strong></td><td><strong>3.05</strong></td><td><strong>2.43</strong></td><td><strong>LOW</strong></td><td><strong>APPROVED</strong></td></tr>
        </tbody>
      </table>
      <p style="font-size:14px; color:var(--muted); margin-top:12px;">Neutralizing basic amine protonation + adding solvent-exposed polarity eliminated hERG pore block, hepatic ER stress, and mitochondrial collapse while <strong>improving primary potency 8.9-fold</strong>.</p>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 8 of 12</span></div>
  </section>

  <!-- Slide 9 -->
  <section class="slide">
    <div>
      <div class="kicker">08 // Quantitative Validation</div>
      <h2>Confusion Matrices Across 40 Clinical Reference Drug Evaluations</h2>
      <div class="cols-2">
        <div class="box green">
          <h3>Benchmark A: hERG Cardiotoxicity (N = 20)</h3>
          <table>
            <thead><tr><th></th><th>Pred Toxic</th><th>Pred Safe</th></tr></thead>
            <tbody>
              <tr><td><strong>Actual Toxic</strong></td><td><strong>TP = 10</strong></td><td>FN = 0</td></tr>
              <tr><td><strong>Actual Safe</strong></td><td>FP = 0</td><td><strong>TN = 10</strong></td></tr>
            </tbody>
          </table>
          <p style="font-size:13.5px; margin-top:10px;"><strong>Accuracy: 100%</strong> &middot; Precision: 100% &middot; Recall: 100% &middot; <strong>MCC: 1.000</strong></p>
        </div>
        <div class="box gold">
          <h3>Benchmark B: HepG2 DILI &amp; Stress (N = 20)</h3>
          <table>
            <thead><tr><th></th><th>Pred Toxic</th><th>Pred Safe</th></tr></thead>
            <tbody>
              <tr><td><strong>Actual Toxic</strong></td><td><strong>TP = 9</strong></td><td>FN = 1*</td></tr>
              <tr><td><strong>Actual Safe</strong></td><td>FP = 0</td><td><strong>TN = 10</strong></td></tr>
            </tbody>
          </table>
          <p style="font-size:13.5px; margin-top:10px;"><strong>Accuracy: 95%</strong> &middot; Precision: 100% &middot; Recall: 90% &middot; <strong>MCC: 0.905</strong><br><span style="color:var(--muted); font-size:12px;">*Troglitazone (metabolite-mediated DILI at &ge;10 &micro;M)</span></p>
        </div>
      </div>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 9 of 12</span></div>
  </section>

  <!-- Slide 10 -->
  <section class="slide">
    <div>
      <div class="kicker">09 // Statistical Impact</div>
      <h2>Closed-Loop Medicinal Chemistry Rescue Statistics (N = 6 Leads)</h2>
      <div class="cols-3" style="margin-bottom:14px;">
        <div class="box green"><div class="kicker">Score Gain</div><div class="big-num">+52.77</div><div style="font-size:12px; color:var(--muted);">40.09 &rarr; 92.86 (paired t = 18.37, p &lt; 0.0001)</div></div>
        <div class="box"><div class="kicker">Selectivity Lift</div><div class="big-num">&gt;7,200&times;</div><div style="font-size:12px; color:var(--muted);">Median 0.32&times; &rarr; 2,318.36&times; safety margin</div></div>
        <div class="box gold"><div class="kicker">Convergence</div><div class="big-num">83.3%</div><div style="font-size:12px; color:var(--muted);">5/6 full approval; 100% SA Score &le; 3.23</div></div>
      </div>
      <table>
        <thead><tr><th>Lead</th><th>Init Score</th><th>Final Score</th><th>&Delta; Score</th><th>Final Margin</th><th>Final cLogP</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>Haloperidol</td><td>40.17</td><td><strong>96.00</strong></td><td>+55.83</td><td>3,154.8&times;</td><td>3.05</td><td>APPROVED</td></tr>
          <tr><td>Terfenadine</td><td>28.76</td><td><strong>89.05</strong></td><td>+60.29</td><td>1,482.0&times;</td><td>3.41</td><td>APPROVED</td></tr>
          <tr><td>Chlorpromazine</td><td>36.83</td><td><strong>96.38</strong></td><td>+59.55</td><td>19,113.6&times;</td><td>3.01</td><td>APPROVED</td></tr>
          <tr><td>Clomipramine</td><td>38.08</td><td><strong>89.18</strong></td><td>+51.10</td><td>467.8&times;</td><td>3.54</td><td>APPROVED</td></tr>
          <tr><td>Aniline-DILI</td><td>53.70</td><td><strong>96.43</strong></td><td>+42.73</td><td>1,259.6&times;</td><td>2.99</td><td>APPROVED</td></tr>
        </tbody>
      </table>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 10 of 12</span></div>
  </section>

  <!-- Slide 11 -->
  <section class="slide">
    <div>
      <div class="kicker">10 // Clinical Delivery &amp; Cloud Ops</div>
      <h2>Pharmacist Review PDF &amp; Cloud-Native Deployment</h2>
      <div class="cols-2">
        <div class="box">
          <h3>Pharmacist Safety Review PDF</h3>
          <ul>
            <li>Zero backend MCP telemetry or code clutter</li>
            <li>Embedded RDKit 2D chemical structures per cycle</li>
            <li>Cardiac &amp; Hepatic Off-Target matrices + human tissue biomarkers</li>
            <li>Formal wet-lab validation checklist &amp; Pharmacist Sign-Off block</li>
          </ul>
        </div>
        <div class="box gold">
          <h3>Production Cloud Architecture</h3>
          <ul>
            <li>Single-container <code>Dockerfile.cloud</code> (Internal MCP :8081 + Public Web :8080)</li>
            <li>Live HTTPS deployment on Railway Cloud (auto-deploys from GitHub <code>main</code>)</li>
            <li>Plug-and-play GPU env vars for Boltz-2, AiZynthFinder &amp; Qwen-3 vLLM</li>
          </ul>
        </div>
      </div>
    </div>
    <div class="s-foot"><span>CausalPharm-Sandbox // AetherMed</span><span>Slide 11 of 12</span></div>
  </section>

  <!-- Slide 12 -->
  <section class="slide dark-cover">
    <div>
      <div class="kicker">11 // Workshop Live Demo &amp; Q&amp;A</div>
      <h1>Explore CausalPharm-Sandbox Live</h1>
      <ul style="font-size:19px; color:#E2E8F0; line-height:1.8;">
        <li><strong>Live Cloud Workbench:</strong> causalpharm-web-production.up.railway.app</li>
        <li><strong>Research Blog:</strong> causalpharm-web-production.up.railway.app/blog</li>
        <li><strong>Open-Source GitHub:</strong> github.com/MANISHLINGADEVARU/causalpharm-sandbox</li>
        <li><strong>Connect with AetherMed:</strong> linkedin.com/company/aethermedai</li>
      </ul>
    </div>
    <div class="s-foot"><span>Developed by AetherMed</span><span>Thank You &mdash; Workshop Q&amp;A</span></div>
  </section>
</main>

<script>
const slides = Array.from(document.querySelectorAll('.slide'));
let idx = 0;
function show(n) {{
  idx = Math.max(0, Math.min(slides.length - 1, n));
  slides.forEach((s, i) => s.classList.toggle('active', i === idx));
  document.getElementById('counter').textContent = `${{idx + 1}} / ${{slides.length}}`;
  document.getElementById('prog').style.width = `${{((idx + 1) / slides.length) * 100}}%`;
}}
function next() {{ show(idx + 1); }}
function prev() {{ show(idx - 1); }}
document.addEventListener('keydown', e => {{
  if (e.key === 'ArrowRight' || e.key === ' ') {{ e.preventDefault(); next(); }}
  if (e.key === 'ArrowLeft') {{ e.preventDefault(); prev(); }}
}});
show(0);
</script>
</body>
</html>"""
    return HTMLResponse(html)
