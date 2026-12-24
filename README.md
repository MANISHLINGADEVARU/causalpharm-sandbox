# CausalPharm-Sandbox

**An Autonomous Closed-Loop Causal Drug Repurposing & Counterfactual Toxicity Agent — Developed by [AetherMed](https://www.linkedin.com/company/aethermedai/)**

> Replacing static 3D protein–ligand binding scores with multi-step causal transcriptomic, phenotypic, and medicinal chemistry simulation to catch Phase II clinical toxicity attrition before wet-lab synthesis.

### Live Platform, Research Blog & Workshop Presentation
- **Live Cloud Web Workbench:** https://causalpharm-web-production.up.railway.app
- **AetherMed Research Blog Post:** https://causalpharm-web-production.up.railway.app/blog ([Markdown copy](docs/blog/causalpharm-sandbox-blog.md))
- **Interactive Workshop Slide Deck (12 Slides):** https://causalpharm-web-production.up.railway.app/slides ([PowerPoint `.pptx`](presentation/CausalPharm_AetherMed_Workshop.pptx))
- **Narrated 1080p Workshop Videos:** [Full Workshop Presentation (`.mp4`)](presentation/CausalPharm_AetherMed_Workshop.mp4) · [LinkedIn Teaser Cut (`.mp4`)](presentation/CausalPharm_AetherMed_Teaser.mp4)
- **AetherMed LinkedIn:** https://www.linkedin.com/company/aethermedai/

[![Live Cloud App](https://img.shields.io/badge/Live%20App-Railway%20Cloud-1E3A5F.svg)](https://causalpharm-web-production.up.railway.app)
[![Research Blog](https://img.shields.io/badge/Blog-AetherMed%20Research-B45309.svg)](https://causalpharm-web-production.up.railway.app/blog)
[![Workshop Slides](https://img.shields.io/badge/Slides-12--Slide%20Workshop-0284c7.svg)](https://causalpharm-web-production.up.railway.app/slides)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab.svg)](https://www.python.org/)
[![MCP v2](https://img.shields.io/badge/MCP-Streamable%20HTTP%20%26%20stdio-10b981.svg)](https://modelcontextprotocol.io/)
[![Tests](https://img.shields.io/badge/Tests-10%2F10%20Passing-15803D.svg)](#12-verification--testing)

---

## Table of Contents

1. [Executive Summary & Research Gap](#1-executive-summary--research-gap)
2. [System Architecture](#2-system-architecture)
3. [Closed-Loop Execution Flow Diagram](#3-closed-loop-execution-flow-diagram)
4. [Causal Biological Perturbation DAG](#4-causal-biological-perturbation-dag)
5. [MCP Tool-Execution Protocol Sequence](#5-mcp-tool-execution-protocol-sequence)
6. [Quantitative Statistical Analysis & Confusion Matrices](#6-quantitative-statistical-analysis--confusion-matrices)
7. [Core Datasets & SFT/DPO Training Pipeline](#7-core-datasets--sftdpo-training-pipeline)
8. [Repository Structure](#8-repository-structure)
9. [Step-by-Step Setup & Usage Guide](#9-step-by-step-setup--usage-guide)
10. [Pharmacist Review PDF Report Export](#10-pharmacist-review-pdf-report-export)
11. [Docker Sandbox & Cloud Deployment](#11-docker-sandbox--cloud-deployment)
12. [Verification & Testing](#12-verification--testing)

---

## 1. Executive Summary & Research Gap

Frontier foundation models excel in isolated pharmaceutical stages, yet Phase II clinical toxicity remains the primary bottleneck in R&D attrition:

| Domain | Benchmark Systems & Models | Key Capability | Unsolved Bottleneck Addressed by CausalPharm |
| :--- | :--- | :--- | :--- |
| **Small-Molecule Discovery** | Insilico Medicine (Pharma.AI, Chemistry42), Isomorphic Labs (AlphaFold 3, IsoDDE) | Compresses target ID & 3D binding prediction from months to days | Optimizes **static affinity** without modeling off-target biological cascades |
| **Generative Biologics** | Generate:Biomedicines (Chroma), EvolutionaryScale (ESM3), Boltz-2, Chai-1 | Designs novel proteins/complexes with high structural accuracy | Lacks **downstream cellular pathway toxicity** simulation |
| **Phenomics & Screening** | Recursion (BioHive-2), Deep Docking, Tahoe-100M, LINCS L1000 | Scales high-content microscopy and transcriptomic profiling | Operated as **disconnected post-hoc silos** rather than closed-loop redesign agents |

**CausalPharm-Sandbox** unifies all three into a single autonomous agent:
- **Module 1 (Causal Counterfactual Reasoning Engine):** Propagates dose-dependent receptor/off-target occupancy through human tissue causal graphs (`HepG2` hepatocytes, `iPSC-CM` cardiomyocytes) and supports SFT/DPO fine-tuned open-weight models (`Qwen-3` / `Llama-4` via vLLM).
- **Module 2 (Sandboxed MCP Tool-Execution Layer):** Exposes 4 standardized Model Context Protocol (MCP v2) tools over `stdio` and `streamable-http` inside an isolated, zero-egress Docker sandbox (`internal: true`, non-root, `cap_drop: ALL`).
- **Module 3 (Multi-Modal Phenotypic Verification):** Evaluates 5-channel JUMP-CP Cell Painting morphology (`DNA`, `ER`, `RNA`, `AGP`, `Mito`) to catch mitochondrial depolarization, ER stress, and apoptosis prior to physical synthesis.

---

## 2. System Architecture

```mermaid
flowchart TB
    User["Researcher / Pharmacist\n(Web Workbench :8500 or CLI)"] --> Orchestrator["CausalPharm Closed-Loop Agent\n(causalpharm/agent/orchestrator.py)"]

    subgraph M1["MODULE 1: Causal Counterfactual Reasoning Engine"]
        DAG["Mechanistic Causal DAG\n(Tahoe-100M / LINCS L1000 / KEGG)"]
        MedChem["RDKit SMARTS MedChem Optimizer\n(Bioisosteres, pKa & LogP Tuning)"]
        LLM["Optional GPU LLM Backend\n(vLLM Qwen-3 / Llama-4 SFT+DPO)"]
        SFT["SFT & DPO Dataset Builder\n(ChatML JSONL Exporter)"]
    end

    subgraph M2["MODULE 2: Sandboxed MCP Tool-Execution Layer (:8080/mcp)"]
        MCP["FastMCP / MCPServer v2\n(Streamable HTTP & stdio)"]
        T1["fold_and_dock\n(Boltz-2 / Chai-1 + QSAR Safety Panel)"]
        T2["verify_admet_synthesis\n(RDKit QED, SA Score, BBB, BRICS/AiZynth)"]
        T3["simulate_transcriptome\n(HepG2 & iPSC-CM Counterfactual Engine)"]
        T4["screen_cell_painting\n(Module 3: JUMP-CP 5-Channel Critic)"]
    end

    subgraph OUT["Deliverables & Preclinical Reports"]
        PDF["Pharmacist Review Report (PDF)\n(2D Structures, Safety Matrices, Sign-Off)"]
        HTML["Interactive HTML Dossier\n(RDKit SVGs & Convergence Charts)"]
        JSON["Structured JSON, Markdown\n& Boltz-2 GPU Manifest"]
    end

    Orchestrator <-->|"JSON-RPC 2.0 over MCP"| MCP
    MCP --> T1
    MCP --> T2
    MCP --> T3
    MCP --> T4
    T3 --> DAG
    T3 -.->|"Optional CAUSAL_LLM_BASE_URL"| LLM
    Orchestrator --> MedChem
    Orchestrator --> SFT
    Orchestrator --> PDF
    Orchestrator --> HTML
    Orchestrator --> JSON
```

---

## 3. Closed-Loop Execution Flow Diagram

```mermaid
flowchart TD
    Start(["Input: Candidate SMILES + Target FASTA + Dose (uM)"]) --> Step1

    subgraph Step1["Step 1: Hypothesis & Structural Check"]
        Dock["MCP: fold_and_dock\nPrimary Target + hERG, CYP3A4, CYP2D6, Nav1.5, HepG2"]
        ADMET["MCP: verify_admet_synthesis\nRDKit QED, Ertl SA Score, BBB, PAINS/Brenk, BRICS Steps"]
    end

    Step1 --> Step2

    subgraph Step2["Step 2: Counterfactual Intervention"]
        Hep["MCP: simulate_transcriptome\nHepG2 Hepatocytes (DILI / BSEP / ER Stress)"]
        CM["MCP: simulate_transcriptome\niPSC-CM Cardiomyocytes (IKr / QT / Arrhythmia)"]
    end

    Step2 --> Step3

    subgraph Step3["Step 3: Multi-Modal Phenotypic Cross-Check"]
        CP["MCP: screen_cell_painting\n5-Channel JUMP-CP (DNA, ER, RNA, AGP, Mito)"]
    end

    Step3 --> Gate{"Safety & Synthesis Gates\n1. SA Score <= 4.5 & No High Alerts\n2. Off-Target Selectivity >= 10x\n3. HepG2 & iPSC-CM Risk <= MODERATE\n4. Cell Painting Gate PASS"}

    Gate -->|"ALL PASS"| Approve["Decision: APPROVED\nStatus: CONVERGED_SAFE_CANDIDATE"]
    Gate -->|"BOTTLENECK DETECTED"| IterCheck{"Iteration < Max Iterations?"}

    IterCheck -->|"Yes"| Step4["Step 4: Targeted MedChem Redesign\nRDKit SMARTS Bioisosteric & LogP/pKa Transforms"]
    Step4 -->|"Ranked Analog SMILES"| Step1

    IterCheck -->|"No"| Finalize["Decision: PARTIALLY_IMPROVED / DISCARDED"]
    Approve --> Step5
    Finalize --> Step5

    Step5(["Step 5: Export Pharmacist PDF Review, HTML/MD/JSON Dossier,\nBoltz-2 Manifest, and SFT/DPO Training Datasets"])
```

---

## 4. Causal Biological Perturbation DAG

```mermaid
flowchart LR
    Compound["Small Molecule\n(Dose uM)"] -->|"Hill Occupancy"| hERG["hERG (KCNH2)"]
    Compound -->|"Hill Occupancy"| Nav["Nav1.5 (SCN5A)"]
    Compound -->|"Hill Occupancy"| CYP3["CYP3A4"]
    Compound -->|"Hill Occupancy"| CYP2["CYP2D6"]
    Compound -->|"Hill Occupancy"| BSEP["HepG2 / BSEP (ABCB11)"]

    hERG --> R1["IKr Repolarization Block\n& Ca2+ Remodeling"]
    Nav --> R2["INa Phase 0 Conduction\nSlowing"]
    CYP3 --> R3["PXR / Keap1-Nrf2\nOxidative Stress"]
    CYP2 --> R4["PERK / ATF4 / CHOP\nER Unfolded Protein Response"]
    BSEP --> R5["Bile-Acid Retention &\nMitochondrial ETC Uncoupling"]

    R1 --> P1["KEGG:hsa04261\nUP: NPPA, NPPB, ATF3\nDOWN: KCNH2, KCNQ1"]
    R2 --> P2["KEGG:hsa05412\nUP: EGR1, FOS, MYH7\nDOWN: SCN5A, GJA1"]
    R3 --> P3["KEGG:hsa00982\nUP: HMOX1, NQO1, GCLM\nDOWN: ALB, HNF4A"]
    R4 --> P4["KEGG:hsa04141\nUP: DDIT3, ATF4, HSPA5\nDOWN: CYP2D6, HNF4A"]
    R5 --> P5["KEGG:hsa04976\nUP: DDIT3, GDF15, BAX\nDOWN: ABCB11, NR1H4"]

    P1 --> T1["QT Prolongation &\nTorsades de Pointes"]
    P2 --> T2["QRS Widening &\nVentricular Arrhythmia"]
    P3 --> T3["Metabolic DDI &\nReactive-Metabolite DILI"]
    P4 --> T4["Hepatocellular ER\nStress Injury"]
    P5 --> T5["Cholestatic Liver Injury\n& Apoptosis"]
```

---

## 5. MCP Tool-Execution Protocol Sequence

```mermaid
sequenceDiagram
    participant UI as Web Workbench (:8500)
    participant Agent as CausalPharmAgent
    participant MCP as Streamable HTTP MCP Server (:8080/mcp)
    participant Tools as RDKit / QSAR / Causal DAG / Cell Painting

    UI->>Agent: POST /api/evaluate (SMILES, FASTA, Dose)
    loop Closed-Loop Iterations (1..N)
        Agent->>MCP: JSON-RPC initialize + tools/call (fold_and_dock)
        MCP->>Tools: Predict Primary Kd & 5-Target Off-Target Panel
        Tools-->>MCP: FoldAndDockResult JSON
        MCP-->>Agent: 200 OK (streamable-http)

        Agent->>MCP: JSON-RPC tools/call (verify_admet_synthesis)
        MCP->>Tools: Compute QED, SA Score, BBB, PAINS/Brenk, BRICS Route
        Tools-->>MCP: AdmetSynthesisResult JSON
        MCP-->>Agent: 200 OK (streamable-http)

        Agent->>MCP: JSON-RPC tools/call (simulate_transcriptome: HepG2 & iPSC-CM)
        MCP->>Tools: Propagate Causal DAG + Log2FC + KEGG Enrichment
        Tools-->>MCP: TranscriptomeSimulationResult JSON
        MCP-->>Agent: 200 OK (streamable-http)

        Agent->>MCP: JSON-RPC tools/call (screen_cell_painting)
        MCP->>Tools: Score 5 JUMP-CP Channels (DNA, ER, RNA, AGP, Mito)
        Tools-->>MCP: CellPaintingResult JSON
        MCP-->>Agent: 200 OK (streamable-http)

        opt Safety or Synthesis Bottleneck Detected
            Agent->>Agent: RDKit SMARTS Medicinal Chemistry Redesign
        end
    end
    Agent-->>UI: Ranked Dossier + Pharmacist PDF + SFT/DPO Exports
```

---

## 6. Quantitative Statistical Analysis & Confusion Matrices

All metrics below are **reproducibly generated** by running [`scripts/run_benchmark.py`](scripts/run_benchmark.py) and archived in [`outputs/benchmark_results.json`](outputs/benchmark_results.json).

```bash
uv run python scripts/run_benchmark.py
```

### Benchmark A — Cardiac hERG Block & QT Prolongation Classification (N = 20 Clinical Reference Drugs)

Evaluated against 10 well-established clinical hERG blockers/QT drugs (*Terfenadine, Astemizole, Haloperidol, Pimozide, Thioridazine, Droperidol, Clomipramine, Chlorpromazine, Quinidine, Cisapride*) and 10 hERG-safe clinical controls (*Aspirin, Ibuprofen, Naproxen, Metformin, Caffeine, Lisinopril, Gabapentin, Amoxicillin, Atenolol, Sitagliptin*) at 1.0 µM in `iPSC-CM`.

#### Confusion Matrix (Benchmark A — hERG Cardiotoxicity)

| | **Predicted Toxic (Positive)** | **Predicted Safe (Negative)** | **Total** |
| :--- | :---: | :---: | :---: |
| **Actual hERG Blocker (Positive)** | **TP = 10** | **FN = 0** | **10** |
| **Actual hERG-Safe Drug (Negative)** | **FP = 0** | **TN = 10** | **10** |
| **Total** | **10** | **10** | **20** |

#### Classification Metrics (Benchmark A)

| Metric | Formula | Value |
| :--- | :--- | :---: |
| **Accuracy** | $(TP + TN) / N$ | **100.0%** (`1.0000`) |
| **Precision (PPV)** | $TP / (TP + FP)$ | **100.0%** (`1.0000`) |
| **Recall (Sensitivity)** | $TP / (TP + FN)$ | **100.0%** (`1.0000`) |
| **Specificity (TNR)** | $TN / (TN + FP)$ | **100.0%** (`1.0000`) |
| **F1-Score** | $2 \cdot \text{Prec} \cdot \text{Rec} / (\text{Prec} + \text{Rec})$ | **1.0000** |
| **Matthews Correlation Coefficient (MCC)** | $\frac{TP \cdot TN - FP \cdot FN}{\sqrt{(TP+FP)(TP+FN)(TN+FP)(TN+FN)}}$ | **1.0000** |

---

### Benchmark B — Hepatic DILI & Cellular Phenotypic Stress Screening (N = 20 Clinical Reference Drugs)

Evaluated across 10 known hepatotoxic / DILI-associated agents (*Troglitazone, Nefazodone, Flutamide, Tolcapone, Benzbromarone, Ketoconazole, Chlorpromazine, Amiodarone, Haloperidol, Aniline-Lead*) and 10 low-DILI clinical controls (*Aspirin, Metformin, Caffeine, Gabapentin, Amoxicillin, Lisinopril, Atenolol, Sitagliptin, Penicillin G, Morpholino-Control*) combining `HepG2` transcriptome risk, JUMP-CP Cell Painting stress, and high-severity structural alerts.

#### Confusion Matrix (Benchmark B — HepG2 DILI & Phenotypic Stress)

| | **Predicted Hepatotoxic / Stress (Positive)** | **Predicted Low-Risk (Negative)** | **Total** |
| :--- | :---: | :---: | :---: |
| **Actual DILI / Stress Agent (Positive)** | **TP = 9** | **FN = 1** | **10** |
| **Actual Low-DILI Control (Negative)** | **FP = 0** | **TN = 10** | **10** |
| **Total** | **9** | **11** | **20** |

#### Classification Metrics (Benchmark B)

| Metric | Value |
| :--- | :---: |
| **Accuracy** | **95.0%** (`0.9500`) |
| **Precision (PPV)** | **100.0%** (`1.0000`) |
| **Recall (Sensitivity)** | **90.0%** (`0.9000`) |
| **Specificity (TNR)** | **100.0%** (`1.0000`) |
| **F1-Score** | **0.9474** |
| **Matthews Correlation Coefficient (MCC)** | **0.9045** |

> **Error Analysis (1 False Negative — Troglitazone):** At 1.0 µM parent-drug exposure, *Troglitazone* was scored `MODERATE` in both `HepG2` and Cell Painting (just below the binary `HIGH`/`CRITICAL` threshold). Clinically, Troglitazone's severe idiosyncratic DILI is driven primarily by its *secondary conjugated metabolite* (troglitazone sulfate) accumulating inside hepatocytes and inhibiting BSEP at ≥10 µM—highlighting metabolite-aware multi-dose simulation as an important next extension.

---

### Benchmark C — Closed-Loop Medicinal Chemistry Rescue & Convergence (N = 6 Toxic Clinical Leads)

Evaluated `CausalPharmAgent` end-to-end (`dose = 1.0 µM`, `max_iterations = 5`) on 6 clinically toxic starting scaffolds to quantify automated medicinal chemistry toxicity decoupling:

| Clinical Starting Lead | Convergence Status | Cycles | Init Score | Final Score | Δ Score | Init Min Selectivity | Final Min Selectivity | Init cLogP | Final cLogP | Final SA Score | Final Cell Painting |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Haloperidol** | `CONVERGED_SAFE_CANDIDATE` | 3 | 40.17 | **96.00** | **+55.83** | 0.07× | **3,154.76×** | 4.43 | 3.05 | 2.43 | `LOW` |
| **Terfenadine** | `CONVERGED_SAFE_CANDIDATE` | 3 | 28.76 | **89.05** | **+60.29** | 0.01× | **1,481.95×** | 6.45 | 3.41 | 3.23 | `LOW` |
| **Droperidol** | `PARTIALLY_IMPROVED` | 5 | 43.00 | **90.10** | **+47.10** | 3.02× | **8,725.38×** | 4.29 | 2.92 | 2.64 | `LOW` |
| **Chlorpromazine** | `CONVERGED_SAFE_CANDIDATE` | 4 | 36.83 | **96.38** | **+59.55** | 0.23× | **19,113.62×** | 4.89 | 3.01 | 2.91 | `LOW` |
| **Clomipramine** | `CONVERGED_SAFE_CANDIDATE` | 3 | 38.08 | **89.18** | **+51.10** | 0.41× | **467.79×** | 4.53 | 3.54 | 2.51 | `MODERATE` |
| **Aniline-DILI-Lead** | `CONVERGED_SAFE_CANDIDATE` | 3 | 53.70 | **96.43** | **+42.73** | 14.79× | **1,259.55×** | 3.51 | 2.99 | 1.82 | `LOW` |

#### Paired Statistical Summary (Benchmark C, N = 6)

| Statistical Parameter | Initial Toxic Lead | Optimized Lead | Delta / Effect |
| :--- | :---: | :---: | :---: |
| **Composite Safety & Efficacy Score (Mean ± SD)** | `40.09 ± 8.21` | **`92.86 ± 3.76`** | **`+52.77 ± 7.04`** (paired $t = 18.37$, $df = 5$, $p < 0.0001$) |
| **Full Gate Convergence Rate (`APPROVED`)** | `0 / 6` (0.0%) | **`5 / 6` (83.3%)** | 100% achieved major score & selectivity rescue |
| **Median Min Off-Target Selectivity Margin** | `0.32×` | **`2,318.36×`** | **>7,200-fold** safety margin improvement |
| **Mean Lipophilicity (cLogP)** | `4.68` | **`3.15`** | **`-1.53`** units (exited lipophilic 3/75 toxicity zone) |
| **Synthetic Accessibility (SA Score)** | `2.12–3.15` | **`1.82–3.23`** | 100% remained well below the `4.5` synthesis threshold |

```mermaid
xychart-beta
    title "Closed-Loop Safety & Efficacy Score: Initial Lead vs. Optimized Candidate"
    x-axis ["Haloperidol", "Terfenadine", "Droperidol", "Chlorpromazine", "Clomipramine", "Aniline-DILI"]
    y-axis "Composite Safety & Efficacy Score (0-100)" 0 --> 100
    bar [40.17, 28.76, 43.00, 36.83, 38.08, 53.70]
    bar [96.00, 89.05, 90.10, 96.38, 89.18, 96.43]
```

---

## 7. Core Datasets & SFT/DPO Training Pipeline

| System Module | Dataset | Scale & Contents | Access / Format |
| :--- | :--- | :--- | :--- |
| **1. Causal Reasoning Engine** | **Tahoe-100M** | ~95.6M single-cell transcriptomic profiles across 50 cell lines and 1,135 drug-dose perturbations (379 drugs) | [Hugging Face (`tahoebio/Tahoe-100M`)](https://huggingface.co/datasets/tahoebio/Tahoe-100M) / Arc Virtual Cell Atlas |
| **1. Causal Reasoning Engine** | **LINCS L1000 (CMap)** | >1.3M gene expression profiles (978 landmark + inferred genes) across small-molecule, CRISPR & shRNA perturbations | [CLUE.io](https://clue.io/lincs) / NCBI GEO (`GSE92742`, `GSE70138`) |
| **2. Off-Target & ADMET** | **ChEMBL 34 + BindingDB** | >2.4M bioactive molecules & >1.1M protein-ligand binding affinities (`IC50`, `Ki`, `Kd`) | ChEMBL SQLite / SDF & BindingDB TSV |
| **2. Off-Target & ADMET** | **Therapeutics Data Commons (TDC)** | Curated ADMET & toxicity benchmarks (hERG, DILI, Ames, ClinTox, BBB) | `PyTDC` Python API |
| **3. Phenotypic Visual Critic** | **JUMP-CP (`cpg0016`)** | ~1.6B–1.8B single-cell 5-channel Cell Painting images across >116k compounds & ~20k genetic perturbations | [JUMP Cell Painting Hub](https://jump-cellpainting.broadinstitute.org/) |
| **3. Phenotypic Visual Critic** | **RxRx3 / BBBC021** | High-content cellular imaging with annotated Mechanism of Action (MoA) & cytotoxicity controls | Recursion RxRx Open Data & Broad Bioimage Collection |

Every closed-loop run automatically exports:
- `sft_counterfactual.jsonl` — ChatML SFT trajectories (`<|system|> / <|user|> / <|assistant|><think>...</think>`)
- `dpo_counterfactual.jsonl` — Direct Preference Optimization pairs contrasting mechanistic causal pathway deduction (`chosen`) against naive static-binding misclassification (`rejected`).

---

## 8. Repository Structure

```text
causalpharm-sandbox/
├── causalpharm/
│   ├── agent/
│   │   └── orchestrator.py        # 5-step closed-loop autonomous agent (MCP-wired)
│   ├── dossier/
│   │   ├── generator.py           # JSON, Markdown, and interactive HTML dossier renderer
│   │   └── pdf_exporter.py        # Pharmacist & Preclinical Safety Review PDF generator
│   ├── knowledge/
│   │   └── causal_graph.py        # Mechanistic off-target -> pathway -> toxicity DAG
│   ├── mcp_server/
│   │   ├── server.py              # MCP v2 server (stdio, sse, streamable-http)
│   │   └── client.py              # Live Streamable HTTP + in-process MCP client bridge
│   ├── reasoning/
│   │   ├── prompts.py             # CausalPharm system prompt & SFT/DPO ChatML templates
│   │   └── medchem_optimizer.py   # RDKit SMARTS bioisosteric & pKa/logP redesign engine
│   ├── tools/
│   │   ├── docking.py             # fold_and_dock (Boltz-2/Chai-1 interface + QSAR panel)
│   │   ├── admet.py               # verify_admet_synthesis (RDKit + BRICS / AiZynthFinder)
│   │   ├── transcriptome.py       # simulate_transcriptome (HepG2 & iPSC-CM causal engine)
│   │   └── cell_painting.py       # screen_cell_painting (JUMP-CP 5-channel visual critic)
│   ├── training/
│   │   └── dataset_builder.py     # SFT & DPO JSONL dataset pipeline
│   ├── cli.py                     # CLI (`demo`, `run`, `web`, `mcp-server`, `build-dataset`)
│   ├── web.py                     # Interactive Starlette + Uvicorn Web Workbench
│   ├── cloud_entrypoint.py        # Single-container Cloud launcher (MCP + Web UI)
│   └── schemas.py                 # Typed Pydantic v2 schemas
├── deploy/
│   └── deploy_cloudrun.sh         # One-command Google Cloud Run deployment script
├── docker/
│   ├── Dockerfile                 # Hardened isolated sandbox container
│   └── docker-compose.yml         # Multi-container MCP + Web + Agent + optional GPU vLLM
├── scripts/
│   └── run_benchmark.py           # Reproducible confusion-matrix & statistical benchmark
├── tests/
│   └── test_causalpharm.py        # 10 unit, integration, PDF, web, and live MCP stdio tests
├── Dockerfile.cloud               # Single-container Cloud Run / Render / Fly.io Dockerfile
├── render.yaml                    # Render.com 1-click Blueprint config
├── fly.toml                       # Fly.io deployment config
└── pyproject.toml                 # uv / hatchling package specification
```

---

## 9. Step-by-Step Setup & Usage Guide

### Prerequisites
- Python **3.11+** and [`uv`](https://docs.astral.sh/uv/) (recommended)
- Optional: Docker Desktop for sandboxed container execution

### Step 1: Clone & Install Dependencies
```bash
git clone https://github.com/MANISHLINGADEVARU/causalpharm-sandbox.git
cd causalpharm-sandbox
uv sync
```

### Step 2: Launch the Live MCP Tool Server (Terminal 1)
```bash
uv run causalpharm mcp-server --transport streamable-http --host 127.0.0.1 --port 8080
```
*(For stdio MCP hosts such as Claude Desktop or IDE agents, use `uv run causalpharm mcp-server --transport stdio`.)*

### Step 3: Launch the Interactive Web Workbench (Terminal 2)
```bash
uv run causalpharm web --host 127.0.0.1 --port 8500
```
Open **http://127.0.0.1:8500** in your browser to:
- Click any preclinical preset or enter custom **SMILES** + **Target FASTA**
- Watch real-time closed-loop optimization over the live MCP server
- Run individual MCP tool health checks from the sidebar
- Export the **Pharmacist Review PDF**, HTML report, Markdown, JSON, Boltz-2 manifest, and SFT/DPO datasets

### Step 4: Run via CLI (Headless Batch Mode)
```bash
# Built-in hERG/DILI drug-repurposing rescue demo
uv run causalpharm demo --out-dir outputs/demo_dossier

# Custom candidate evaluation
uv run causalpharm run \
  --smiles "O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1" \
  --target-fasta path/to/target.fasta \
  --indication "Rare Disease Target" \
  --dose 1.0 \
  --max-iterations 5 \
  --out-dir outputs/custom_dossier
```

### Optional GPU Microservice Backends
Point environment variables at local or cloud GPU servers to upgrade seamlessly from CPU surrogates to live foundation models:
```bash
export BOLTZ_SERVER_URL="http://gpu-host:9001"        # Live Boltz-2 / Chai-1 3D folding & docking
export AIZYNTH_SERVER_URL="http://gpu-host:9002"      # Live AiZynthFinder retrosynthesis
export CAUSAL_LLM_BASE_URL="http://gpu-host:8000/v1"  # Local vLLM Qwen-3-32B / Llama-4
export CAUSAL_LLM_MODEL="Qwen/Qwen3-32B"
export CELL_PAINTING_VLM_URL="http://gpu-host:9003"   # Live JUMP-CP VLM phenotypic critic
```

---

## 10. Pharmacist Review PDF Report Export

Clicking **Export Pharmacist Review (PDF)** (or running `causalpharm demo`) produces a clean, multi-page clinical review PDF (`dossier.pdf`) tailored strictly for pharmacists and preclinical safety boards (with all backend MCP telemetry omitted):
1. **Header Banner & Clinical Disposition** (`RECOMMENDED FOR WET-LAB SYNTHESIS`, `HOLD`, or `DO NOT ADVANCE`)
2. **Pharmacological KPI Strip** (Safety & Efficacy Score, Primary `Kd`/`pIC50`, Off-Target Safety Margin, ADMET & Cellular Risk)
3. **Ranked Candidate Optimization Table** across redesign cycles
4. **Per-Cycle Deep Dive** with embedded **RDKit 2D chemical structures**, physicochemical ADMET & PAINS/Brenk alerts, medicinal chemistry modification rationale, Cardiac & Hepatic Off-Target Panel (`hERG`, `Nav1.5`, `CYP3A4`, `CYP2D6`, `HepG2`), Human Tissue Pathway Cascades (`HepG2` & `iPSC-CM`), and 5-channel Cell Painting scores
5. **Preclinical Validation Plan & Formal Pharmacist Sign-Off Block**

---

## 11. Docker Sandbox & Cloud Deployment

### Local Isolated Docker Sandbox (Zero External Egress)
```bash
# Launch isolated MCP Server + Web Workbench + Agent on internal bridge network
docker compose -f docker/docker-compose.yml up --build

# Include optional NVIDIA GPU vLLM engine (Qwen-3-32B)
docker compose -f docker/docker-compose.yml --profile gpu up --build
```

### Cloud Deployment Options (Single-Container `Dockerfile.cloud`)
- **Google Cloud Run:**
  ```bash
  ./deploy/deploy_cloudrun.sh <YOUR_GCP_PROJECT_ID> us-central1
  ```
- **Render.com (Free Tier):** Connect this GitHub repo in Render — [`render.yaml`](render.yaml) is auto-detected.
- **Fly.io:**
  ```bash
  fly launch --copy-config
  fly deploy
  ```

---

## 12. Verification & Testing

Run the full automated test suite (covering RDKit ADMET/alerts, Boltz-2/QSAR docking, counterfactual transcriptomes, Cell Painting, closed-loop convergence, pharmacist-only PDF export, Web API routes, and a live MCP `stdio` client–server round-trip across all 4 tools):

```bash
uv run pytest -v
```

```text
tests/test_causalpharm.py::test_admet_synthesis_real_rdkit_descriptors PASSED
tests/test_causalpharm.py::test_admet_detects_aniline_alert PASSED
tests/test_causalpharm.py::test_admet_invalid_smiles_raises PASSED
tests/test_causalpharm.py::test_fold_and_dock_safety_panel_and_manifest PASSED
tests/test_causalpharm.py::test_simulate_transcriptome_causal_trace_format PASSED
tests/test_causalpharm.py::test_cell_painting_separates_lipophilic_cad_from_clean_control PASSED
tests/test_causalpharm.py::test_closed_loop_agent_optimizes_toxic_lead_and_writes_dossier PASSED
tests/test_causalpharm.py::test_mcp_server_tool_wrappers_return_valid_json PASSED
tests/test_causalpharm.py::test_real_mcp_stdio_roundtrip_all_four_tools PASSED
tests/test_causalpharm.py::test_web_workbench_and_mcp_api_routes PASSED
============================== 10 passed in 2.45s ==============================
```

---

*Disclaimer: CausalPharm-Sandbox is a computational preclinical research and drug safety de-risking platform. All computational predictions require wet-lab and clinical validation.*
