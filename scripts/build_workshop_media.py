"""Build Workshop Presentation Deck (.pptx), HD Charts, and Narrated 1080p MP4 Videos.

Outputs in `presentation/`:
  - `CausalPharm_AetherMed_Workshop.pptx` (12-slide Royal Navy & Pearl executive deck)
  - `CausalPharm_AetherMed_Workshop.mp4`  (Full narrated 1080p workshop presentation video)
  - `CausalPharm_AetherMed_Teaser.mp4`    (Short ~35s 1080p LinkedIn teaser cut)
  - `assets/`                             (RDKit structures, confusion matrices, rescue charts)
"""

from __future__ import annotations

import json
import subprocess
import textwrap
from pathlib import Path
from typing import Dict, List, Tuple

import imageio_ffmpeg
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
from rdkit import Chem
from rdkit.Chem import Draw

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "presentation"
ASSETS_DIR = OUT_DIR / "assets"
FRAMES_DIR = OUT_DIR / "video_frames"
AUDIO_DIR = OUT_DIR / "audio_clips"
for d in (OUT_DIR, ASSETS_DIR, FRAMES_DIR, AUDIO_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Royal Navy & Pearl Palette
NAVY_HEX = "#1E3A5F"
NAVY_DARK_HEX = "#142842"
PEARL_HEX = "#FAF9F6"
GOLD_HEX = "#B45309"
GOLD_LIGHT_HEX = "#FDE68A"
GREEN_HEX = "#15803D"
SLATE_HEX = "#334155"
MUTED_HEX = "#526071"
BORDER_HEX = "#D6D3CD"

NAVY_RGB = RGBColor(0x1E, 0x3A, 0x5F)
NAVY_DARK_RGB = RGBColor(0x14, 0x28, 0x42)
PEARL_RGB = RGBColor(0xFA, 0xF9, 0xF6)
WHITE_RGB = RGBColor(0xFF, 0xFF, 0xFF)
GOLD_RGB = RGBColor(0xB4, 0x53, 0x09)
GOLD_LIGHT_RGB = RGBColor(0xFD, 0xE6, 0x8A)
GREEN_RGB = RGBColor(0x15, 0x80, 0x3D)
SLATE_RGB = RGBColor(0x33, 0x41, 0x55)
MUTED_RGB = RGBColor(0x52, 0x60, 0x71)
BORDER_RGB = RGBColor(0xD6, 0xD3, 0xCD)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/HelveticaNeue.ttc"]
        if bold
        else ["/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/HelveticaNeue.ttc"]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_visual_assets() -> Dict[str, Path]:
    """Generate crisp RDKit structure evolution + benchmark confusion matrices + rescue bar chart."""
    bench_path = ROOT / "outputs" / "benchmark_results.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8"))

    # 1. RDKit 3-Cycle Chemical Rescue Graphic
    mols = [
        Chem.MolFromSmiles("O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1"),
        Chem.MolFromSmiles("O=C(CCC(=O)N1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1"),
        Chem.MolFromSmiles("NC(=O)c1cc(Cl)ccc1C1(O)CCN(C(=O)CCC(=O)c2ccc(F)cc2)CC1"),
    ]
    legends = [
        "Cycle 1: Score 40.2 | hERG 0.07x (FAIL)",
        "Cycle 2: Score 76.4 | Margin 45.7x",
        "Cycle 3: Score 96.0 | 3,155x (APPROVED)",
    ]
    grid_img = Draw.MolsToGridImage(mols, molsPerRow=3, subImgSize=(460, 320), legends=legends)
    mol_path = ASSETS_DIR / "haloperidol_rescue_mols.png"
    grid_img.save(mol_path)

    # 2. Confusion Matrices Side-by-Side
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), dpi=200)
    fig.patch.set_facecolor(PEARL_HEX)
    cm_specs = [
        ("Benchmark A: hERG Cardiotoxicity (N=20)\nAcc 100% | F1 1.000 | MCC 1.000", np.array([[10, 0], [0, 10]])),
        ("Benchmark B: HepG2 DILI & Stress (N=20)\nAcc 95% | F1 0.947 | MCC 0.905", np.array([[9, 1], [0, 10]])),
    ]
    for ax, (title, mat) in zip(axes, cm_specs):
        ax.set_facecolor("#FFFFFF")
        im = ax.imshow(mat, cmap="Blues", vmin=0, vmax=12)
        ax.set_title(title, fontsize=12, fontweight="bold", color=NAVY_HEX, pad=12)
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(["Pred Toxic", "Pred Safe"], fontsize=10.5, color=NAVY_HEX, fontweight="bold")
        ax.set_yticklabels(["Actual Toxic", "Actual Safe"], fontsize=10.5, color=NAVY_HEX, fontweight="bold")
        labels = [["TP", "FN"], ["FP", "TN"]]
        for i in range(2):
            for j in range(2):
                val = mat[i, j]
                txt_col = "#FFFFFF" if val >= 7 else NAVY_HEX
                ax.text(j, i, f"{labels[i][j]} = {val}", ha="center", va="center", fontsize=15, fontweight="bold", color=txt_col)
    plt.tight_layout(pad=2.0)
    cm_path = ASSETS_DIR / "confusion_matrices.png"
    fig.savefig(cm_path, dpi=200, facecolor=PEARL_HEX)
    plt.close(fig)

    # 3. Closed-Loop Rescue Before/After Bar Chart
    leads = bench["benchmark_c_closed_loop_rescue"]["leads"]
    names = [r["lead"].replace("-DILI-Lead", "\n(DILI)") for r in leads]
    init_scores = [r["init_score"] for r in leads]
    final_scores = [r["final_score"] for r in leads]
    x = np.arange(len(names))
    w = 0.36

    fig, ax = plt.subplots(figsize=(11, 4.6), dpi=200)
    fig.patch.set_facecolor(PEARL_HEX)
    ax.set_facecolor("#FFFFFF")
    b1 = ax.bar(x - w / 2, init_scores, w, label="Initial Toxic Lead", color="#CBD5E1", edgecolor=NAVY_HEX, linewidth=0.8)
    b2 = ax.bar(x + w / 2, final_scores, w, label="CausalPharm Rescued Candidate", color=NAVY_HEX, edgecolor=NAVY_DARK_HEX)
    ax.axhline(85, color=GREEN_HEX, linestyle="--", linewidth=1.2, alpha=0.8, label="Preclinical Safety Target")
    ax.set_ylim(0, 112)
    ax.set_ylabel("Composite Safety & Efficacy Score (0-100)", fontsize=11, fontweight="bold", color=NAVY_HEX)
    ax.set_title("Closed-Loop Medicinal Chemistry Rescue (Mean +52.8 pts, paired t = 18.37, p < 0.0001)", fontsize=12.5, fontweight="bold", color=NAVY_HEX, pad=12)
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=10, fontweight="bold", color=NAVY_HEX)
    ax.legend(frameon=True, facecolor="#FAF9F6", edgecolor=BORDER_HEX, fontsize=9.5, loc="upper left")
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    for bar in b1:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}", ha="center", va="bottom", fontsize=9, color=MUTED_HEX, fontweight="bold")
    for bar in b2:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}", ha="center", va="bottom", fontsize=9.5, color=NAVY_HEX, fontweight="bold")
    plt.tight_layout()
    rescue_path = ASSETS_DIR / "rescue_chart.png"
    fig.savefig(rescue_path, dpi=200, facecolor=PEARL_HEX)
    plt.close(fig)

    return {"mols": mol_path, "cm": cm_path, "rescue": rescue_path}


