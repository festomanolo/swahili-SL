# SwSL: Swahili Sign Language isolated-gesture landmark dataset and benchmark (v1.0)

Companion data for *A Swahili Sign Language Recognition Using Bidirectional Long Short-Term
Memory with Temporal Attention* (Journal of Computing Theories and Applications).

Dataset DOI: [10.5281/zenodo.24731106](https://doi.org/10.5281/zenodo.24731106)

## What is in the dataset

- **837 clips** of **7 isolated SwSL gestures**: nenda (go), njema (good), mama (mother),
  hedhi (menstruation), kula (eat), baba (father), habari (hi).
- **2 signers**, pseudonymized as **S1** and **S2**. Each recorded 60 repetitions per gesture.
  840 clips were recorded and 3 unreadable files were excluded.
- Each frame holds **258 MediaPipe Holistic values**: 33 pose landmarks × (x, y, z, visibility) = 132,
  then 21 left-hand landmarks × (x, y, z) = 63, then 21 right-hand landmarks × (x, y, z) = 63.
  A hand that is not detected in a frame is stored as zeros.
- Raw length is 15–176 frames (mean 25.7). 835 clips were recorded at 30 fps and 2 at 60 fps.
- **No video, no face landmarks and no pixel data** are distributed.

## Layout

| Path | Contents |
|---|---|
| `landmarks/sequences/<clip_id>.npy` | One clip at its original length, `float32 (t, 258)` |
| `landmarks/swsl_landmarks_v1.npz` | All clips, standardized to 60 frames: `X (837, 60, 258)`, `y`, `classes`, `signers`, `clip_ids`, `raw_lengths`, `train_idx`, `val_idx`, `test_idx`. `X` is **not** normalized |
| `landmarks/normalization_constants.npz` | `min`, `max`, `range` per feature, fitted on the augmented training partition only |
| `labels.csv` | clip_id, class, class_index, signer_id, repetition, original_length_frames, fps, width, height |
| `splits/train.csv`, `val.csv`, `test.csv` | The fixed stratified partition: 585 / 126 / 126 clips (18 test clips per class), `random_state = 42`, made before augmentation |
| `splits/loso_*` | The two leave-one-signer-out folds |
| `code/` | Loader, evaluation script, the benchmark training script, the full pipeline notebook (landmark extraction to tables) |
| `configs/` | Hyperparameters (manuscript Table 6), attention specification, configuration of the seed-1 run |
| `model/swsl_bilstm_attention.keras` | The trained BiLSTM-attention reference model (seed 1) |
| `results/` | Source files of the manuscript tables, per-run metrics and predictions for every seed, training histories |
| `DATA_CARD.md` | Collection, validation, consent, intended use and limitations |
| `MANIFEST.sha256` | Checksums of every file |

## Quick start

```bash
pip install -r code/requirements.txt
python code/swsl_loader.py .        # prints partition shapes and class counts
python code/evaluate.py .           # released model on the test partition: 97.62% (123/126)
```

```python
import sys; sys.path.insert(0, 'code')
from swsl_loader import load_swsl
d = load_swsl('.')                  # normalized, partitioned arrays
d['X_train'].shape                  # (585, 60, 258)
```

## Benchmark protocols

1. **Signer-dependent.** Train on `train`, select on `val`, report on `test`. Both signers
   appear in all three partitions, so this measures recognition of unseen repetitions by
   known signers. Augmentation (7×: original, temporal stretch 0.9 and 1.1, Gaussian jitter
   σ = 0.01 and 0.02, shift +5 and −5 frames) applies to the training partition only.
2. **Leave-one-signer-out (LOSO).** Train on one signer, test on the other (two folds).

To retrain the ten benchmark architectures:

```bash
cd code && SWSL_DATA=../landmarks SWSL_SEEDS=1,2,3 python train_benchmark.py
```

The ten architectures, their mean ± SD over three initialization seeds, and the ablation
results are in `results/tables/`.

## Licence

Data CC BY 4.0; code MIT (see `LICENSE`). Please cite the dataset and the article (`CITATION.cff`).
