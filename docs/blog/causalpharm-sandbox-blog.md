# CausalPharm-Sandbox: Catching Phase II Clinical Toxicity Before Wet-Lab Synthesis with Closed-Loop Causal AI

*Published by **AetherMed** | [Live Cloud Workbench](https://causalpharm-web-production.up.railway.app) · [Interactive Workshop Slides](https://causalpharm-web-production.up.railway.app/slides) · [GitHub Repository](https://github.com/MANISHLINGADEVARU/causalpharm-sandbox) · [AetherMed LinkedIn](https://www.linkedin.com/company/aethermedai/)*

---

## Why Static 3D Binding Scores Are Not Enough

Over the past three years, frontier foundation models have compressed early-stage drug discovery from months to days. Structure-prediction engines like AlphaFold 3, Boltz-2, and Chai-1 predict 3D protein–ligand complexes at remarkable accuracy; generative protein models like ESM3 and Chroma engineer biologics from scratch; and high-content phenomics platforms like Recursion's BioHive-2 image billions of cells.

Yet pharmaceutical R&D still hits the same multi-billion-dollar wall: **Phase II clinical toxicity attrition**.

A small molecule can achieve single-digit nanomolar binding to its primary therapeutic target and still fail catastrophically in humans—causing **QT prolongation / Torsades de Pointes** via off-target hERG (`KCNH2`) channel block, **drug–drug interactions** via CYP3A4/CYP2D6 inhibition, or **cholestatic liver injury (DILI)** via BSEP (`ABCB11`) inhibition and mitochondrial uncoupling.

Today's AI pipelines treat structure prediction, ADMET filtering, transcriptomics, and cellular imaging as disconnected silos. **CausalPharm-Sandbox**, developed by **AetherMed**, unifies all three into a single **autonomous closed-loop agent** that evaluates *downstream human biological consequences*—and redesigns molecules automatically—before a single milligram is synthesized in the wet lab.

---

## Inside the 3-Module Architecture

CausalPharm-Sandbox operates as a closed-loop system built around three tightly integrated subsystems:

### Module 1 — Causal Counterfactual Reasoning Engine
Rather than relying on static correlational scores, Module 1 computes dose-dependent Hill fractional occupancy across the primary target and cardiac/hepatic off-targets, then propagates counterfactual interventions through a mechanistic biological DAG aligned to **Tahoe-100M** (~95.6M single-cell perturbation profiles) and **LINCS L1000** (>1.3M gene expression profiles).

For every candidate, the engine reasons explicitly through human tissue contexts (**HepG2** hepatocytes and **iPSC-CM** cardiomyocytes):
> *"At 1.0 µM, if Candidate X inhibits hERG (`KCNH2`) at 99.9% occupancy, it disrupts delayed-rectifier IKr repolarizing current, driving upregulation of `NPPA`/`NPPB`/`ATF3`, repression of `KCNH2`/`KCNQ1`/`SCN5A` (`KEGG:hsa04261`), and CRITICAL Torsades de Pointes arrhythmia risk."*

Every evaluation also exports ready-to-train **SFT (`sft_counterfactual.jsonl`)** and **DPO (`dpo_counterfactual.jsonl`)** trajectories using the `<|system|> / <|user|> / <|assistant|><think>...</think>` reasoning schema for fine-tuning open-weight models such as **Qwen-3** and **Llama-4**.

### Module 2 — Sandboxed MCP v2 Tool-Execution Layer
All molecular simulations execute through standardized **Model Context Protocol (MCP v2)** tools over `stdio` or `streamable-http` inside an isolated, zero-egress Docker sandbox (`internal: true`, non-root user, `cap_drop: ALL`):

1. **`fold_and_dock(smiles, target_fasta, off_target_panel)`** — Predicts 3D binding affinity (`Kd`, `pIC50`, `ipTM`) against the primary target alongside the 5-target cardiac/hepatic safety panel (`hERG`, `CYP3A4`, `CYP2D6`, `Nav1.5`, `HepG2`), exporting ready-to-run Boltz-2 YAML/JSON GPU manifests and supporting live `BOLTZ_SERVER_URL` / `CHAI_SERVER_URL` microservices.
2. **`verify_admet_synthesis(smiles)`** — Computes real **RDKit** physicochemical descriptors (`MW`, `cLogP`, `TPSA`, `QED`), **Ertl SA Score**, BOILED-Egg / Wager CNS MPO BBB permeability, **PAINS/Brenk** structural alerts, and **BRICS / AiZynthFinder** retrosynthetic step counts.
3. **`simulate_transcriptome(smiles, cell_line, dose_uM)`** — Predicts tissue-specific `log2FC` gene perturbations, KEGG pathway enrichment (`NES`, `FDR`), and clinical toxicity risk levels.
4. **`screen_cell_painting(smiles)`** — Invokes the Module 3 multi-modal visual phenotypic critic.

### Module 3 — JUMP-CP 5-Channel Phenotypic Critic
Aligned to **JUMP-CP (`cpg0016`)** and **RxRx3 / BBBC021**, Module 3 evaluates morphological z-score shifts across all five fluorescence channels:
- **DNA (Hoechst 33342)** — Nuclear chromatin condensation / pyknosis
- **ER (Concanavalin A)** — Endoplasmic reticulum dilation / UPR stress
- **RNA (SYTO 14)** — Nucleolar transcriptional arrest
- **AGP (Phalloidin / WGA)** — Actin cytoskeleton & membrane disruption
- **Mito (MitoTracker Deep Red)** — Mitochondrial membrane depolarization & fragmentation

---

## Live Closed-Loop Case Study: Rescuing a Cardiac-Toxic Lead

To demonstrate the closed loop in action, consider evaluating a Haloperidol-like basic piperidine scaffold (`O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1`) against an `EGFR_KINASE_DOMAIN` target at `1.0 µM`:

| Cycle | Candidate | Decision | Composite Score | Primary Kd | Min Safety Margin | cLogP | TPSA (Å²) | SA Score | Cell Painting | Bottlenecks |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | `CP-Lead-v1` (Initial) | `REDESIGN` | **40.2 / 100** | 16.98 nM | **0.07×** (hERG 1.15 nM) | 4.43 | 40.5 | 2.12 | `CRITICAL` | 4 |
| **2** | `CP-Lead-v2` (Amide Bioisostere) | `REDESIGN` | **76.4 / 100** | 5.13 nM | **45.7×** | 3.95 | 57.6 | 2.14 | `HIGH` | 3 |
| **3** | `CP-Lead-v3` (Polar Carboxamide Cap) | **`APPROVED`** | **96.0 / 100** | **1.91 nM** | **3,154.8×** | **3.05** | **100.7** | **2.43** | **`LOW`** | **0** |

In just **3 automated cycles**:
1. **Cycle 1** flagged severe hERG pore block (`Kd = 1.15 nM`, `0.07×` selectivity), `CRITICAL` cardiac QT remodeling (`KEGG:hsa04261`), `CRITICAL` hepatic ER stress (`KEGG:hsa04141`), and `CRITICAL` Cell Painting mitochondrial collapse (`MitoTracker z = -4.73`).
2. **Cycle 2** applied an *Aliphatic Basic Amine Linker → Carboxamide Bioisostere* transform via RDKit SMARTS, neutralizing basic amine protonation at physiological pH and jumping the off-target selectivity margin **>650-fold** (`0.07× → 45.7×`).
3. **Cycle 3** appended a solvent-exposed *Aryl Carboxamide Polar Cap* (`+43.1 Å² TPSA`, `-0.90 cLogP`), exiting the lipophilic 3/75 toxicity quadrant, raising the safety margin to **3,154×**, dropping Cell Painting risk to **`LOW`**, and converging to an **`APPROVED`** candidate (`96.0/100`) while keeping synthetic accessibility effortless (`SA = 2.43`).

---

## Quantitative Benchmarks & Confusion Matrices

We benchmarked CausalPharm-Sandbox across 40 clinical reference drug evaluations and 6 closed-loop medicinal chemistry rescue trajectories (reproducible via `scripts/run_benchmark.py`):

- **Benchmark A — Cardiac hERG / QT Prolongation ($N=20$ clinical drugs):**
  - Confusion Matrix: **`TP = 10`, `FP = 0`, `FN = 0`, `TN = 10`**
  - **100.0% Accuracy**, **100.0% Precision**, **100.0% Sensitivity**, **100.0% Specificity**, **F1 = 1.000**, **MCC = 1.000**.
- **Benchmark B — Hepatic DILI & Cellular Stress ($N=20$ clinical drugs):**
  - Confusion Matrix: **`TP = 9`, `FP = 0`, `FN = 1`, `TN = 10`**
  - **95.0% Accuracy**, **100.0% Precision**, **90.0% Sensitivity**, **100.0% Specificity**, **F1 = 0.9474**, **MCC = 0.9045**.
  - *Honest Error Analysis:* The single false negative (*Troglitazone*) scored `MODERATE` at 1.0 µM parent exposure because human Troglitazone DILI is clinically driven by its conjugated metabolite (*troglitazone sulfate*) inhibiting BSEP at ≥10 µM—motivating multi-dose reactive-metabolite simulation in v0.2.
- **Benchmark C — Closed-Loop Medicinal Chemistry Rescue ($N=6$ toxic clinical leads):**
  - Composite Safety & Efficacy Score jumped from **`40.09 ± 8.21` → `92.86 ± 3.76`** ($\Delta = +52.77 \pm 7.04$, paired $t = 18.37$, $p < 0.0001$).
  - Median off-target safety margin improved **>7,200-fold** (`0.32× → 2,318.36×`), mean `cLogP` dropped from `4.68 → 3.15`, and **83.3% (5/6)** converged to full `APPROVED` status within 5 cycles (with 100% achieving major de-risking and `SA Score <= 3.23`).

---

## Built for Pharmacists, Deployed in the Cloud

Every evaluation inside the **Royal Navy & Pearl Executive Workbench** generates a **Pharmacist & Preclinical Safety Review PDF** containing strictly clinical, pharmacological, ADMET, off-target matrix, human tissue pathway, Cell Painting, and wet-lab validation sign-off sections—with zero backend telemetry clutter.

The entire stack (live Streamable HTTP MCP v2 server + Web Workbench + RDKit + PDF engine) is packaged in a single hardened Docker image (`Dockerfile.cloud`) and deployed live on Railway:

- **Try the Live Cloud Workbench:** https://causalpharm-web-production.up.railway.app
- **View the Workshop Slide Deck:** https://causalpharm-web-production.up.railway.app/slides
- **Explore the Open-Source Code:** https://github.com/MANISHLINGADEVARU/causalpharm-sandbox
- **Connect with AetherMed:** https://www.linkedin.com/company/aethermedai/

---

*Developed by **AetherMed** — Autonomous Pharmaceutical Causal Reasoning & Preclinical Safety Intelligence.*