SLIDES_SPEC: List[Dict] = [
    {
        "num": 1,
        "dark": True,
        "kicker": "AETHERMED WORKSHOP PRESENTATION // PRECLINICAL AI SAFETY",
        "title": "CausalPharm-Sandbox",
        "subtitle": "An Autonomous Closed-Loop Causal Drug Repurposing & Counterfactual Toxicity Agent",
        "bullets": [
            "Unites Causal Perturbation Reasoning, Sandboxed MCP v2 Tools, & JUMP-CP Phenotypic Screening",
            "Live Cloud Workbench: causalpharm-web-production.up.railway.app",
            "Developed by AetherMed  |  linkedin.com/company/aethermedai",
        ],
        "narration": (
            "Welcome to the AetherMed workshop on CausalPharm-Sandbox, an autonomous closed-loop "
            "causal drug repurposing and counterfactual toxicity agent. Today we'll walk through how "
            "CausalPharm catches Phase 2 clinical toxicity before wet-lab synthesis."
        ),
        "teaser": True,
    },
    {
        "num": 2,
        "kicker": "01 // THE MULTI-BILLION-DOLLAR BOTTLENECK",
        "title": "Why Static 3D Binding Scores Fail in Phase II Trials",
        "bullets": [
            "~90% clinical attrition is heavily driven by unforeseen Phase II organ toxicity",
            "Cardiotoxicity: Off-target hERG (KCNH2) pore block triggers QT prolongation & Torsades de Pointes",
            "Hepatotoxicity (DILI): CYP3A4/2D6 DDI, BSEP (ABCB11) inhibition, and ER unfolded protein stress",
            "Current AI workflows operate in silos: structure models score static affinity without causal biology",
        ],
        "narration": (
            "Modern structure models predict static 3D binding in minutes, yet Phase 2 clinical toxicity "
            "still drives massive R and D attrition. A nanomolar lead can still block cardiac hERG channels "
            "or trigger cholestatic liver injury. Today's AI tools operate in disconnected silos."
        ),
    },
    {
        "num": 3,
        "kicker": "02 // LANDSCAPE CONTEXT",
        "title": "Bridging Frontier Pharmaceutical Foundation Models",
        "bullets": [
            "Small-Molecule Discovery (AlphaFold 3, Pharma.AI, Chemistry42): fast binding, lacks off-target cascades",
            "Generative Biologics & Co-Folding (Boltz-2, Chai-1, ESM3, Chroma): strong 3D poses, no pathway safety",
            "Phenomics & Virtual Cells (BioHive-2, Tahoe-100M, LINCS L1000): massive data, passive post-hoc filters",
            "CausalPharm-Sandbox: integrates all three into one autonomous closed-loop design & rescue agent",
        ],
        "narration": (
            "While AlphaFold 3, Boltz-2, ESM3, and BioHive-2 excel in isolated domains, no unified loop "
            "automatically links off-target binding to downstream human cellular pathways and automated "
            "medicinal chemistry redesign. CausalPharm-Sandbox bridges that exact gap."
        ),
    },
    {
        "num": 4,
        "kicker": "03 // SYSTEM ARCHITECTURE",
        "title": "Three Tightly Integrated Autonomous Modules",
        "bullets": [
            "Module 1 — Causal Counterfactual Reasoning Engine (Tahoe-100M & LINCS L1000 DAG + SFT/DPO)",
            "Module 2 — Isolated Docker MCP v2 Tool-Execution Layer (Streamable HTTP & stdio, 4 live tools)",
            "Module 3 — JUMP-CP 5-Channel Phenotypic Critic (DNA, ER, RNA, AGP, Mito morphology gates)",
            "Closed-Loop RDKit SMARTS Optimizer iterates until all safety & synthesis gates converge",
        ],
        "narration": (
            "CausalPharm combines three integrated subsystems: a causal counterfactual reasoning engine "
            "aligned to Tahoe-100M and LINCS L1000, an isolated MCP v2 molecular simulation sandbox, and "
            "a 5-channel JUMP-CP Cell Painting phenotypic critic driving iterative RDKit redesign."
        ),
        "teaser": True,
    },
    {
        "num": 5,
        "kicker": "04 // MODULE 2 DEEP DIVE",
        "title": "Four Standardized MCP v2 Simulation Tools",
        "bullets": [
            "1. fold_and_dock: Primary target + hERG, CYP3A4, CYP2D6, Nav1.5, HepG2 (>=10x selectivity gate)",
            "2. verify_admet_synthesis: Real RDKit QED, Ertl SA Score (<=4.5), BBB, PAINS/Brenk, BRICS steps",
            "3. simulate_transcriptome: Dose-dependent Hill occupancy -> HepG2 & iPSC-CM KEGG cascades",
            "4. screen_cell_painting: 5-channel subcellular stress & acute cellular apoptosis cross-check",
        ],
        "narration": (
            "Every simulation runs behind four standardized Model Context Protocol v2 tools: fold and dock "
            "for primary and off-target binding, verify ADMET synthesis with RDKit and BRICS retrosynthesis, "
            "simulate transcriptome in liver and heart models, and screen cell painting."
        ),
    },
    {
        "num": 6,
        "kicker": "05 // MODULE 1 DEEP DIVE",
        "title": "Mechanistic Causal Cascades & SFT/DPO Training Data",
        "bullets": [
            "hERG Block -> IKr arrest -> KEGG:hsa04261 (NPPA/NPPB up, KCNH2 down) -> QT Prolongation",
            "CYP3A4 / CYP2D6 Inhibition -> Nrf2 ROS & PERK/ATF4 UPR (DDIT3/HMOX1 up) -> DDI & ER Injury",
            "HepG2 / BSEP Block -> Bile retention & ETC collapse -> KEGG:hsa04976 (GDF15/BAX up) -> Cholestasis",
            "Auto-exports ChatML SFT (<think> chains) & DPO preference JSONL for Qwen-3 / Llama-4 training",
        ],
        "narration": (
            "Instead of black-box scores, Module 1 deduces explicit gene-regulatory cascades from receptor "
            "occupancy to KEGG pathways and clinical toxicity, while automatically exporting SFT and DPO "
            "training datasets for open-weight models like Qwen-3 and Llama-4."
        ),
    },
    {
        "num": 7,
        "kicker": "06 // MODULE 3 DEEP DIVE",
        "title": "JUMP-CP 5-Channel Cell Painting Visual Critic",
        "bullets": [
            "DNA (Hoechst 33342): Nuclear chromatin condensation and apoptotic pyknosis",
            "ER (Concanavalin A): Endoplasmic reticulum dilation and unfolded protein response stress",
            "RNA (SYTO 14) & AGP (Phalloidin/WGA): Nucleolar arrest, actin cytoskeleton & phospholipidosis",
            "Mito (MitoTracker Deep Red): Mitochondrial depolarization and electron-transport fragmentation",
        ],
        "narration": (
            "Module 3 cross-checks every transcriptomic prediction against five Cell Painting fluorescence "
            "channels—DNA, ER, RNA, actin-Golgi, and MitoTracker—ensuring candidate molecules do not trigger "
            "mitochondrial collapse or acute apoptosis."
        ),
    },
    {
        "num": 8,
        "kicker": "07 // LIVE CLOSED-LOOP CASE STUDY",
        "title": "Automated 3-Cycle Rescue of a Cardiac-Toxic Lead",
        "bullets": [
            "Cycle 1 (Initial): Score 40.2 | hERG Kd 1.15 nM (0.07x FAIL) | CRITICAL Cardiac & Mito Stress",
            "Cycle 2 (Amide Bioisostere): Neutralized basic amine -> Score 76.4 | Margin jumped to 45.7x",
            "Cycle 3 (Polar Carboxamide Cap): Score 96.0 | Primary Kd 1.91 nM | Margin 3,155x | APPROVED",
        ],
        "image_key": "mols",
        "narration": (
            "In a live three-cycle rescue of a Haloperidol-like cardiac-toxic lead, CausalPharm caught a "
            "0.07-fold hERG failure in cycle 1, neutralized the basic amine in cycle 2, and added a polar "
            "carboxamide cap in cycle 3—raising the safety score from 40.2 to 96.0 and margin over 3,100-fold."
        ),
        "teaser": True,
    },
    {
        "num": 9,
        "kicker": "08 // QUANTITATIVE VALIDATION & CONFUSION MATRICES",
        "title": "Clinical Reference Drug Benchmarks (N = 40 Evaluations)",
        "bullets": [
            "Benchmark A (hERG Cardiotoxicity, N=20): TP=10, FP=0, FN=0, TN=10 -> 100% Accuracy, MCC = 1.000",
            "Benchmark B (HepG2 DILI & Stress, N=20): TP=9, FP=0, FN=1, TN=10 -> 95% Accuracy, MCC = 0.905",
            "Error Analysis: Single FN (Troglitazone) reflects sulfate-metabolite BSEP inhibition at >=10 uM",
        ],
        "image_key": "cm",
        "narration": (
            "Across 40 clinical reference drug evaluations, CausalPharm achieved 100 percent accuracy on "
            "hERG cardiotoxicity with an MCC of 1.0, and 95 percent accuracy on HepG2 liver toxicity with "
            "zero false positives."
        ),
        "teaser": True,
    },
    {
        "num": 10,
        "kicker": "09 // STATISTICAL RESCUE PERFORMANCE",
        "title": "Closed-Loop Optimization Across 6 Toxic Clinical Leads",
        "bullets": [
            "Composite Safety & Efficacy Score: 40.09 +/- 8.21 -> 92.86 +/- 3.76 (paired t = 18.37, p < 0.0001)",
            "Median Off-Target Selectivity Margin: 0.32x -> 2,318.36x (>7,200-fold improvement)",
            "Mean Lipophilicity (cLogP): 4.68 -> 3.15 | 83.3% Full Approval | 100% SA Score <= 3.23",
        ],
        "image_key": "rescue",
        "narration": (
            "Across six clinically toxic starting leads, closed-loop medicinal chemistry optimization "
            "delivered a highly significant plus 52.8-point average score gain, a paired t-statistic of "
            "18.37, and a more than 7,200-fold improvement in median off-target safety margin."
        ),
        "teaser": True,
    },
    {
        "num": 11,
        "kicker": "10 // PHARMACIST REVIEW PDF & CLOUD DEPLOYMENT",
        "title": "Built for Clinical Pharmacists & Production Cloud Teams",
        "bullets": [
            "Pharmacist Review PDF: Strictly clinical/pharmacology output with 2D structures & Sign-Off block",
            "Zero backend telemetry clutter in exported PDFs; live MCP diagnostics available in web sidebar",
            "Single-container Dockerfile.cloud running live on Railway Cloud (auto-deploys from GitHub main)",
            "Plug-and-play GPU env vars for Boltz-2, Chai-1, AiZynthFinder, and vLLM Qwen-3-32B",
        ],
        "narration": (
            "Pharmacists can export clean, multi-page PDF safety review reports with 2D chemical structures "
            "and a formal sign-off checklist, while engineering teams get one-click Docker and Railway cloud "
            "deployment with plug-and-play GPU endpoints."
        ),
    },
    {
        "num": 12,
        "dark": True,
        "kicker": "11 // LIVE DEMO, BLOG & COMMUNITY",
        "title": "Try CausalPharm-Sandbox Live Today",
        "subtitle": "Developed by AetherMed — Autonomous Pharmaceutical Safety Intelligence",
        "bullets": [
            "Live Cloud App: https://causalpharm-web-production.up.railway.app",
            "Research Blog:  https://causalpharm-web-production.up.railway.app/blog",
            "GitHub Repo:    https://github.com/MANISHLINGADEVARU/causalpharm-sandbox",
            "AetherMed LinkedIn: https://www.linkedin.com/company/aethermedai/",
        ],
        "narration": (
            "CausalPharm-Sandbox is open-source and live in the cloud today. Visit our workbench, read the "
            "AetherMed research blog, explore the GitHub repository, and connect with AetherMed on LinkedIn. "
            "Thank you for joining our workshop!"
        ),
        "teaser": True,
    },
]


