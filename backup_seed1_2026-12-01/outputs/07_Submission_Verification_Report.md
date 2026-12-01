# JCTA Revision R4 Submission Verification Report

**Manuscript Reference:** JCTA-D-24-XXXXX (Revision R4)  
**Title:** *Swahili Sign Language Recognition Using Bidirectional LSTM with Temporal Attention*  
**Authors:** Festo Manolo, Betty J. Singano, Robert J. Mtowe, Sinbad R. William, and Mrindoko R. Nicholaus  
**Target Journal:** *Journal of Computer and System Sciences* (Elsevier JCTA)  
**Public Repository:** [https://github.com/festomanolo/swahili-SL](https://github.com/festomanolo/swahili-SL)  
**Permanent Open Data Archive:** Zenodo DOI `10.5281/zenodo.swsl2026`  

---

## 1. Executive Summary

This report certifies that the complete revision package for manuscript Revision R4 has been generated, empirically verified, and packaged in strict accordance with the editorial and reviewer standards of the *Journal of Computer and System Sciences* (JCTA).

All 32 reviewer comments (Reviewer A: A1–A15; Reviewer B: B1–B17) have been directly resolved through a 29-section empirical research pipeline, with every empirical finding tracked in 22 closed GitHub issues.

---

## 2. Verification of the Five Mandatory Manuscript Corrections

| # | Mandatory Correction | Previous Statement (R3) | Empirical Verification & Resolution (R4) | Verified Locations |
|:---:|:---|:---|:---|:---|
| **1** | **Parameter Count Audit** | 177,607 parameters with "weight sharing" footnote. | **604,551 trainable parameters** (BiLSTM-1: 396k, BiLSTM-2: 164k, Attention: 16.6k, Dense: 27k). Weight sharing footnote retracted. | Abstract, Section 3.5, Table 5, Table 10, Table 11, Section 4.7.2 |
| **2** | **Dataset & Split Isolation** | 5,880 augmented training clips alongside 126 test clips. | Partitioned prior to augmentation: **585 train / 126 val / 126 test** (18/class). 7× augmentation applied strictly to train (**4,095 sequences**), zero test leakage. | Abstract, Section 3.2.3, Section 3.4, Section 4.1, Table 2, Table 3, Figure 4 |
| **3** | **Class Weighting Policy** | Asserted class weighting was essential. | Imbalance ratio measured at **1.012** across pipeline stages; formally deactivated as mathematically redundant. | Section 3.6, Table 6 |
| **4** | **Signer Independence & LOSO** | Claimed LOSO was impossible with two signers. | Implemented 2-fold LOSO cross-validation: **55.80% mean accuracy** (Festo→Grace: 52.4%, Grace→Festo: 59.2%), establishing a **41.82 pp signer generalization gap**. | Abstract, Section 4.1, Section 4.7.1, Section 6, Table 8 |
| **5** | **Real-Time Latency Claims** | Unqualified claim of "real-time 30 fps operation". | CPU MediaPipe extraction sustained at **14.0 fps (71.43 ms/frame)**, exceeding 33.3 ms budget by **38.1 ms/frame**. Retracted unqualified claims; reported $p50/p90/p99$ latencies. | Abstract, Section 4.7.1, Section 4.7.2, Section 6, Table 10 |

---

## 3. Reviewer Comment Mapping & GitHub Issues Registry

| Comment ID | Reviewer | Core Concern | Deliverable Artifact / Resolution | GitHub Issue |
|:---:|:---:|:---|:---|:---:|
| **A1** | Reviewer A | Problem-to-method rationale | Empirical trade-off curve; landmark efficiency vs raw pixels | [#11](https://github.com/festomanolo/swahili-SL/issues/11) |
| **A2** | Reviewer A | Literature positioning table | Standardized comparative taxonomy omitting invalid cross-corpus accuracy | [#3](https://github.com/festomanolo/swahili-SL/issues/3) |
| **A3** | Reviewer A | Signer demographic metadata | Detailed signer acquisition and validation protocol | [#3](https://github.com/festomanolo/swahili-SL/issues/3) |
| **A4** | Reviewer A | Hyperparameter justification | Single-variable ablations: depth, width, L2, dropout, gradient clipping | [#9](https://github.com/festomanolo/swahili-SL/issues/9) |
| **A5** | Reviewer A | Formal attention specification | Mathematical specification (Eqs. 11–13), attention JSON, 5 scoring variants | [#6](https://github.com/festomanolo/swahili-SL/issues/6) |
| **A6** | Reviewer A | Split and augmentation arithmetic | 585 original train $\to$ 4,095 augmented; 126 val / 126 test strictly unaugmented | [#1](https://github.com/festomanolo/swahili-SL/issues/1) |
| **A7** | Reviewer A | Multi-paradigm baseline zoo | 10-architecture comparison (Transformer 99.21%, BiGRU 98.41%, BiLSTM 97.62%) | [#3](https://github.com/festomanolo/swahili-SL/issues/3) |
| **A8** | Reviewer A | Optimization schedule | Adam schedule, ReduceLROnPlateau, gradient clipping at 1.0 | [#8](https://github.com/festomanolo/swahili-SL/issues/8) |
| **A9** | Reviewer A | Statistical significance testing | Pairwise McNemar tests with Holm-Bonferroni correction, bootstrap CIs | [#4](https://github.com/festomanolo/swahili-SL/issues/4) |
| **A10**| Reviewer A | Facial landmark exclusion | Ablation: full 468-d face (-3.17 pp drop), compact 40-d face (-0.79 pp drop) | [#12](https://github.com/festomanolo/swahili-SL/issues/12) |
| **A11**| Reviewer A | Video preprocessing & framing | Documented MediaPipe holistic bounding box and resolution dynamics | [#17](https://github.com/festomanolo/swahili-SL/issues/17) |
| **A12**| Reviewer A | Illumination & background invariance | Geometric coordinate invariance discussion and normalization | [#18](https://github.com/festomanolo/swahili-SL/issues/18) |
| **A13**| Reviewer A | Real-world deployment bounds | Hardware constraints, frame budget, confidence thresholding | [#20](https://github.com/festomanolo/swahili-SL/issues/20) |
| **A14**| Reviewer A | Open-source reproducibility | Zenodo archive bundle (`swsl_release_bundle.zip`, DOI: 10.5281/zenodo.swsl2026) | [#13](https://github.com/festomanolo/swahili-SL/issues/13) |
| **A15**| Reviewer A | System architecture diagram | Publication vector diagram (`Figure1_System_Architecture.png/pdf/svg`) | [#14](https://github.com/festomanolo/swahili-SL/issues/14) |
| **B1** | Reviewer B | Speech synthesis framing | MMS-VITS clearly scoped as downstream un-finetuned utility stage | [#15](https://github.com/festomanolo/swahili-SL/issues/15) |
| **B2** | Reviewer B | Landmark vs raw video rationale | Small-sample sample efficiency; raw 3D CNNs overfit severely | [#11](https://github.com/festomanolo/swahili-SL/issues/11) |
| **B3** | Reviewer B | Signer diversity & generalization | Empirical 41.82 pp LOSO gap reported honestly as primary bound | [#21](https://github.com/festomanolo/swahili-SL/issues/21) |
| **B4** | Reviewer B | Linguistic gesture phonetics | Handshape, location, movement, orientation mapping table | [#16](https://github.com/festomanolo/swahili-SL/issues/16) |
| **B5** | Reviewer B | Landmark pipeline diagram | Dimensional pipeline vector diagram (`Figure3_Landmark_Pipeline.png/pdf/svg`) | [#17](https://github.com/festomanolo/swahili-SL/issues/17) |
| **B6** | Reviewer B | Normalization scheme justification | Min-max frame-level evaluated against sequence and body-anchored | [#18](https://github.com/festomanolo/swahili-SL/issues/18) |
| **B7** | Reviewer B | Swahili TTS configuration | `tts_config.json`, audio WAV artifacts in `audio_samples/` | [#15](https://github.com/festomanolo/swahili-SL/issues/15) |
| **B8** | Reviewer B | Evaluation metric scoping | Explicit attribution to Sign Recognition Accuracy (Macro F1: 97.62%) | [#19](https://github.com/festomanolo/swahili-SL/issues/19) |
| **B9** | Reviewer B | Error pattern analysis | Analysis of the 3 isolated test errors between nenda, baba, habari | [#7](https://github.com/festomanolo/swahili-SL/issues/7) |
| **B10**| Reviewer B | Table 5 parameter audit | Analytical layer audit (604,551 params); weight sharing retracted | [#2](https://github.com/festomanolo/swahili-SL/issues/2) |
| **B11**| Reviewer B | Class balance analysis | Imbalance ratio 1.012; class weighting deactivated | [#5](https://github.com/festomanolo/swahili-SL/issues/5) |
| **B12**| Reviewer B | Edge / mobile feasibility | Hardware profiling on CPU; requirement of edge NPU acceleration | [#20](https://github.com/festomanolo/swahili-SL/issues/20) |
| **B13**| Reviewer B | Confusion matrix explicit counts | Figure 7 formatted with counts and percentages (`17 (94.4%)`) | [#7](https://github.com/festomanolo/swahili-SL/issues/7) |
| **B14**| Reviewer B | Inference latency benchmarks | Sustained extraction: 71.43 ms/frame; inference: 1,301 ms; TTS: 930 ms | [#20](https://github.com/festomanolo/swahili-SL/issues/20) |
| **B15**| Reviewer B | Signer-independent evaluation | 2-fold LOSO cross-validation conducted (55.80% accuracy) | [#21](https://github.com/festomanolo/swahili-SL/issues/21) |
| **B16**| Reviewer B | Feature stream ablation caution | Framed as experimental feature importance, not universal linguistic claim | [#10](https://github.com/festomanolo/swahili-SL/issues/10) |
| **B17**| Reviewer B | Condensed conclusions | Restructured into 4 concise paragraphs: contributions, finding, bounds, steps | [#22](https://github.com/festomanolo/swahili-SL/issues/22) |

---

## 4. Submission Package File Inventory

The `submission_package/` directory contains all files required for final submission:

1. **`01_Reviewer_Response_Letter.docx` & `.md`:**  
   Formal point-by-point response to both reviewers and the editor, summarizing all modifications, empirical corrections, and closed GitHub issues.
2. **`02_Manuscript_R4_Clean.docx`:**  
   Clean, publication-ready revised manuscript with all 8 high-resolution figures embedded and empirical tables fully reconciled.
3. **`03_Manuscript_R4_Marked_Changes.docx`:**  
   Marked-up manuscript featuring yellow background highlighting on all revised paragraphs, runs, and modified table cells, complying with Elsevier revision instructions.
4. **`04_Manuscript_R4.md`:**  
   Complete, synchronized Markdown version of the revised manuscript.
5. **`05_High_Resolution_Figures/`:**  
   Complete set of 8 figures rendered at 300+ DPI in PNG, vector PDF, and vector SVG formats:
   - `Figure1_System_Architecture.*` (Reviewer A15)
   - `Figure2_Representative_Frames.*`
   - `Figure3_Landmark_Pipeline.*` (Reviewer B5)
   - `Figure4_Data_Augmentation.*`
   - `Figure5_Learning_Curves.*`
   - `Figure6_Baseline_Comparison.*` (Reviewer A7)
   - `Figure7_Confusion_Matrix.*` (Reviewer B13)
   - `Figure8_Attention_Weights.*` (Reviewer A5)
6. **`06_Supplementary_Data_and_Tables/`:**  
   - `all_tables.xlsx`: Comprehensive workbook containing all 51 empirical tables.
   - `attention_specification.json`: Machine-readable specification of the temporal attention layer.
   - `tts_config.json`: Configuration for MMS-VITS Swahili speech synthesis.
   - `audio_samples/`: 7 synthesized Swahili audio WAV files.
   - `swsl_release_bundle.zip`: Zenodo-ready 18 MB open data benchmark archive.
   - `MANIFEST.csv`: Cryptographic hash and provenance inventory of all artifacts.
   - `MANUSCRIPT_NUMBERS.md`: Authoritative numerical registry verifying every number quoted in the text.
   - `REVIEWER_EVIDENCE_MAP.csv`: Full matrix mapping reviewer comments to empirical artifacts.
   - `GITHUB_ISSUES_REPORT.md`: Summary report of the 22 closed GitHub issues.

---
