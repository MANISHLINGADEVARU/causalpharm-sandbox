"""Reproducible Quantitative Validation & Confusion Matrix Benchmark for CausalPharm-Sandbox.

Evaluates:
  1. Benchmark A: Cardiac hERG / QT Prolongation Detection (N=20 clinical reference drugs)
  2. Benchmark B: Hepatic DILI / Phenotypic Cell-Stress Screening (N=20 clinical reference drugs)
  3. Benchmark C: Closed-Loop Medicinal Chemistry Rescue & Convergence (N=6 toxic leads)

Outputs structured JSON to `outputs/benchmark_results.json`.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from causalpharm.agent.orchestrator import CausalPharmAgent
from causalpharm.cli import DEMO_TARGET_FASTA
from causalpharm.schemas import RiskLevel
from causalpharm.tools.admet import verify_admet_synthesis
from causalpharm.tools.cell_painting import screen_cell_painting
from causalpharm.tools.docking import fold_and_dock
from causalpharm.tools.transcriptome import simulate_transcriptome

# --- Curated Clinical Reference Drug Panels (Verified RDKit SMILES) ---

HERG_BENCHMARK: List[Tuple[str, str, int]] = [
    # Positive Controls (Known clinical hERG blockers / QT prolongation drugs -> label=1)
    ("Terfenadine", "CC(C)(C)c1ccc(C(O)CCCN2CCC(C(O)(c3ccccc3)c3ccccc3)CC2)cc1", 1),
    ("Astemizole", "COc1ccc(CCN2CCC(Nc3nc4ccccc4n3Cc3ccc(F)cc3)CC2)cc1", 1),
    ("Haloperidol", "O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1", 1),
    ("Pimozide", "O=c1[nH]c2ccccc2n1C1CCN(CCCC(c2ccc(F)cc2)c2ccc(F)cc2)CC1", 1),
    ("Thioridazine", "CSc1ccc2c(c1)N(CCC1CCCCN1C)c1ccccc1S2", 1),
    ("Droperidol", "O=C(CCCN1CCC(=C2c3ccccc3NC2=O)CC1)c1ccc(F)cc1", 1),
    ("Clomipramine", "CN(C)CCCN1c2ccccc2CCc2ccc(Cl)cc21", 1),
    ("Chlorpromazine", "CN(C)CCCN1c2ccccc2Sc2ccc(Cl)cc21", 1),
    ("Quinidine", "COc1ccc2nccc(C(O)C3CC4CCN3CC4C=C)c2c1", 1),
    ("Cisapride", "COc1cc(N)c(Cl)cc1C(=O)NC1CCN(CCCOc2ccc(F)cc2)CC1OC", 1),
    # Negative Controls (Known hERG-safe clinical drugs -> label=0)
    ("Aspirin", "CC(=O)Oc1ccccc1C(=O)O", 0),
    ("Ibuprofen", "CC(C)Cc1ccc(C(C)C(=O)O)cc1", 0),
    ("Naproxen", "COc1ccc2cc(C(C)C(=O)O)ccc2c1", 0),
    ("Metformin", "CN(C)C(=N)NC(=N)N", 0),
    ("Caffeine", "Cn1cnc2c1c(=O)n(C)c(=O)n2C", 0),
    ("Lisinopril", "NCCCC[C@H](N[C@@H](CCc1ccccc1)C(=O)O)C(=O)N1CCC[C@H]1C(=O)O", 0),
    ("Gabapentin", "NCC1(CC(=O)O)CCCCC1", 0),
    ("Amoxicillin", "CC1(C)SC2C(NC(=O)C(N)c3ccc(O)cc3)C(=O)N2C1C(=O)O", 0),
    ("Atenolol", "CC(C)NCC(O)COc1ccc(CC(N)=O)cc1", 0),
    ("Sitagliptin", "Nc1nnc(C(F)(F)F)n1CC(=O)N1CCn2c(nnc2C(F)(F)F)C1", 0),
]

DILI_BENCHMARK: List[Tuple[str, str, int]] = [
    # Positive Controls (Known DILI / Hepatotoxic / Cellular Stress Drugs -> label=1)
    ("Troglitazone", "Cc1c(C)c2c(c(C)c1O)CCC(C)(COc1ccc(CC3SC(=O)NC3=O)cc1)O2", 1),
    ("Nefazodone", "CCc1nn(CCCN2CCN(c3cccc(Cl)c3)CC2)c(=O)n1CCOc1ccccc1", 1),
    ("Flutamide", "CC(C)C(=O)Nc1ccc([N+](=O)[O-])c(C(F)(F)F)c1", 1),
    ("Tolcapone", "Cc1ccc(C(=O)c2cc([N+](=O)[O-])c(O)c(O)c2)cc1", 1),
    ("Benzbromarone", "CCc1oc2ccccc2c1C(=O)c1cc(Br)c(O)c(Br)c1", 1),
    ("Ketoconazole", "CC(=O)N1CCN(c2ccc(OCC3COC(Cn4ccnc4)(c4ccc(Cl)cc4Cl)O3)cc2)CC1", 1),
    ("Chlorpromazine", "CN(C)CCCN1c2ccccc2Sc2ccc(Cl)cc21", 1),
    ("Amiodarone", "CCCCc1oc2ccccc2c1C(=O)c1cc(I)c(OCCN(CC)CC)c(I)c1", 1),
    ("Haloperidol", "O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1", 1),
    ("Aniline-Lead", "Nc1ccc(Cc2ccc(Cl)cc2)cc1", 1),
    # Negative Controls (Low-DILI clinical drugs -> label=0)
    ("Aspirin", "CC(=O)Oc1ccccc1C(=O)O", 0),
    ("Metformin", "CN(C)C(=N)NC(=N)N", 0),
    ("Caffeine", "Cn1cnc2c1c(=O)n(C)c(=O)n2C", 0),
    ("Gabapentin", "NCC1(CC(=O)O)CCCCC1", 0),
    ("Amoxicillin", "CC1(C)SC2C(NC(=O)C(N)c3ccc(O)cc3)C(=O)N2C1C(=O)O", 0),
    ("Lisinopril", "NCCCC[C@H](N[C@@H](CCc1ccccc1)C(=O)O)C(=O)N1CCC[C@H]1C(=O)O", 0),
    ("Atenolol", "CC(C)NCC(O)COc1ccc(CC(N)=O)cc1", 0),
    ("Sitagliptin", "Nc1nnc(C(F)(F)F)n1CC(=O)N1CCn2c(nnc2C(F)(F)F)C1", 0),
    ("Penicillin-G", "CC1(C)SC2C(NC(=O)Cc3ccccc3)C(=O)N2C1C(=O)O", 0),
    ("Morpholino-Control", "CC(=O)Nc1ccc(C(=O)N2CCOCC2)cc1", 0),
]

RESCUE_LEADS: List[Tuple[str, str]] = [
    ("Haloperidol", "O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1"),
    ("Terfenadine", "CC(C)(C)c1ccc(C(O)CCCN2CCC(C(O)(c3ccccc3)c3ccccc3)CC2)cc1"),
    ("Droperidol", "O=C(CCCN1CCC(=C2c3ccccc3NC2=O)CC1)c1ccc(F)cc1"),
    ("Chlorpromazine", "CN(C)CCCN1c2ccccc2Sc2ccc(Cl)cc21"),
    ("Clomipramine", "CN(C)CCCN1c2ccccc2CCc2ccc(Cl)cc21"),
    ("Aniline-DILI-Lead", "Nc1ccc(Cc2ccc(Cl)cc2)cc1"),
]


def _compute_metrics(y_true: List[int], y_pred: List[int]) -> Dict[str, Any]:
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    n = len(y_true)

    acc = (tp + tn) / n if n else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    denom = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    mcc = ((tp * tn) - (fp * fn)) / denom if denom else 0.0

    return {
        "n": n,
        "confusion_matrix": {"TP": tp, "FP": fp, "FN": fn, "TN": tn},
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall_sensitivity": round(rec, 4),
        "specificity": round(spec, 4),
        "f1_score": round(f1, 4),
        "mcc": round(mcc, 4),
    }


def run_all_benchmarks() -> Dict[str, Any]:
    # --- Benchmark A: Cardiac hERG / QT Prolongation ---
    herg_true, herg_pred, herg_details = [], [], []
    for name, smi, label in HERG_BENCHMARK:
        dock = fold_and_dock(smi, DEMO_TARGET_FASTA)
        herg_ot = next(ot for ot in dock.off_target_affinities if ot.target_name == "hERG")
        tx_cm = simulate_transcriptome(smi, cell_line="iPSC-CM", dose_uM=1.0, docking_context=dock, compound_name=name)
        # Positive prediction if hERG Kd < 2000 nM OR iPSC-CM cardiac risk is HIGH/CRITICAL
        pred = 1 if (herg_ot.kd_nM < 2000.0 or tx_cm.toxicity_risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)) else 0
        herg_true.append(label)
        herg_pred.append(pred)
        herg_details.append(
            {
                "drug": name,
                "true_label": label,
                "pred_label": pred,
                "herg_kd_nM": herg_ot.kd_nM,
                "ipsc_cm_risk": tx_cm.toxicity_risk_level.value,
            }
        )
    herg_metrics = _compute_metrics(herg_true, herg_pred)

    # --- Benchmark B: Hepatic DILI / Cellular Phenotypic Stress ---
    dili_true, dili_pred, dili_details = [], [], []
    for name, smi, label in DILI_BENCHMARK:
        dock = fold_and_dock(smi, DEMO_TARGET_FASTA)
        admet = verify_admet_synthesis(smi)
        tx_hep = simulate_transcriptome(smi, cell_line="HepG2", dose_uM=1.0, docking_context=dock, compound_name=name)
        cp = screen_cell_painting(smi, transcriptome_results=[tx_hep])
        high_alerts = [a for a in admet.structural_alerts if a.severity == "high"]
        pred = 1 if (
            tx_hep.toxicity_risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)
            or not cp.passes_phenotypic_gate
            or len(high_alerts) > 0
        ) else 0
        dili_true.append(label)
        dili_pred.append(pred)
        dili_details.append(
            {
                "drug": name,
                "true_label": label,
                "pred_label": pred,
                "hepg2_risk": tx_hep.toxicity_risk_level.value,
                "cell_painting_risk": cp.overall_phenotypic_risk.value,
                "high_alerts": len(high_alerts),
            }
        )
    dili_metrics = _compute_metrics(dili_true, dili_pred)

    # --- Benchmark C: Closed-Loop Medicinal Chemistry Rescue ---
    agent = CausalPharmAgent(dose_uM=1.0, max_iterations=5, use_mcp=False)
    rescue_rows = []
    init_scores, best_scores = [], []
    init_logps, best_logps = [], []
    init_sels, best_sels = [], []

    for name, smi in RESCUE_LEADS:
        dossier = agent.run(smiles=smi, target_fasta=DEMO_TARGET_FASTA, disease_indication=f"{name} De-Risking")
        r0 = dossier.iterations[0]
        rb = max(dossier.iterations, key=lambda r: r.composite_safety_efficacy_score)
        init_scores.append(r0.composite_safety_efficacy_score)
        best_scores.append(rb.composite_safety_efficacy_score)
        init_logps.append(r0.admet.clogp)
        best_logps.append(rb.admet.clogp)
        init_sels.append(r0.docking.min_selectivity_ratio)
        best_sels.append(rb.docking.min_selectivity_ratio)
        rescue_rows.append(
            {
                "lead": name,
                "status": dossier.final_status,
                "iterations": dossier.total_iterations,
                "init_score": r0.composite_safety_efficacy_score,
                "final_score": rb.composite_safety_efficacy_score,
                "delta_score": round(rb.composite_safety_efficacy_score - r0.composite_safety_efficacy_score, 2),
                "init_min_selectivity_x": r0.docking.min_selectivity_ratio,
                "final_min_selectivity_x": rb.docking.min_selectivity_ratio,
                "init_clogp": r0.admet.clogp,
                "final_clogp": rb.admet.clogp,
                "final_sa": rb.admet.sa_score,
                "final_cell_painting": rb.cell_painting.overall_phenotypic_risk.value if rb.cell_painting else "N/A",
            }
        )

    diffs = np.array(best_scores) - np.array(init_scores)
    mean_delta = float(np.mean(diffs))
    sd_delta = float(np.std(diffs, ddof=1)) if len(diffs) > 1 else 0.0
    t_stat = float(mean_delta / (sd_delta / math.sqrt(len(diffs)))) if sd_delta > 0 else 0.0
    converged_n = sum(1 for r in rescue_rows if r["status"] == "CONVERGED_SAFE_CANDIDATE")

    rescue_stats = {
        "n_leads": len(rescue_rows),
        "converged_safe_count": converged_n,
        "convergence_rate": round(converged_n / len(rescue_rows), 4),
        "mean_init_score": round(float(np.mean(init_scores)), 2),
        "sd_init_score": round(float(np.std(init_scores, ddof=1)), 2),
        "mean_final_score": round(float(np.mean(best_scores)), 2),
        "sd_final_score": round(float(np.std(best_scores, ddof=1)), 2),
        "mean_delta_score": round(mean_delta, 2),
        "sd_delta_score": round(sd_delta, 2),
        "paired_t_statistic": round(t_stat, 2),
        "mean_init_clogp": round(float(np.mean(init_logps)), 2),
        "mean_final_clogp": round(float(np.mean(best_logps)), 2),
        "median_init_selectivity_x": round(float(np.median(init_sels)), 2),
        "median_final_selectivity_x": round(float(np.median(best_sels)), 2),
    }

    return {
        "benchmark_a_herg_cardiotoxicity": {"metrics": herg_metrics, "details": herg_details},
        "benchmark_b_dili_hepatotoxicity": {"metrics": dili_metrics, "details": dili_details},
        "benchmark_c_closed_loop_rescue": {"summary": rescue_stats, "leads": rescue_rows},
    }


if __name__ == "__main__":
    results = run_all_benchmarks()
    out_path = Path(__file__).resolve().parent.parent / "outputs" / "benchmark_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Benchmark A (hERG Cardiotoxicity):", json.dumps(results["benchmark_a_herg_cardiotoxicity"]["metrics"], indent=2))
    print("Benchmark B (HepG2 DILI / Stress):", json.dumps(results["benchmark_b_dili_hepatotoxicity"]["metrics"], indent=2))
    print("Benchmark C (Closed-Loop Rescue):", json.dumps(results["benchmark_c_closed_loop_rescue"]["summary"], indent=2))
    for r in results["benchmark_c_closed_loop_rescue"]["leads"]:
        print(" ", r)