def build_pptx(assets: Dict[str, Path]) -> Path:
    """Create the 12-slide Royal Navy & Pearl Executive PowerPoint presentation."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for spec in SLIDES_SPEC:
        slide = prs.slides.add_slide(blank)
        is_dark = bool(spec.get("dark"))

        # Background fill
        bg = slide.background.fill
        bg.solid()
        bg.fore_color.rgb = NAVY_RGB if is_dark else PEARL_RGB

        # Top accent stripe
        stripe = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.14))
        stripe.fill.solid()
        stripe.fill.fore_color.rgb = GOLD_LIGHT_RGB if is_dark else NAVY_RGB
        stripe.line.fill.background()

        # Kicker
        tb_k = slide.shapes.add_textbox(Inches(0.75), Inches(0.42), Inches(11.8), Inches(0.35))
        p_k = tb_k.text_frame.paragraphs[0]
        p_k.text = spec["kicker"]
        p_k.font.size = Pt(12)
        p_k.font.bold = True
        p_k.font.color.rgb = GOLD_LIGHT_RGB if is_dark else GOLD_RGB

        # Title
        tb_t = slide.shapes.add_textbox(Inches(0.75), Inches(0.78), Inches(11.8), Inches(0.85))
        tf_t = tb_t.text_frame
        tf_t.word_wrap = True
        p_t = tf_t.paragraphs[0]
        p_t.text = spec["title"]
        p_t.font.size = Pt(40 if is_dark else 28)
        p_t.font.bold = True
        p_t.font.color.rgb = WHITE_RGB if is_dark else NAVY_RGB

        y_body = 1.78
        if spec.get("subtitle"):
            tb_s = slide.shapes.add_textbox(Inches(0.75), Inches(1.68), Inches(11.6), Inches(0.65))
            tf_s = tb_s.text_frame
            tf_s.word_wrap = True
            p_s = tf_s.paragraphs[0]
            p_s.text = spec["subtitle"]
            p_s.font.size = Pt(20)
            p_s.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1) if is_dark else MUTED_RGB
            y_body = 2.55

        # Optional chart/molecule image
        has_img = "image_key" in spec and spec["image_key"] in assets
        if has_img:
            # Compact bullets above, high-DPI figure below
            tb_b = slide.shapes.add_textbox(Inches(0.75), Inches(1.62), Inches(11.8), Inches(1.55))
            tf_b = tb_b.text_frame
            tf_b.word_wrap = True
            for i, b in enumerate(spec["bullets"]):
                p = tf_b.paragraphs[0] if i == 0 else tf_b.add_paragraph()
                p.text = f"•  {b}"
                p.font.size = Pt(14.5)
                p.font.color.rgb = SLATE_RGB
                p.space_after = Pt(5)
            slide.shapes.add_picture(str(assets[spec["image_key"]]), Inches(0.85), Inches(3.15), width=Inches(11.6))
        else:
            # Clean executive card container for bullets
            if not is_dark:
                card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(y_body), Inches(11.83), Inches(4.65))
                card.fill.solid()
                card.fill.fore_color.rgb = WHITE_RGB
                card.line.color.rgb = BORDER_RGB
            tb_b = slide.shapes.add_textbox(Inches(1.05), Inches(y_body + 0.3), Inches(11.2), Inches(4.1))
            tf_b = tb_b.text_frame
            tf_b.word_wrap = True
            for i, b in enumerate(spec["bullets"]):
                p = tf_b.paragraphs[0] if i == 0 else tf_b.add_paragraph()
                p.text = f"▸  {b}"
                p.font.size = Pt(18 if not is_dark else 17)
                p.font.color.rgb = WHITE_RGB if is_dark else SLATE_RGB
                p.space_after = Pt(16)

        # Footer
        tb_f = slide.shapes.add_textbox(Inches(0.75), Inches(6.95), Inches(11.8), Inches(0.35))
        p_f = tb_f.text_frame.paragraphs[0]
        p_f.text = f"Developed by AetherMed  |  linkedin.com/company/aethermedai   —   Slide {spec['num']} / {len(SLIDES_SPEC)}"
        p_f.font.size = Pt(10.5)
        p_f.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1) if is_dark else MUTED_RGB

        # Speaker notes
        slide.notes_slide.notes_text_frame.text = spec["narration"]

    pptx_path = OUT_DIR / "CausalPharm_AetherMed_Workshop.pptx"
    prs.save(pptx_path)
    return pptx_path


def render_hd_slide_frames(assets: Dict[str, Path]) -> List[Path]:
    """Render 1920x1080 Full-HD PNG frames for video assembly."""
    f_kicker = _load_font(22, bold=True)
    f_title_lg = _load_font(64, bold=True)
    f_title = _load_font(44, bold=True)
    f_sub = _load_font(30, bold=False)
    f_bullet = _load_font(28, bold=False)
    f_bullet_sm = _load_font(23, bold=False)
    f_foot = _load_font(19, bold=False)

    paths: List[Path] = []
    for spec in SLIDES_SPEC:
        is_dark = bool(spec.get("dark"))
        bg = (30, 58, 95) if is_dark else (250, 249, 246)
        img = Image.new("RGB", (1920, 1080), bg)
        draw = ImageDraw.Draw(img)

        # Top stripe
        draw.rectangle([0, 0, 1920, 18], fill=(253, 230, 138) if is_dark else (30, 58, 95))
        # Kicker
        draw.text((100, 62), spec["kicker"], fill=(253, 230, 138) if is_dark else (180, 83, 9), font=f_kicker)
        # Title
        title_font = f_title_lg if is_dark else f_title
        draw.text((100, 108), spec["title"], fill=(255, 255, 255) if is_dark else (30, 58, 95), font=title_font)

        y = 215
        if spec.get("subtitle"):
            draw.text((100, 200), spec["subtitle"], fill=(203, 213, 225) if is_dark else (82, 96, 113), font=f_sub)
            y = 285

        has_img = "image_key" in spec and spec["image_key"] in assets
        if has_img:
            y_b = 195
            for b in spec["bullets"]:
                for line in textwrap.wrap(f"•  {b}", width=96):
                    draw.text((100, y_b), line, fill=(51, 65, 85), font=f_bullet_sm)
                    y_b += 34
                y_b += 8
            fig_im = Image.open(assets[spec["image_key"]]).convert("RGB")
            fig_im.thumbnail((1680, 560), Image.Resampling.LANCZOS)
            fx = (1920 - fig_im.width) // 2
            fy = max(y_b + 16, 415)
            # Subtle border box
            draw.rectangle([fx - 6, fy - 6, fx + fig_im.width + 6, fy + fig_im.height + 6], outline=(214, 211, 205), width=2, fill=(255, 255, 255))
            img.paste(fig_im, (fx, fy))
        else:
            if not is_dark:
                draw.rounded_rectangle([95, y, 1825, 940], radius=18, fill=(255, 255, 255), outline=(214, 211, 205), width=2)
                draw.rectangle([95, y, 1825, y + 6], fill=(180, 83, 9))
            y_b = y + 52
            for b in spec["bullets"]:
                for line in textwrap.wrap(f"▸  {b}", width=74):
                    draw.text((140, y_b), line, fill=(255, 255, 255) if is_dark else (30, 58, 95), font=f_bullet)
                    y_b += 42
                y_b += 26

        # Footer divider + AetherMed attribution
        draw.line([(100, 995), (1820, 995)], fill=(70, 100, 138) if is_dark else (214, 211, 205), width=2)
        draw.text(
            (100, 1012),
            "Developed by AetherMed  |  linkedin.com/company/aethermedai",
            fill=(203, 213, 225) if is_dark else (82, 96, 113),
            font=f_foot,
        )
        draw.text(
            (1680, 1012),
            f"Slide {spec['num']} / {len(SLIDES_SPEC)}",
            fill=(253, 230, 138) if is_dark else (180, 83, 9),
            font=f_foot,
        )

        out = FRAMES_DIR / f"slide_{spec['num']:02d}.png"
        img.save(out)
        paths.append(out)
    return paths


def render_narrated_videos(frame_paths: List[Path]) -> Tuple[Path, Path]:
    """Synthesize spoken voiceover via macOS `say` and compile Full-HD 1080p MP4 videos via ffmpeg."""
    ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
    segment_paths: List[Path] = []
    teaser_segments: List[Path] = []

    for spec, frame in zip(SLIDES_SPEC, frame_paths):
        idx = spec["num"]
        aiff_path = AUDIO_DIR / f"slide_{idx:02d}.aiff"
        m4a_path = AUDIO_DIR / f"slide_{idx:02d}.m4a"
        seg_path = AUDIO_DIR / f"seg_{idx:02d}.mp4"

        # 1. Generate spoken narration (macOS Samantha voice)
        subprocess.run(
            ["/usr/bin/say", "-v", "Samantha", "-r", "185", "-o", str(aiff_path), spec["narration"]],
            check=True,
        )
        # Convert AIFF -> AAC M4A
        subprocess.run(
            ["/usr/bin/afconvert", "-f", "m4af", "-d", "aac", str(aiff_path), str(m4a_path)],
            check=True,
        )
        # 2. Mux still 1080p frame + voiceover into clean H.264/AAC MP4 segment (+0.6s breathing pad)
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-loop", "1",
                "-i", str(frame),
                "-i", str(m4a_path),
                "-c:v", "libx264",
                "-tune", "stillimage",
                "-pix_fmt", "yuv420p",
                "-r", "24",
                "-c:a", "aac",
                "-b:a", "128k",
                "-af", "apad=pad_dur=0.6",
                "-shortest",
                str(seg_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        segment_paths.append(seg_path)
        if spec.get("teaser"):
            teaser_segments.append(seg_path)

    def _concat(segs: List[Path], out_mp4: Path) -> Path:
        list_file = AUDIO_DIR / f"{out_mp4.stem}_concat.txt"
        list_file.write_text("\n".join(f"file '{p.resolve()}'" for p in segs) + "\n", encoding="utf-8")
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(list_file),
                "-c", "copy",
                "-movflags", "+faststart",
                str(out_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return out_mp4

    full_mp4 = _concat(segment_paths, OUT_DIR / "CausalPharm_AetherMed_Workshop.mp4")
    teaser_mp4 = _concat(teaser_segments, OUT_DIR / "CausalPharm_AetherMed_Teaser.mp4")
    return full_mp4, teaser_mp4


if __name__ == "__main__":
    assets = generate_visual_assets()
    pptx = build_pptx(assets)
    frames = render_hd_slide_frames(assets)
    full_vid, teaser_vid = render_narrated_videos(frames)
    print(f"PPTX:   {pptx} ({pptx.stat().st_size / 1024:.1f} KB)")
    print(f"FULL:   {full_vid} ({full_vid.stat().st_size / (1024*1024):.2f} MB)")
    print(f"TEASER: {teaser_vid} ({teaser_vid.stat().st_size / (1024*1024):.2f} MB)")
