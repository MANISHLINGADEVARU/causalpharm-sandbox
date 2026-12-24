"""Mechanistic causal DAG linking off-target engagement to transcriptomic & clinical toxicity.

Grounded in LINCS L1000 landmark genes, Tahoe-100M cellular perturbation signatures,
and KEGG / Reactome toxicity pathways across cardiac (iPSC-CM) and hepatic (HepG2) contexts.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class PathwayCascadeSpec:
    off_target: str
    relevant_cell_lines: List[str]
    upstream_regulator: str
    pathway_id: str
    pathway_name: str
    up_genes: List[str]
    down_genes: List[str]
    toxicity_phenotype: str
    clinical_risk_mechanism: str


CAUSAL_CASCADES: Dict[str, PathwayCascadeSpec] = {
    "hERG": PathwayCascadeSpec(
        off_target="hERG",
        relevant_cell_lines=["iPSC-CM", "AC16", "H9c2", "cardiomyocyte"],
        upstream_regulator="KCNH2 delayed-rectifier IKr potassium current & calcineurin/NFAT calcium cycling",
        pathway_id="KEGG:hsa04261",
        pathway_name="Adrenergic signaling & cardiac repolarization (IKr / QT prolongation)",
        up_genes=["NPPA", "NPPB", "ATF3", "DDIT3", "HMOX1", "CACNA1C"],
        down_genes=["KCNH2", "KCNQ1", "SCN5A", "ATP2A2", "RYR2"],
        toxicity_phenotype="QT interval prolongation & Torsades de Pointes arrhythmia risk",
        clinical_risk_mechanism=(
            "Direct KCNH2 (hERG) pore block suppresses IKr repolarizing current, prolonging action "
            "potential duration (APD90), triggering early afterdepolarizations (EADs) and compensatory "
            "natriuretic peptide (NPPA/NPPB) + calcium-handling transcriptional remodeling."
        ),
    ),
    "CYP3A4": PathwayCascadeSpec(
        off_target="CYP3A4",
        relevant_cell_lines=["HepG2", "HepaRG", "PHH", "hepatocyte"],
        upstream_regulator="PXR (NR1I2) / CAR (NR1I3) xenobiotic clearance & Keap1-Nrf2 oxidative axis",
        pathway_id="KEGG:hsa00982",
        pathway_name="Drug metabolism - cytochrome P450 & xenobiotic oxidative stress",
        up_genes=["HMOX1", "NQO1", "GCLM", "TXNRD1", "SQSTM1", "CYP3A4"],
        down_genes=["ALB", "HNF4A", "SLCO1B1", "UGT1A1", "CYP2C9"],
        toxicity_phenotype="Drug-drug interaction (DDI) & reactive-metabolite hepatotoxicity (DILI)",
        clinical_risk_mechanism=(
            "Mechanism-based or tight competitive inhibition of CYP3A4 impairs hepatic first-pass clearance, "
            "elevates electrophilic ROS burden, activates Keap1-Nrf2 antioxidant genes (HMOX1, NQO1, GCLM), "
            "and represses HNF4A-driven hepatocyte identity (ALB, SLCO1B1)."
        ),
    ),
    "CYP2D6": PathwayCascadeSpec(
        off_target="CYP2D6",
        relevant_cell_lines=["HepG2", "HepaRG", "PHH", "hepatocyte"],
        upstream_regulator="Hepatic xenobiotic monooxygenase clearance & ER unfolded protein response (PERK/ATF4)",
        pathway_id="KEGG:hsa04141",
        pathway_name="Protein processing in endoplasmic reticulum & metabolic clearance stress",
        up_genes=["DDIT3", "ATF4", "HSPA5", "TRIB3", "ASNS", "GDF15"],
        down_genes=["CYP2D6", "HNF4A", "PCK1", "APOB"],
        toxicity_phenotype="Metabolic DDI & ER-stress-mediated hepatocellular injury",
        clinical_risk_mechanism=(
            "CYP2D6 inhibition produces poor-metabolizer phenocopying and intracellular parent-drug accumulation, "
            "inducing PERK/ATF4/CHOP (DDIT3) ER stress and mitochondrial integrated stress marker GDF15."
        ),
    ),
    "Nav1.5": PathwayCascadeSpec(
        off_target="Nav1.5",
        relevant_cell_lines=["iPSC-CM", "AC16", "cardiomyocyte"],
        upstream_regulator="SCN5A fast inward sodium current (INa) & cardiac conduction velocity",
        pathway_id="KEGG:hsa05412",
        pathway_name="Arrhythmogenic cardiac conduction & ion-channel depolarization arrest",
        up_genes=["EGR1", "FOS", "MYH7", "GDF15", "CDKN1A"],
        down_genes=["SCN5A", "GJA1", "KCNJ2", "MYH6"],
        toxicity_phenotype="QRS widening, conduction block & ventricular arrhythmia",
        clinical_risk_mechanism=(
            "Inhibition of SCN5A (Nav1.5) slows Phase 0 upstroke velocity (dV/dt max), downregulates "
            "connexin-43 (GJA1) gap-junction coupling, and triggers immediate-early stress signaling."
        ),
    ),
    "HepG2": PathwayCascadeSpec(
        off_target="HepG2",
        relevant_cell_lines=["HepG2", "HepaRG", "PHH", "hepatocyte"],
        upstream_regulator="BSEP (ABCB11) bile-acid efflux & mitochondrial Complex I/III electron transport",
        pathway_id="KEGG:hsa04976",
        pathway_name="Bile secretion disruption, cholestatic stress & mitochondrial apoptosis",
        up_genes=["DDIT3", "GDF15", "ATF3", "BAX", "BBC3", "CDKN1A", "SESN2"],
        down_genes=["ABCB11", "NR1H4", "PPARGC1A", "CPT1A", "ALB"],
        toxicity_phenotype="Cholestatic liver injury, mitochondrial depolarization & hepatocellular apoptosis",
        clinical_risk_mechanism=(
            "Dual inhibition of BSEP (ABCB11) and mitochondrial oxidative phosphorylation causes intracellular "
            "bile-salt accumulation, collapse of FXR (NR1H4) / PGC-1alpha (PPARGC1A) homeostasis, and "
            "pro-apoptotic activation of CHOP (DDIT3), PUMA (BBC3), and BAX."
        ),
    ),
}

# Tissue-sensitivity multipliers: how strongly each off-target manifests in a given cell line
CELL_LINE_SENSITIVITY: Dict[str, Dict[str, float]] = {
    "HepG2": {"HepG2": 1.25, "CYP3A4": 1.15, "CYP2D6": 1.05, "hERG": 0.25, "Nav1.5": 0.20},
    "HepaRG": {"HepG2": 1.20, "CYP3A4": 1.25, "CYP2D6": 1.15, "hERG": 0.20, "Nav1.5": 0.15},
    "iPSC-CM": {"hERG": 1.35, "Nav1.5": 1.25, "HepG2": 0.45, "CYP3A4": 0.20, "CYP2D6": 0.20},
    "A549": {"HepG2": 0.85, "CYP3A4": 0.65, "CYP2D6": 0.60, "hERG": 0.35, "Nav1.5": 0.30},
    "MCF7": {"HepG2": 0.85, "CYP3A4": 0.60, "CYP2D6": 0.65, "hERG": 0.35, "Nav1.5": 0.30},
}
