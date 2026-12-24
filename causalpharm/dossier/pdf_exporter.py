"""Pharmacist & Preclinical Drug Safety Review PDF Report Generator.

Produces a clean, publication-grade multi-page PDF (`dossier.pdf`) containing ONLY
clinical, pharmacological, medicinal chemistry, ADMET, off-target safety, human tissue
pathway, and phenotypic screening outputs for pharmacist / preclinical safety review.
Excludes all backend MCP server telemetry, execution logs, and developer diagnostics.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import List
from xml.sax.saxutils import escape

from rdkit import Chem
from rdkit.Chem import Draw
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from causalpharm.schemas import CounterfactualDossier

NAVY = colors.HexColor("#1E3A5F")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#526071")
SKY = colors.HexColor("#B45309")
LIGHT_BG = colors.HexColor("#FAF9F6")
BORDER = colors.HexColor("#D6D3CD")
GREEN = colors.HexColor("#15803D")
AMBER = colors.HexColor("#B45309")
RED = colors.HexColor("#B91C1C")


def _mol_png_flowable(smiles: str, width_in: float = 2.1, height_in: float = 1.35) -> RLImage | Paragraph:
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return Paragraph("<i>Structure unavailable</i>", getSampleStyleSheet()["Normal"])
    pil_img = Draw.MolToImage(mol, size=(460, 300))
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    buf.seek(0)
    return RLImage(buf, width=width_in * inch, height=height_in * inch)


def _clinical_disposition(final_status: str) -> str:
    if final_status == "CONVERGED_SAFE_CANDIDATE":
        return "RECOMMENDED FOR WET-LAB SYNTHESIS & PRECLINICAL ADVANCEMENT"
    if final_status == "PARTIALLY_IMPROVED":
        return "IMPROVED PROFILE — ADDITIONAL SAFETY OPTIMIZATION RECOMMENDED"
    return "DO NOT ADVANCE — UNRESOLVED SYSTEMIC TOXICITY LIABILITY"


def render_pdf_dossier(dossier: CounterfactualDossier, output_path: str | Path) -> Path:
    """Render a pharmacist-focused preclinical safety & efficacy review PDF."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out),
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"Preclinical Drug Safety & Efficacy Review - {dossier.dossier_id}",
        author="CausalPharm Preclinical Safety Review System",
    )

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle(
        "CPTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=17.5, textColor=colors.white, alignment=0, leading=21
    )
    s_kicker = ParagraphStyle(
        "CPKicker", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=colors.HexColor("#7dd3fc"), leading=11
    )
    s_sub = ParagraphStyle(
        "CPSub", parent=styles["Normal"], fontName="Helvetica", fontSize=9.2, textColor=colors.HexColor("#cbd5e1"), leading=13
    )
    s_h2 = ParagraphStyle(
        "CPH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, textColor=NAVY, spaceBefore=12, spaceAfter=6
    )
    s_h3 = ParagraphStyle(
        "CPH3", parent=styles["Heading3"], fontName="Helvetica-Bold", fontSize=10, textColor=SKY, spaceBefore=9, spaceAfter=4
    )
    s_body = ParagraphStyle(
        "CPBody", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=SLATE, leading=13
    )
    s_small = ParagraphStyle(
        "CPSmall", parent=styles["Normal"], fontName="Helvetica", fontSize=8, textColor=SLATE, leading=11.5
    )
    s_mono = ParagraphStyle(
        "CPMono", parent=styles["Normal"], fontName="Courier", fontSize=7.5, textColor=NAVY, leading=10.5
    )

    story: List = []
    usable_w = letter[0] - 1.3 * inch

    # --- Header Banner ---
    disposition = _clinical_disposition(dossier.final_status)
    banner_table = Table(
        [
            [Paragraph("PHARMACIST &amp; PRECLINICAL SAFETY REVIEW DOSSIER", s_kicker)],
            [Paragraph(f"{escape(dossier.primary_target_name)} — {escape(dossier.dossier_id)}", s_title)],
            [
                Paragraph(
                    f"Indication: {escape(dossier.disease_indication)}<br/>"
                    f"Clinical Disposition: <b>{escape(disposition)}</b>  |  Date: {escape(dossier.created_at[:10])}",
                    s_sub,
                )
            ],
        ],
        colWidths=[usable_w],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("TOPPADDING", (0, 1), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 10))

    # --- Clinical KPI Summary Strip (Strictly Pharmacological Metrics) ---
    init_rec = dossier.iterations[0]
    best_rec = max(dossier.iterations, key=lambda r: r.composite_safety_efficacy_score)
    best_cp_risk = best_rec.cell_painting.overall_phenotypic_risk.value if best_rec.cell_painting else "N/A"

    kpi_data = [
        [
            Paragraph("<b>SAFETY &amp; EFFICACY SCORE</b>", s_small),
            Paragraph("<b>PRIMARY TARGET POTENCY</b>", s_small),
            Paragraph("<b>OFF-TARGET SAFETY MARGIN</b>", s_small),
            Paragraph("<b>ADMET &amp; CELLULAR SAFETY</b>", s_small),
        ],
        [
            Paragraph(
                f"<b>{best_rec.composite_safety_efficacy_score:.1f} / 100</b><br/>"
                f"<font size=7.5 color='#64748b'>Improved from {init_rec.composite_safety_efficacy_score:.1f} ({dossier.total_iterations} cycles)</font>",
                s_body,
            ),
            Paragraph(
                f"<b>Kd = {best_rec.docking.primary_affinity.kd_nM} nM</b><br/>"
                f"<font size=7.5 color='#64748b'>pIC50 {best_rec.docking.primary_affinity.pic50} | Confidence {best_rec.docking.primary_affinity.iptm_confidence}</font>",
                s_body,
            ),
            Paragraph(
                f"<b>{best_rec.docking.min_selectivity_ratio}x Margin</b><br/>"
                f"<font size=7.5 color='#64748b'>Initial: {init_rec.docking.min_selectivity_ratio}x (target &gt;=10x)</font>",
                s_body,
            ),
            Paragraph(
                f"<b>{escape(best_cp_risk)} Phenotypic Risk</b><br/>"
                f"<font size=7.5 color='#64748b'>QED {best_rec.admet.qed} | SA {best_rec.admet.sa_score} | BBB {escape(best_rec.admet.bbb_permeability)}</font>",
                s_body,
            ),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[usable_w / 4.0] * 4)
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 10))

    # --- 1. Executive Clinical Summary ---
    story.append(Paragraph("1. Executive Pharmacist Review &amp; Clinical Summary", s_h2))
    story.append(Paragraph(escape(dossier.executive_summary), s_body))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"<b>Starting Lead SMILES:</b> {escape(dossier.initial_smiles)}", s_mono))
    story.append(
        Paragraph(
            f"<b>Recommended Lead SMILES:</b> {escape(dossier.final_recommended_smiles or 'None Recommended')}",
            s_mono,
        )
    )

    # --- 2. Ranked Candidate Comparison ---
    story.append(Paragraph("2. Candidate Optimization &amp; Safety Comparison", s_h2))
    rc_rows = [
        ["Rank", "Candidate", "Verdict", "Score", "Primary Kd", "Safety Margin", "QED", "SA", "cLogP", "TPSA", "Cellular Risk"]
    ]
    for c in dossier.ranked_candidates:
        rc_rows.append(
            [
                f"#{c['rank']}",
                c["candidate_name"],
                c["decision"],
                f"{c['composite_score']:.1f}",
                f"{c['primary_kd_nM']} nM",
                f"{c['min_selectivity_x']}x",
                str(c["qed"]),
                str(c["sa_score"]),
                str(c["clogp"]),
                str(c["tpsa"]),
                c["phenotypic_risk"],
            ]
        )
    rc_table = Table(
        rc_rows,
        colWidths=[0.42 * inch, 0.92 * inch, 0.78 * inch, 0.48 * inch, 0.72 * inch, 0.78 * inch, 0.45 * inch, 0.40 * inch, 0.46 * inch, 0.49 * inch, 0.80 * inch],
        repeatRows=1,
    )
    rc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ALIGN", (3, 1), (9, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(rc_table)

    # --- 3. Pharmacology, Toxicology & Medicinal Chemistry Review ---
    story.append(Paragraph("3. Detailed Pharmacology, Toxicology &amp; Medicinal Chemistry Review", s_h2))

    for rec in dossier.iterations:
        story.append(
            Paragraph(
                f"Cycle {rec.iteration}: {escape(rec.candidate_name)} — "
                f"<b>{escape(rec.decision)}</b> (Safety &amp; Efficacy Score: {rec.composite_safety_efficacy_score}/100)",
                s_h3,
            )
        )

        mol_img = _mol_png_flowable(rec.smiles, width_in=2.1, height_in=1.35)
        right_parts = [
            f"<b>Molecular Formula:</b> {escape(rec.admet.molecular_formula)} &nbsp;|&nbsp; <b>MW:</b> {rec.admet.molecular_weight} Da",
            f"<b>Physicochemical &amp; ADMET:</b> QED {rec.admet.qed} | SA Score {rec.admet.sa_score} | cLogP {rec.admet.clogp} | TPSA {rec.admet.tpsa} A² | BBB {escape(rec.admet.bbb_permeability)} (CNS MPO {rec.admet.cns_mpo_score}) | Lipinski Violations: {rec.admet.lipinski_violations}",
            f"<b>Synthetic Feasibility:</b> Estimated {rec.admet.retrosynthetic_steps} retrosynthetic steps",
        ]
        if rec.admet.structural_alerts:
            alert_list = ", ".join(f"{a.alert_type}: {a.description}" for a in rec.admet.structural_alerts)
            right_parts.append(f"<b>Structural Alerts:</b> <font color='#dc2626'>{escape(alert_list)}</font>")
        else:
            right_parts.append("<b>Structural Alerts:</b> None (PAINS &amp; Brenk clean)")

        if rec.modification_applied:
            m = rec.modification_applied
            right_parts.append(
                f"<b>Medicinal Chemistry Modification:</b> {escape(m.rule_name)} "
                f"(dLogP {m.delta_clogp:+.2f}, dTPSA {m.delta_tpsa:+.1f} A²) — {escape(m.rationale)}"
            )
        if rec.bottlenecks:
            right_parts.append(
                "<b>Identified Clinical / Synthetic Liabilities:</b> "
                + "; ".join(escape(b) for b in rec.bottlenecks)
            )
        else:
            right_parts.append(
                "<b><font color='#059669'>Pharmacological Verdict: Meets all primary potency, off-target selectivity (&gt;=10x), hepatic/cardiac pathway safety, and cellular viability criteria.</font></b>"
            )

        overview_tbl = Table(
            [[mol_img, Paragraph("<br/>".join(right_parts), s_small)]],
            colWidths=[2.3 * inch, usable_w - 2.3 * inch],
        )
        overview_tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("BACKGROUND", (0, 0), (0, 0), colors.white),
                    ("BACKGROUND", (1, 0), (1, 0), LIGHT_BG),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(overview_tbl)
        story.append(Spacer(1, 5))

        # Cardiac & Hepatic Off-Target Safety Panel
        p = rec.docking.primary_affinity
        aff_rows = [["Receptor / Enzyme", "UniProt", "Predicted Kd (nM)", "pIC50", "Selectivity Margin", "Clinical Safety Gate"]]
        aff_rows.append([f"{p.target_name} (Primary Target)", "—", str(p.kd_nM), str(p.pic50), "1.0x (Reference)", "PRIMARY TARGET"])
        for ot in rec.docking.off_target_affinities:
            aff_rows.append(
                [
                    ot.target_name,
                    ot.uniprot_id or "—",
                    str(ot.kd_nM),
                    str(ot.pic50),
                    f"{ot.selectivity_ratio}x",
                    "LIABILITY (<10x)" if ot.selectivity_flag else "SAFE (>=10x)",
                ]
            )
        aff_tbl = Table(
            aff_rows,
            colWidths=[1.85 * inch, 0.78 * inch, 1.15 * inch, 0.65 * inch, 1.12 * inch, 1.15 * inch],
            repeatRows=1,
        )
        aff_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SLATE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(aff_tbl)
        story.append(Spacer(1, 5))

        # Human Tissue Pathway Toxicology (HepG2 & iPSC-CM)
        for tx in rec.transcriptomics:
            up_str = ", ".join(f"{g.gene_symbol} (+{g.log2fc})" for g in tx.upregulated_genes[:5]) or "None"
            dn_str = ", ".join(f"{g.gene_symbol} ({g.log2fc})" for g in tx.downregulated_genes[:5]) or "None"
            pw_str = "; ".join(f"{pw.pathway_id} {pw.pathway_name}" for pw in tx.disrupted_pathways[:2]) or "Homeostatic — no toxicity pathway activated"
            story.append(
                Paragraph(
                    f"<b>Human Tissue Safety Model — {escape(tx.cell_line)} ({tx.dose_uM} uM, {tx.timepoint_hours}h) | Toxicity Risk: {escape(tx.toxicity_risk_level.value)}</b><br/>"
                    f"<i>Disrupted Pathways:</i> {escape(pw_str)}<br/>"
                    f"<i>Biomarker Shifts:</i> Upregulated [{escape(up_str)}] &nbsp;|&nbsp; Downregulated [{escape(dn_str)}]<br/>"
                    f"<i>Clinical Mechanism:</i> {escape(tx.mechanistic_rationale)}",
                    s_small,
                )
            )
            story.append(Spacer(1, 3))

        # Cellular Phenotypic Morphology (Cell Painting)
        if rec.cell_painting:
            cp = rec.cell_painting
            ch_str = " | ".join(f"{ch.channel}: {ch.z_score:+.2f} ({ch.status})" for ch in cp.channels)
            story.append(
                Paragraph(
                    f"<b>Cellular Phenotypic Screening ({escape(cp.overall_phenotypic_risk.value)} Risk):</b> "
                    f"Mitochondrial Stress {cp.mitochondrial_stress_prob * 100:.0f}% | "
                    f"ER Stress {cp.er_stress_prob * 100:.0f}% | "
                    f"Cytoskeletal Disruption {cp.cytoskeletal_disruption_prob * 100:.0f}% | "
                    f"Apoptosis {cp.apoptosis_prob * 100:.0f}%.<br/>"
                    f"<font color='#64748b'>Channel Z-Scores: {escape(ch_str)}</font>",
                    s_small,
                )
            )
            story.append(Spacer(1, 7))

    # --- 4. Pharmacist Review Checklist & Preclinical Next Steps ---
    story.append(Paragraph("4. Preclinical Validation Plan &amp; Pharmacist Sign-Off", s_h2))
    checklist_items = [
        "1. <b>Cardiac Safety Confirmation:</b> Verify predicted hERG (KCNH2) and Nav1.5 (SCN5A) selectivity margin via automated patch-clamp electrophysiology (target IC50 &gt; 10 uM / &gt;=30x free Cmax).",
        "2. <b>Hepatic Clearance &amp; DDI Panel:</b> Confirm CYP3A4 / CYP2D6 reversible and time-dependent inhibition alongside BSEP (ABCB11) bile-acid efflux in primary human hepatocytes.",
        "3. <b>In Vitro Cytotoxicity &amp; Mitochondrial Assay:</b> Run HepG2 glucose/galactose mitochondrial toxicity and high-content Cell Painting confirmation at 0.1–30 uM.",
        "4. <b>Medicinal Chemistry &amp; Scale-Up:</b> Confirm retrosynthetic building-block availability and verify aqueous solubility, plasma protein binding, and metabolic stability (t1/2) prior to in vivo PK.",
    ]
    for item in checklist_items:
        story.append(Paragraph(item, s_small))
        story.append(Spacer(1, 3))

    story.append(Spacer(1, 8))
    signoff_tbl = Table(
        [
            [
                Paragraph("<b>Reviewing Pharmacist / Safety Lead:</b> _______________________", s_small),
                Paragraph("<b>Clinical Disposition:</b>  [  ] Approve   [  ] Hold   [  ] Redesign", s_small),
            ],
            [
                Paragraph("<b>Signature &amp; Credentials:</b> ________________________________", s_small),
                Paragraph("<b>Review Date:</b> ________________________", s_small),
            ],
        ],
        colWidths=[usable_w * 0.52, usable_w * 0.48],
    )
    signoff_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(signoff_tbl)
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Developed by AetherMed</b> &nbsp;|&nbsp; LinkedIn: https://www.linkedin.com/company/aethermedai/<br/>"
            "<i>Disclaimer: Generated for preclinical computational research and safety de-risking prior to wet-lab synthesis. All computational predictions require experimental wet-lab validation.</i>",
            ParagraphStyle("CPDisc", parent=s_small, fontSize=7.2, textColor=MUTED),
        )
    )

    doc.build(story)
    return out
