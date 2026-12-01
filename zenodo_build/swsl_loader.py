"""Load the SwSL landmark dataset.

    from swsl_loader import load_swsl
    d = load_swsl('path/to/SwSL_v1.0')           # fixed-length, normalized arrays + partitions
    d['X_train'].shape  -> (585, 60, 258)

Feature order per frame (258 values): 33 pose landmarks x (x, y, z, visibility) = 132,
then 21 left-hand landmarks x (x, y, z) = 63, then 21 right-hand landmarks x (x, y, z) = 63.
Frames with no detection and padding frames are all-zero.
"""
from pathlib import Path
import csv
import numpy as np

SEQ_LEN = 60


def standardize_length(seq, T=SEQ_LEN):
    """Zero-pad or truncate a (t, 258) sequence to (T, 258), as in the paper."""
    seq = np.asarray(seq, np.float32)
    if len(seq) >= T:
        return seq[:T]
    return np.concatenate([seq, np.zeros((T - len(seq), seq.shape[1]), np.float32)])


def normalize(X, constants):
    """Train-set min-max normalization (constants fitted on the augmented training partition)."""
    return ((X - constants['min']) / constants['range']).astype(np.float32)


def load_sequence(root, clip_id):
    """One clip at its original length, shape (t, 258)."""
    return np.load(Path(root) / 'landmarks' / 'sequences' / f'{clip_id}.npy')


def load_labels(root):
    with open(Path(root) / 'labels.csv') as f:
        return list(csv.DictReader(f))


def load_swsl(root, normalized=True):
    root = Path(root)
    d = np.load(root / 'landmarks' / 'swsl_landmarks_v1.npz', allow_pickle=True)
    X = d['X']
    if normalized:
        X = normalize(X, np.load(root / 'landmarks' / 'normalization_constants.npz'))
    out = {'classes': [str(c) for c in d['classes']], 'signers': d['signers'],
           'clip_ids': d['clip_ids'], 'raw_lengths': d['raw_lengths'], 'X': X, 'y': d['y'].astype(np.int64)}
    for part in ('train', 'val', 'test'):
        idx = np.sort(d[f'{part}_idx'])
        out[f'{part}_idx'] = idx
        out[f'X_{part}'] = X[idx]
        out[f'y_{part}'] = out['y'][idx]
    return out


if __name__ == '__main__':
    import sys
    d = load_swsl(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
    print('classes:', d['classes'])
    for p in ('train', 'val', 'test'):
        print(f'{p:5s}', d[f'X_{p}'].shape, np.bincount(d[f'y_{p}']).tolist())
    print('signers:', sorted(set(d['signers'])))
