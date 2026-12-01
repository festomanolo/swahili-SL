"""Evaluate the released BiLSTM-attention model on the fixed SwSL test partition.

    python code/evaluate.py [path/to/SwSL_v1.0]

Expected output: test accuracy 97.62% (123 of 126 clips), macro F1 97.62%.
"""
import os, sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault('SWSL_OUT', str(Path.cwd() / 'swsl_eval_scratch'))

import numpy as np
import keras
import swsl_models  # noqa: F401  registers the custom layers (TemporalAttention, ...)
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from swsl_loader import load_swsl

d = load_swsl(ROOT)
model = keras.models.load_model(ROOT / 'model' / 'swsl_bilstm_attention.keras')
pred = model.predict(d['X_test'], verbose=0).argmax(1)
acc = accuracy_score(d['y_test'], pred)
f1 = f1_score(d['y_test'], pred, average='macro')
print(f'Test clips      : {len(pred)}')
print(f'Correct         : {(pred == d["y_test"]).sum()}')
print(f'Test accuracy   : {acc*100:.2f}%')
print(f'Macro F1        : {f1*100:.2f}%')
print('Confusion matrix (rows = true, cols = predicted):')
print('classes:', d['classes'])
print(confusion_matrix(d['y_test'], pred))
