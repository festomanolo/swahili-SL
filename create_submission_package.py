#!/usr/bin/env python3
"""
create_submission_package.py
Assembles the complete, organized submission bundle for Elsevier / JCTA Editorial Manager.
"""

import os
import shutil

PACKAGE_DIR = "submission_package"

def assemble_package():
    print(f"Assembling JCTA Revision R4 submission package in '{PACKAGE_DIR}'...")
    if os.path.exists(PACKAGE_DIR):
        shutil.rmtree(PACKAGE_DIR)
    os.makedirs(PACKAGE_DIR, exist_ok=True)
    
    # 1. Documents
    shutil.copy2("outputs/REVIEWER_RESPONSE_LETTER.docx", os.path.join(PACKAGE_DIR, "01_Reviewer_Response_Letter.docx"))
    shutil.copy2("outputs/REVIEWER_RESPONSE_LETTER.md", os.path.join(PACKAGE_DIR, "01_Reviewer_Response_Letter.md"))
    shutil.copy2("SwSL_JCTA_Manuscript-R4.docx", os.path.join(PACKAGE_DIR, "02_Manuscript_R4_Clean.docx"))
    shutil.copy2("SwSL_JCTA_Manuscript-R4-Marked.docx", os.path.join(PACKAGE_DIR, "03_Manuscript_R4_Marked_Changes.docx"))
    shutil.copy2("SwSL_JCTA_Manuscript-R4.md", os.path.join(PACKAGE_DIR, "04_Manuscript_R4.md"))
    if os.path.exists("outputs/07_Submission_Verification_Report.md"):
        shutil.copy2("outputs/07_Submission_Verification_Report.md", os.path.join(PACKAGE_DIR, "07_Submission_Verification_Report.md"))
    
    # 2. High-resolution Figures
    fig_dir = os.path.join(PACKAGE_DIR, "05_High_Resolution_Figures")
    os.makedirs(fig_dir, exist_ok=True)
    
    fig_map = [
        ("Figure1_System_Architecture", "outputs/figures/fig_system_architecture"),
        ("Figure2_Representative_Frames", "outputs/figures/fig02_representative_frames"),
        ("Figure3_Landmark_Pipeline", "outputs/figures/fig_landmark_pipeline"),
        ("Figure4_Data_Augmentation", "outputs/figures/fig03_augmentation"),
        ("Figure5_Learning_Curves", "outputs/figures/fig04_learning_curves"),
        ("Figure6_Baseline_Comparison", "outputs/figures/fig05_baseline_comparison"),
        ("Figure7_Confusion_Matrix", "outputs/figures/fig06_confusion_matrix_counts"),
        ("Figure8_Attention_Weights", "outputs/figures/fig07_attention_weights"),
    ]
    
    for prefix, src_base in fig_map:
        for ext in [".png", ".pdf", ".svg"]:
            src_file = src_base + ext
            if os.path.exists(src_file):
                dst_file = os.path.join(fig_dir, f"{prefix}{ext}")
                shutil.copy2(src_file, dst_file)
                print(f"  Copied {src_file} -> {dst_file}")
                
    # 3. Supplementary Data and Tables
    supp_dir = os.path.join(PACKAGE_DIR, "06_Supplementary_Data_and_Tables")
    os.makedirs(supp_dir, exist_ok=True)
    
    supp_files = [
        ("outputs/all_tables.xlsx", "all_tables.xlsx"),
        ("outputs/MANIFEST.csv", "MANIFEST.csv"),
        ("outputs/MANUSCRIPT_NUMBERS.md", "MANUSCRIPT_NUMBERS.md"),
        ("outputs/REVIEWER_EVIDENCE_MAP.csv", "REVIEWER_EVIDENCE_MAP.csv"),
        ("outputs/GITHUB_ISSUES_REPORT.md", "GITHUB_ISSUES_REPORT.md"),
        ("outputs/attention_specification.json", "attention_specification.json"),
        ("outputs/tts_config.json", "tts_config.json"),
        ("swsl_release_bundle.zip", "swsl_release_bundle.zip"),
    ]
    for src, dst in supp_files:
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(supp_dir, dst))
            print(f"  Copied {src} -> {dst}")
            
    # Audio samples
    audio_dst = os.path.join(supp_dir, "audio_samples")
    if os.path.exists("outputs/audio"):
        shutil.copytree("outputs/audio", audio_dst, dirs_exist_ok=True)
        print("  Copied audio samples.")
        
    print(f"\nSubmission package assembled successfully in '{PACKAGE_DIR}'!")

if __name__ == "__main__":
    assemble_package()
