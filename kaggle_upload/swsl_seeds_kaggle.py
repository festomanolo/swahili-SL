# SwSL benchmark: additional initialization seeds (Kaggle GPU)
# Generated from SwSL_Reviewer_Response_Pipeline_FIXED_(1).ipynb (preset "quick").
# Trains the 10 benchmark architectures for the seeds in SEEDS_TO_RUN under the exact
# protocol that produced the seed-1 results, using the released 258-d landmark file.
import os, sys, json, math, time, glob, random, gc, re, platform, subprocess, zipfile, warnings
from pathlib import Path
from collections import Counter
import numpy as np, pandas as pd
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers, regularizers
from sklearn.model_selection import train_test_split
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, f1_score,
                             precision_recall_fscore_support, confusion_matrix,
                             cohen_kappa_score, matthews_corrcoef, roc_auc_score,
                             average_precision_score, top_k_accuracy_score, log_loss)
warnings.filterwarnings('ignore')

SEEDS_TO_RUN = [int(s) for s in os.environ.get('SWSL_SEEDS', '2,3').split(',')]
EPOCHS = int(os.environ.get('SWSL_EPOCHS', '40'))      # the 'quick' preset value
ONLY = os.environ.get('SWSL_ONLY')                      # optional: one model name, for testing

for g in tf.config.list_physical_devices('GPU'):
    try: tf.config.experimental.set_memory_growth(g, True)
    except Exception: pass

def _find(name):
    hits = glob.glob(f'/kaggle/input/**/{name}', recursive=True) + glob.glob(f'./**/{name}', recursive=True)
    if os.environ.get('SWSL_DATA'): hits = [os.path.join(os.environ['SWSL_DATA'], name)] + hits
    hits = [h for h in hits if os.path.exists(h)]
    assert hits, f'{name} not found: add the swsl dataset as notebook input'
    return hits[0]

WORK = os.environ.get('SWSL_OUT', '/kaggle/working/swsl_seeds' if os.path.isdir('/kaggle') else './swsl_seeds')
OUT_DIR = WORK; RUN_DIR = f'{WORK}/runs'; CKPT_DIR = f'{WORK}/ckpt'
FORCE_RETRAIN = False

# ---- configuration: values copied from the notebook's 'quick' preset ----
SEQ_LEN = 60
N_CLASSES = 7
POSE_DIM, HAND_DIM, FACE_DIM = 33 * 4, 21 * 3, 468 * 3
FEAT_DIM = POSE_DIM + 2 * HAND_DIM
FULL_DIM = FEAT_DIM
LENGTH_MODE = 'pad_truncate'
NORMALIZATION = 'train_stats'
SPLIT_SEED = 42
TRAIN_FRAC, VAL_FRAC, TEST_FRAC = 0.70, 0.15, 0.15
AUG_STRETCH = [0.9, 1.1]; AUG_NOISE = [0.01, 0.02]; AUG_SHIFT = [5, -5]; AUG_SEED = 1234
_LEFT_SHIFT_AUGMENTATION_ACTIVE = any(s > 0 for s in AUG_SHIFT)
FAST_RECURRENT = True
BATCH_SIZE = 32
LR = 5e-4; CLIPNORM = 1.0; L2_REG = 1e-3; REC_DROPOUT = 0.2; DENSE_DROP = [0.4, 0.3]
ES_PATIENCE = 30; RLR_PATIENCE = 10; RLR_FACTOR = 0.5; MIN_LR = 1e-6
RUN_RAW_FRAME_BASELINES = False
CLASS_WEIGHT = None          # imbalance ratio 1.012 in the seed-1 run: weighting disabled
KERAS3 = int(keras.__version__.split('.')[0]) >= 3


class mp_holistic:   # MediaPipe Holistic topology (mediapipe 0.10.21), embedded so MediaPipe is not needed
    POSE_CONNECTIONS = frozenset([(0, 1), (0, 4), (1, 2), (2, 3), (3, 7), (4, 5), (5, 6), (6, 8), (9, 10), (11, 12), (11, 13), (11, 23), (12, 14), (12, 24), (13, 15), (14, 16), (15, 17), (15, 19), (15, 21), (16, 18), (16, 20), (16, 22), (17, 19), (18, 20), (23, 24), (23, 25), (24, 26), (25, 27), (26, 28), (27, 29), (27, 31), (28, 30), (28, 32), (29, 31), (30, 32)])
    HAND_CONNECTIONS = frozenset([(0, 1), (0, 5), (0, 17), (1, 2), (2, 3), (3, 4), (5, 6), (5, 9), (6, 7), (7, 8), (9, 10), (9, 13), (10, 11), (11, 12), (13, 14), (13, 17), (14, 15), (15, 16), (17, 18), (18, 19), (19, 20)])

def set_all_seeds(s):
    os.environ['PYTHONHASHSEED'] = str(s)
    random.seed(s); np.random.seed(s); tf.random.set_seed(s)
    try: keras.utils.set_random_seed(s)
    except Exception: pass


# ---- cell 17: length standardization and normalizer ----

def standardize_length(seq, T=SEQ_LEN, mode=LENGTH_MODE):
    """Variable-length landmark sequence -> fixed (T, D). Zero rows mark padding."""
    D = seq.shape[1] if seq.ndim > 1 else FULL_DIM
    if len(seq) == 0:
        return np.zeros((T, D), np.float32)
    if mode == 'resample':
        idx = np.linspace(0, len(seq) - 1, T).round().astype(int)
        return seq[idx].astype(np.float32)
    if len(seq) >= T:
        return seq[:T].astype(np.float32)
    return np.concatenate([seq, np.zeros((T - len(seq), D), np.float32)]).astype(np.float32)

def _blocks(dim):
    """Byte-offset layout of the cached vector, as (offset, size, n_coords) triples."""
    out = [(0, POSE_DIM, 4), (POSE_DIM, HAND_DIM, 3), (POSE_DIM + HAND_DIM, HAND_DIM, 3)]
    if dim > FEAT_DIM:
        out.append((FEAT_DIM, dim - FEAT_DIM, 3))
    return out

def body_anchor(seq):
    """Translate every landmark to the mid-shoulder origin, scale by shoulder width."""
    out = seq.copy()
    for t in range(len(out)):
        px = out[t, :POSE_DIM].reshape(33, 4)
        if not np.any(px[:, :3]):
            continue
        mid   = (px[L_SH, :3] + px[R_SH, :3]) / 2.0
        width = float(np.linalg.norm(px[L_SH, :2] - px[R_SH, :2])) or 1.0
        px[:, :3] = (px[:, :3] - mid) / width
        out[t, :POSE_DIM] = px.ravel()
        for off, size, nc in _blocks(out.shape[1])[1:]:
            blk = out[t, off:off + size].reshape(-1, nc)
            if np.any(blk):
                out[t, off:off + size] = ((blk - mid[:nc]) / width).ravel()
    return out

class Normalizer:
    """Min-max normalizer with an explicitly scoped fit. See the table above."""

    def __init__(self, mode=NORMALIZATION):
        self.mode = mode
        self.min_ = self.max_ = self.range_ = None

    def fit(self, X_train):
        if self.mode == 'train_stats':
            flat = X_train.reshape(-1, X_train.shape[-1])
            live = np.any(flat != 0, axis=1)          # drop padded / undetected frames
            flat = flat[live] if live.any() else flat
            self.min_ = flat.min(axis=0)
            self.max_ = flat.max(axis=0)
            rng = (self.max_ - self.min_).astype(np.float32)
            rng[rng == 0] = 1.0
            self.range_ = rng
        return self

    def transform(self, X):
        if self.mode == 'train_stats':
            return ((X - self.min_) / self.range_).astype(np.float32)
        if self.mode == 'per_sequence':
            mn = X.min(axis=1, keepdims=True); mx = X.max(axis=1, keepdims=True)
            rng = mx - mn; rng[rng == 0] = 1.0
            return ((X - mn) / rng).astype(np.float32)
        if self.mode == 'per_frame':
            mn = X.min(axis=2, keepdims=True); mx = X.max(axis=2, keepdims=True)
            rng = mx - mn; rng[rng == 0] = 1.0
            return ((X - mn) / rng).astype(np.float32)
        if self.mode == 'body_anchored':
            return np.stack([body_anchor(s) for s in X]).astype(np.float32)
        raise ValueError(f'unknown normalization mode: {self.mode}')

    def transform_inplace(self, X):
        """Normalize a freshly built array in place. Halves peak memory, which matters for
        the 1662-dimensional face-inclusive view: an out-of-place transform would hold two
        multi-gigabyte copies at once."""
        if self.mode == 'train_stats':
            X -= self.min_
            X /= self.range_
            return X
        return self.transform(X)

    def spec(self):
        d = {'mode': self.mode, 'description': {
            'train_stats':   'min/max per coordinate dimension over all non-padded frames '
                             'of the training split only; constants are fixed and released '
                             'with the model',
            'per_sequence':  'min/max per coordinate dimension within each clip',
            'per_frame':     'min/max within each frame across its coordinate dimensions',
            'body_anchored': 'mid-shoulder origin, shoulder-width scale, applied per frame',
        }[self.mode]}
        if self.min_ is not None:
            d.update({'fitted_dims': int(self.min_.size),
                      'min_of_mins': float(self.min_.min()),
                      'max_of_maxes': float(self.max_.max())})
        return d

# ---- cell 21: augmentation ----

def temporal_stretch(seq, alpha, T=SEQ_LEN):
    """Eq. (2): resample on a rescaled time axis, then re-standardize the length."""
    live = int(np.any(seq != 0, axis=1).sum()) or len(seq)
    core = seq[:live]
    n_out = max(int(round(live * alpha)), 2)
    idx = np.linspace(0, live - 1, n_out).round().astype(int)
    return standardize_length(core[idx], T, 'pad_truncate')

def add_noise(seq, sigma, rng):
    """Eq. (3): additive Gaussian jitter on detected frames only; padding stays zero."""
    out = seq.copy()
    live = np.any(out != 0, axis=1)
    if live.any():
        out[live] += rng.normal(0.0, sigma, out[live].shape).astype(np.float32)
    return out

def temporal_shift(seq, k):
    """Shift the sequence by k frames, zero-filling the vacated end."""
    out = np.zeros_like(seq)
    if k >= 0:
        out[k:] = seq[:len(seq) - k]
    else:
        out[:len(seq) + k] = seq[-k:]
    return out

VARIANT_NAMES = (['original']
                 + [f'stretch_{a}' for a in AUG_STRETCH]
                 + [f'noise_{s}'   for s in AUG_NOISE]
                 + [f'shift_{k:+d}' for k in AUG_SHIFT])

N_VARIANTS = len(VARIANT_NAMES)

def apply_variant(seq, vi, rng):
    if vi == 0:
        return seq
    vi -= 1
    if vi < len(AUG_STRETCH):
        return temporal_stretch(seq, AUG_STRETCH[vi])
    vi -= len(AUG_STRETCH)
    if vi < len(AUG_NOISE):
        return add_noise(seq, AUG_NOISE[vi], rng)
    vi -= len(AUG_NOISE)
    return temporal_shift(seq, AUG_SHIFT[vi])

def augment(X, y, g=None, seed=AUG_SEED):
    """Deterministic 7x expansion. Returns (X_aug, y_aug, g_aug, variant_tag, source_idx)."""
    rng = np.random.default_rng(seed)
    Xa = np.empty((len(X) * N_VARIANTS,) + X.shape[1:], np.float32)
    ya = np.empty(len(X) * N_VARIANTS, y.dtype)
    ga = np.empty(len(X) * N_VARIANTS, object)
    tag = np.empty(len(X) * N_VARIANTS, object)
    src = np.empty(len(X) * N_VARIANTS, np.int64)
    k = 0
    for i in range(len(X)):
        for vi in range(N_VARIANTS):
            Xa[k] = apply_variant(X[i], vi, rng)
            ya[k] = y[i]
            ga[k] = g[i] if g is not None else ''
            tag[k] = VARIANT_NAMES[vi]
            src[k] = i
            k += 1
    return Xa, ya, ga, tag, src

# ---- cell 25: model zoo ----

try:
    from keras.saving import register_keras_serializable as _reg
except Exception:
    from tensorflow.keras.utils import register_keras_serializable as _reg

# ------------------------------------------------------- temporal attention
@_reg(package='swsl')
class TemporalAttention(layers.Layer):
    """Attention over time, reducing (B, T, d) to (B, d).

    score_type:
      'additive'   e_t = v^T tanh(W h_t + b)        (Bahdanau; Eq. 11, the published choice)
      'general'    e_t = q^T W h_t                  (Luong general)
      'dot_scaled' e_t = (q . h_t) / sqrt(d)        (scaled dot product with a learned query)
    """

    def __init__(self, score_type='additive', **kw):
        super().__init__(**kw)
        self.score_type = score_type
        self.supports_masking = True

    def build(self, input_shape):
        d = int(input_shape[-1])
        self.d = d
        if self.score_type == 'additive':
            self.W = self.add_weight(shape=(d, d), name='att_W',
                                     initializer='glorot_uniform', trainable=True)
            self.b = self.add_weight(shape=(d,), name='att_b',
                                     initializer='zeros', trainable=True)
            self.v = self.add_weight(shape=(d, 1), name='att_v',
                                     initializer='glorot_uniform', trainable=True)
        elif self.score_type == 'general':
            self.W = self.add_weight(shape=(d, d), name='att_W',
                                     initializer='glorot_uniform', trainable=True)
            self.q = self.add_weight(shape=(d,), name='att_q',
                                     initializer='glorot_uniform', trainable=True)
        else:
            self.q = self.add_weight(shape=(d,), name='att_q',
                                     initializer='glorot_uniform', trainable=True)
        super().build(input_shape)

    def scores(self, h):
        if self.score_type == 'additive':                       # Eq. (11)
            u = tf.tanh(tf.tensordot(h, self.W, axes=1) + self.b)
            return tf.squeeze(tf.tensordot(u, self.v, axes=1), -1)
        if self.score_type == 'general':
            u = tf.tensordot(h, self.W, axes=1)
            return tf.reduce_sum(u * self.q, axis=-1)
        return tf.reduce_sum(h * self.q, axis=-1) / math.sqrt(float(self.d))

    def weights_for(self, h, mask=None):
        e = self.scores(h)                                      # (B, T)
        if mask is not None:
            e += (1.0 - tf.cast(mask, e.dtype)) * -1e9           # padded frames get no mass
        return tf.nn.softmax(e, axis=1)                         # Eq. (12)

    def call(self, h, mask=None):
        a = self.weights_for(h, mask)
        return tf.reduce_sum(h * tf.expand_dims(a, -1), axis=1)  # Eq. (13)

    def compute_mask(self, inputs, mask=None):
        return None                                              # time axis is consumed

    def compute_output_shape(self, input_shape):
        return (input_shape[0], input_shape[-1])

    def get_config(self):
        return {**super().get_config(), 'score_type': self.score_type}

# ------------------------------------------------ transformer position code
@_reg(package='swsl')
class PositionalEmbedding(layers.Layer):
    """Learned absolute position embedding added to the projected input sequence."""

    def __init__(self, seq_len, d_model, **kw):
        super().__init__(**kw)
        self.seq_len, self.d_model = seq_len, d_model

    def build(self, input_shape):
        self.pos = self.add_weight(shape=(self.seq_len, self.d_model), name='pos',
                                   initializer='random_normal', trainable=True)
        super().build(input_shape)

    def call(self, x):
        return x + self.pos[tf.newaxis, :tf.shape(x)[1], :]

    def get_config(self):
        return {**super().get_config(), 'seq_len': self.seq_len, 'd_model': self.d_model}

# --------------------------------------------------- skeleton graph network
def build_adjacency():
    """Normalized adjacency over the 75 landmark nodes: 33 pose + 21 + 21 hand.

    Edges come from the real MediaPipe topology (POSE_CONNECTIONS, HAND_CONNECTIONS), plus
    two links joining each pose wrist to the root of the corresponding hand graph.
    """
    V = 33 + 21 + 21
    A = np.zeros((V, V), np.float32)
    for i, j in mp_holistic.POSE_CONNECTIONS:
        A[i, j] = A[j, i] = 1.0
    for base in (33, 54):
        for i, j in mp_holistic.HAND_CONNECTIONS:
            A[base + i, base + j] = A[base + j, base + i] = 1.0
    A[15, 33] = A[33, 15] = 1.0        # left pose wrist  <-> left hand root
    A[16, 54] = A[54, 16] = 1.0        # right pose wrist <-> right hand root
    A += np.eye(V, dtype=np.float32)   # self loops
    d = np.power(A.sum(1), -0.5)
    return (A * d[:, None] * d[None, :]).astype(np.float32)

ADJ = build_adjacency()
N_NODES = ADJ.shape[0]
print(f'Skeleton graph: {N_NODES} nodes, '
      f'{int((ADJ > 0).sum() - N_NODES) // 2} undirected edges '
      f'(MediaPipe pose + hand topology)')

@_reg(package='swsl')
class LandmarkGraph(layers.Layer):
    """(B, T, 258) -> (B, T, 75, 4). Hand blocks are padded with a unit visibility channel."""

    def call(self, x):
        B, T = tf.shape(x)[0], tf.shape(x)[1]
        pose = tf.reshape(x[..., :POSE_DIM], (B, T, 33, 4))
        lh = tf.reshape(x[..., POSE_DIM:POSE_DIM + HAND_DIM], (B, T, 21, 3))
        rh = tf.reshape(x[..., POSE_DIM + HAND_DIM:FEAT_DIM], (B, T, 21, 3))
        ones = tf.ones((B, T, 21, 1), x.dtype)
        return tf.concat([pose, tf.concat([lh, ones], -1),
                          tf.concat([rh, ones], -1)], axis=2)

    def compute_output_shape(self, s):
        return (s[0], s[1], N_NODES, 4)

@_reg(package='swsl')
class GraphConv(layers.Layer):
    """Spatial graph convolution: H' = A_norm H W, applied at every time step."""

    def __init__(self, units, **kw):
        super().__init__(**kw)
        self.units = units

    def build(self, input_shape):
        self.kernel = self.add_weight(shape=(int(input_shape[-1]), self.units),
                                      name='gc_kernel', initializer='glorot_uniform')
        self.bias = self.add_weight(shape=(self.units,), name='gc_bias',
                                    initializer='zeros')
        self.A = self.add_weight(shape=ADJ.shape, name='adjacency',
                                 initializer=keras.initializers.Constant(ADJ),
                                 trainable=False)
        super().build(input_shape)

    def call(self, x):
        x = tf.einsum('vu,btuc->btvc', self.A, x)
        return tf.nn.relu(tf.tensordot(x, self.kernel, axes=1) + self.bias)

    def get_config(self):
        return {**super().get_config(), 'units': self.units}

    def compute_output_shape(self, s):
        return (s[0], s[1], s[2], self.units)

# ------------------------------------------------------------- shared parts
def _rnn(units, return_sequences, kind='lstm', bidirectional=True, l2=L2_REG,
         dropout=REC_DROPOUT):
    """One recurrent layer. FAST_RECURRENT puts dropout on the inputs so cuDNN stays usable."""
    kw = dict(units=units, return_sequences=return_sequences,
              kernel_regularizer=regularizers.l2(l2))
    if FAST_RECURRENT:
        kw.update(dropout=dropout, recurrent_dropout=0.0)
        # If left-shifting augmentation is active, cuDNN cannot be used due to
        # non-right-padded masks. _LEFT_SHIFT_AUGMENTATION_ACTIVE is defined in cell -dv8XR5tQ2cs.
        if globals().get('_LEFT_SHIFT_AUGMENTATION_ACTIVE', False):
            kw.update(use_cudnn=False)
    else:
        kw.update(dropout=0.0, recurrent_dropout=dropout)

    cell = layers.LSTM(**kw) if kind == 'lstm' else layers.GRU(**kw)
    return layers.Bidirectional(cell) if bidirectional else cell

def _inp(dim):
    return keras.Input(shape=(SEQ_LEN, dim), name='landmark_sequence')

def _head(x, n_cls, l2=L2_REG, drops=DENSE_DROP, use_bn=True, widths=(128, 64)):
    """Dense classification head: BN -> Dense(128) -> Drop -> BN -> Dense(64) -> Drop -> softmax."""
    for w, p in zip(widths, drops):
        if use_bn:
            x = layers.BatchNormalization()(x)
        x = layers.Dense(w, activation='relu', kernel_regularizer=regularizers.l2(l2))(x)
        x = layers.Dropout(p)(x)
    return layers.Dense(n_cls, activation='softmax', name='class_posterior')(x)

# ------------------------------------------------------------ PROPOSED MODEL

@_reg(package='swsl')
class SafeGlobalAveragePooling1D(layers.Layer):
    """Mask-aware GlobalAveragePooling1D preventing 0/0 division when all frames are masked."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.supports_masking = True

    def call(self, inputs, mask=None):
        if mask is not None:
            mask_cast = tf.cast(mask, inputs.dtype)
            mask_exp = tf.expand_dims(mask_cast, -1)
            sum_val = tf.reduce_sum(inputs * mask_exp, axis=1)
            count = tf.reduce_sum(mask_exp, axis=1)
            safe_count = tf.maximum(count, 1.0)
            return sum_val / safe_count
        return tf.reduce_mean(inputs, axis=1)

    def compute_mask(self, inputs, mask=None):
        return None

    def compute_output_shape(self, input_shape):
        return (input_shape[0], input_shape[-1])

@_reg(package='swsl')
class SafeGlobalMaxPooling1D(layers.Layer):
    """Mask-aware GlobalMaxPooling1D safely handling masked frames."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.supports_masking = True

    def call(self, inputs, mask=None):
        if mask is not None:
            mask_exp = tf.expand_dims(mask, -1)
            inputs_masked = tf.where(mask_exp, inputs, -1e9)
            res = tf.reduce_max(inputs_masked, axis=1)
            return tf.where(tf.equal(res, -1e9), 0.0, res)
        return tf.reduce_max(inputs, axis=1)

    def compute_mask(self, inputs, mask=None):
        return None

    def compute_output_shape(self, input_shape):
        return (input_shape[0], input_shape[-1])

def build_proposed(dim, n_cls, *, bidirectional=True, n_layers=2, units=(128, 64),
                   pooling='attention', score_type='additive', use_bn=True,
                   l2=L2_REG, dropout=REC_DROPOUT, dense_drops=DENSE_DROP,
                   use_masking=True, kind='lstm'):
    """The proposed architecture. Every argument is one ablatable design decision (A4)."""
    inp = _inp(dim)
    x = layers.Masking(mask_value=0.0, name='masking')(inp) if use_masking else inp
    need_seq = pooling in ('attention', 'mean', 'max')
    for li in range(n_layers):
        last = (li == n_layers - 1)
        x = _rnn(units[min(li, len(units) - 1)], return_sequences=(not last) or need_seq,
                 kind=kind, bidirectional=bidirectional, l2=l2, dropout=dropout)(x)
        if use_bn and not last:
            x = layers.BatchNormalization()(x)
    if pooling == 'attention':
        x = TemporalAttention(score_type=score_type, name='temporal_attention')(x)
    elif pooling == 'mean':
        x = SafeGlobalAveragePooling1D(name='mean_pool')(x)
    elif pooling == 'max':
        x = SafeGlobalMaxPooling1D(name='max_pool')(x)
    name = (f'{"bi" if bidirectional else "uni"}{kind}{n_layers}x'
            f'{"-".join(str(u) for u in units[:n_layers])}_{pooling}')
    return keras.Model(inp, _head(x, n_cls, l2, dense_drops, use_bn), name=name)

# ------------------------------------------------------ LANDMARK BASELINES
def build_mlp(dim, n_cls):
    """Reviewer A comment 7: MLP. No temporal structure at all — the flattened sequence."""
    inp = _inp(dim)
    x = layers.Flatten()(inp)
    x = layers.Dense(256, activation='relu', kernel_regularizer=regularizers.l2(L2_REG))(x)
    x = layers.Dropout(0.5)(x)
    x = layers.Dense(128, activation='relu', kernel_regularizer=regularizers.l2(L2_REG))(x)
    return keras.Model(inp, _head(x, n_cls), name='mlp')

def build_tcnn(dim, n_cls):
    """Temporal 1-D CNN over the landmark sequence: local motion, no long-range recurrence."""
    inp = _inp(dim)
    x = inp
    for f in (128, 64):
        x = layers.Conv1D(f, 5, padding='same', activation='relu',
                          kernel_regularizer=regularizers.l2(L2_REG))(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling1D(2)(x)
    x = layers.GlobalAveragePooling1D()(x)
    return keras.Model(inp, _head(x, n_cls), name='temporal_cnn')

def build_cnn_lstm_landmark(dim, n_cls):
    """Convolutional front end feeding a recurrent back end, on landmarks."""
    inp = _inp(dim)
    x = layers.Conv1D(128, 5, padding='same', activation='relu',
                      kernel_regularizer=regularizers.l2(L2_REG))(inp)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling1D(2)(x)
    x = _rnn(128, return_sequences=False, bidirectional=False)(x)
    return keras.Model(inp, _head(x, n_cls), name='cnn_lstm_landmark')

def build_uni_lstm(dim, n_cls):
    return build_proposed(dim, n_cls, bidirectional=False, pooling='last')

def build_uni_gru(dim, n_cls):
    return build_proposed(dim, n_cls, bidirectional=False, pooling='last', kind='gru')

def build_bigru(dim, n_cls):
    return build_proposed(dim, n_cls, pooling='last', kind='gru')

def build_bilstm_plain(dim, n_cls):
    """The proposed network with attention replaced by the last hidden state."""
    return build_proposed(dim, n_cls, pooling='last')

def build_transformer(dim, n_cls, d_model=128, heads=4, blocks=2, ff_mult=2):
    """Self-attention without recurrence."""
    inp = _inp(dim)
    x = layers.Dense(d_model, name='input_projection')(inp)
    x = PositionalEmbedding(SEQ_LEN, d_model, name='positional_embedding')(x)
    for b in range(blocks):
        a = layers.MultiHeadAttention(heads, d_model // heads, name=f'mha_{b}')(x, x)
        x = layers.LayerNormalization()(layers.Add()([x, layers.Dropout(0.1)(a)]))
        f = layers.Dense(d_model * ff_mult, activation='relu')(x)
        f = layers.Dense(d_model)(f)
        x = layers.LayerNormalization()(layers.Add()([x, layers.Dropout(0.1)(f)]))
    x = layers.GlobalAveragePooling1D()(x)
    return keras.Model(inp, _head(x, n_cls), name=f'transformer_{blocks}L')

def build_stgcn(dim, n_cls):
    """Spatio-temporal graph network over the real MediaPipe skeleton (A7: skeleton models).

    Requires the 258-d view: the graph is defined over 33 pose + 21 + 21 hand nodes.
    """
    assert dim == FEAT_DIM, 'ST-GCN requires the 258-d pose+hands view'
    inp = _inp(dim)
    x = LandmarkGraph(name='to_graph')(inp)                  # (B, T, 75, 4)
    for f in (64, 128):
        x = GraphConv(f)(x)                                  # spatial
        x = layers.Conv2D(f, (9, 1), padding='same', activation='relu',
                          kernel_regularizer=regularizers.l2(L2_REG))(x)   # temporal
        x = layers.BatchNormalization()(x)
    x = layers.GlobalAveragePooling2D()(x)                   # pool over time and nodes
    return keras.Model(inp, _head(x, n_cls), name='stgcn')

# ----------------------------------------------------- RAW-PIXEL BASELINES
FRAME_HW = 64

def build_frame_cnn(n_cls):
    """Frame-wise CNN, spatial only: per-frame features averaged over time.

    This is the baseline that supports the Introduction's claim (A1) that a landmark
    representation is the right choice for a corpus of this size.
    """
    inp = keras.Input(shape=(SEQ_LEN, FRAME_HW, FRAME_HW, 1), name='frame_sequence')
    c = keras.Sequential([
        layers.Conv2D(32, 3, padding='same', activation='relu'), layers.MaxPooling2D(2),
        layers.Conv2D(64, 3, padding='same', activation='relu'), layers.MaxPooling2D(2),
        layers.Conv2D(128, 3, padding='same', activation='relu'), layers.MaxPooling2D(2),
        layers.GlobalAveragePooling2D()], name='frame_encoder')
    x = layers.TimeDistributed(c)(inp)
    x = layers.GlobalAveragePooling1D()(x)
    return keras.Model(inp, _head(x, n_cls), name='frame_cnn')

def build_cnn_lstm_raw(n_cls):
    """Learned spatial features with temporal recurrence, on raw frames."""
    inp = keras.Input(shape=(SEQ_LEN, FRAME_HW, FRAME_HW, 1), name='frame_sequence')
    c = keras.Sequential([
        layers.Conv2D(32, 3, padding='same', activation='relu'), layers.MaxPooling2D(2),
        layers.Conv2D(64, 3, padding='same', activation='relu'), layers.MaxPooling2D(2),
        layers.Conv2D(128, 3, padding='same', activation='relu'), layers.MaxPooling2D(2),
        layers.GlobalAveragePooling2D()], name='frame_encoder')
    x = layers.TimeDistributed(c)(inp)
    x = _rnn(128, return_sequences=False, bidirectional=False)(x)
    return keras.Model(inp, _head(x, n_cls), name='cnn_lstm_raw')

# ------------------------------------------------------------- the registry
LANDMARK_MODELS = {
    'MLP (flattened landmarks)':            build_mlp,
    'Temporal CNN (1-D)':                   build_tcnn,
    'CNN-LSTM (landmarks)':                 build_cnn_lstm_landmark,
    'Unidirectional LSTM':                  build_uni_lstm,
    'Unidirectional GRU':                   build_uni_gru,
    'BiGRU':                                build_bigru,
    'BiLSTM (no attention)':                build_bilstm_plain,
    'Transformer encoder (2 layers)':       build_transformer,
    'ST-GCN (skeleton graph)':              build_stgcn,
}
RAW_MODELS = {
    'Frame-wise CNN (raw 64x64)':           build_frame_cnn,
    'CNN-LSTM hybrid (raw 64x64)':          build_cnn_lstm_raw,
}
PROPOSED = 'BiLSTM + temporal attention (proposed)'

print(f'\nLandmark architectures: {len(LANDMARK_MODELS)}  + the proposed model')
print(f'Raw-pixel architectures: {len(RAW_MODELS)} '
      f'({"enabled" if RUN_RAW_FRAME_BASELINES else "disabled"})')



# ---- cell 29: training harness ----

def run_key(tag, seed):
    safe = re.sub(r'[^A-Za-z0-9]+', '_', tag).strip('_')[:60]
    return f'{safe}__seed{seed}'

def load_run(tag, seed, want_model=False):
    """A completed run from the registry, or None if it must be trained.

    `want_model` also requires the serialized weights, so a caller that needs the model
    object (the attention analysis, the parameter audit) is not handed a metrics-only
    record.
    """
    if FORCE_RETRAIN:
        return None
    k = run_key(tag, seed)
    mj = f'{RUN_DIR}/{k}.json'
    if not os.path.exists(mj):
        return None
    try:
        r = json.load(open(mj))
        for fld, fn in (('pred', f'{RUN_DIR}/{k}_pred.npy'),
                        ('proba', f'{RUN_DIR}/{k}_proba.npy')):
            r[fld] = np.load(fn) if os.path.exists(fn) else None
        if want_model:
            mf = f'{RUN_DIR}/{k}.keras'
            if not os.path.exists(mf):
                return None
            r['model'] = keras.models.load_model(mf)
        r['cached'] = True
        return r
    except Exception:
        return None

def save_run(tag, seed, rec):
    k = run_key(tag, seed)
    if rec.get('pred') is not None:
        np.save(f'{RUN_DIR}/{k}_pred.npy', np.asarray(rec['pred']))
    if rec.get('proba') is not None:
        np.save(f'{RUN_DIR}/{k}_proba.npy', np.asarray(rec['proba'], np.float32))
    meta = {x: rec[x] for x in rec if x not in ('pred', 'proba', 'model')}
    json.dump(meta, open(f'{RUN_DIR}/{k}.json', 'w'), indent=2, default=str)

def evaluate_predictions(y_true, proba):
    """Every metric the manuscript reports, plus the ones the reviewers should see."""
    # Sanitize proba array: replace NaN with a very small positive number to prevent log_loss from failing
    proba = np.nan_to_num(proba, nan=1.0/N_CLASSES, posinf=1.0/N_CLASSES, neginf=1.0/N_CLASSES)
    row_sums = proba.sum(axis=-1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    proba = proba / row_sums

    pred = proba.argmax(1)
    labels = np.arange(N_CLASSES)
    onehot = np.eye(N_CLASSES)[y_true]
    m = {
        'accuracy': float(accuracy_score(y_true, pred)),
        'balanced_accuracy': float(balanced_accuracy_score(y_true, pred)),
        'macro_f1': float(f1_score(y_true, pred, average='macro', labels=labels,
                                   zero_division=0)),
        'weighted_f1': float(f1_score(y_true, pred, average='weighted', labels=labels,
                                      zero_division=0)),
        'cohen_kappa': float(cohen_kappa_score(y_true, pred, labels=labels)),
        'mcc': float(matthews_corrcoef(y_true, pred)) if len(set(y_true)) > 1 else np.nan,
        'log_loss': float(log_loss(y_true, proba, labels=labels)),
    }
    p, r, f, s = precision_recall_fscore_support(y_true, pred, labels=labels,
                                                 zero_division=0)
    m.update({'macro_precision': float(p.mean()), 'macro_recall': float(r.mean())})
    try:
        m['top2_accuracy'] = float(top_k_accuracy_score(y_true, proba, k=2, labels=labels))
        m['macro_auc'] = float(roc_auc_score(onehot, proba, average='macro',
                                             multi_class='ovr'))
        m['macro_ap'] = float(average_precision_score(onehot, proba, average='macro'))
    except Exception:
        m.update({'top2_accuracy': np.nan, 'macro_auc': np.nan, 'macro_ap': np.nan})
    return m

def train_once(build_fn, data, seed, tag, epochs=EPOCHS, verbose=0, keep_model=False,
               save_model=False, class_weight='auto', batch_size=BATCH_SIZE):
    """Train one model under the shared protocol. Cached runs are returned untouched."""
    cached = load_run(tag, seed, want_model=keep_model)
    if cached is not None:
        print(f'    seed {seed}: acc={cached["accuracy"]*100:.2f}%  '
              f'macroF1={cached["macro_f1"]*100:.2f}%   [cached]')
        return cached

    keras.backend.clear_session()
    gc.collect()
    set_all_seeds(seed)

    is_raw = data.get('raw', False)
    model = build_fn() if is_raw else build_fn(data['dim'], N_CLASSES)
    model.compile(optimizer=keras.optimizers.Adam(learning_rate=LR, clipnorm=CLIPNORM),
                  loss='sparse_categorical_crossentropy', metrics=['accuracy'])

    ckpt = f'{CKPT_DIR}/{run_key(tag, seed)}.weights.h5'
    cbs = [
        keras.callbacks.EarlyStopping(monitor='val_loss', patience=ES_PATIENCE,
                                      restore_best_weights=True, verbose=0),
        keras.callbacks.ReduceLROnPlateau(monitor='val_loss', factor=RLR_FACTOR,
                                          patience=RLR_PATIENCE, min_lr=MIN_LR, verbose=0),
        keras.callbacks.ModelCheckpoint(ckpt, monitor='val_accuracy', mode='max',
                                        save_best_only=True, save_weights_only=True,
                                        verbose=0),
    ]
    cw = CLASS_WEIGHT if class_weight == 'auto' else class_weight
    t0 = time.time()
    if is_raw:
        hist = model.fit(data['train'], validation_data=data['val'], epochs=epochs,
                         class_weight=cw, callbacks=cbs, verbose=verbose)
    else:
        hist = model.fit(data['Xtr'], data['ytr'],
                         validation_data=(data['Xva'], data['yva']),
                         epochs=epochs, batch_size=batch_size, class_weight=cw,
                         callbacks=cbs, verbose=verbose)
    train_time = time.time() - t0

    # ModelCheckpoint kept the best-validation-accuracy weights; EarlyStopping restored the
    # best-validation-loss weights. Report the checkpointed model, as Section 3.6 states.
    if os.path.exists(ckpt):
        try:
            model.load_weights(ckpt)
        except Exception:
            pass

    proba = (model.predict(data['test'], verbose=0) if is_raw
             else model.predict(data['Xte'], verbose=0))
    y_true = data['yte']
    rec = evaluate_predictions(y_true, proba)
    rec.update({
        'tag': tag, 'seed': seed, 'model_name': model.name,
        'epochs_run': int(len(hist.history['loss'])),
        'best_epoch': int(np.argmin(hist.history['val_loss']) + 1),
        'train_time_s': round(train_time, 1),
        'params': int(model.count_params()),
        'final_train_accuracy': float(hist.history['accuracy'][-1]),
        'best_val_accuracy': float(max(hist.history['val_accuracy'])),
        'best_val_loss': float(min(hist.history['val_loss'])),
        'pred': proba.argmax(1), 'proba': proba, 'cached': False,
    })

    hdf = pd.DataFrame(hist.history)
    hdf.insert(0, 'epoch', np.arange(1, len(hdf) + 1))
    hdf.to_csv(f'{OUT_DIR}/histories/{run_key(tag, seed)}.csv', index=False)
    rec['history_file'] = f'histories/{run_key(tag, seed)}.csv'
    rec['history'] = {k: [float(x) for x in v] for k, v in hist.history.items()}
    save_run(tag, seed, rec)

    print(f'    seed {seed}: acc={rec["accuracy"]*100:.2f}%  '
          f'macroF1={rec["macro_f1"]*100:.2f}%  '
          f'({rec["epochs_run"]} epochs, best @{rec["best_epoch"]}, '
          f'{train_time:.0f}s, {rec["params"]:,} params)')
    if keep_model or save_model:
        try:
            model.save(f'{RUN_DIR}/{run_key(tag, seed)}.keras')
        except Exception as e:
            print(f'      (could not serialize the model: {e})')
    if keep_model:
        rec['model'] = model
    else:
        del model
        keras.backend.clear_session()
        gc.collect()
    return rec

def run_multi_seed(build_fn, data, tag, seeds=None, keep_best_model=False, **kw):
    """Train the same architecture under several initializations; aggregate mean +/- std."""
    seeds = seeds or SEEDS
    runs = [train_once(build_fn, data, s, tag, **kw) for s in seeds]
    agg = {'tag': tag, 'runs': runs, 'seeds': list(seeds),
           'params': runs[0].get('params', np.nan)}
    for met in ('accuracy', 'macro_f1', 'balanced_accuracy', 'macro_precision',
                'macro_recall', 'cohen_kappa', 'mcc', 'macro_auc', 'top2_accuracy',
                'log_loss', 'train_time_s', 'epochs_run'):
        vals = np.array([r.get(met, np.nan) for r in runs], float)
        agg[f'{met}_mean'] = float(np.nanmean(vals))
        agg[f'{met}_std'] = float(np.nanstd(vals))
        agg[f'{met}_values'] = [None if v is None or np.isnan(v) else float(v)
                                for v in vals]
    best_i = int(np.nanargmax([r['accuracy'] for r in runs]))
    agg['best'] = runs[best_i]
    agg['best_seed'] = seeds[best_i]
    if keep_best_model:
        agg['best'] = train_once(build_fn, data, seeds[best_i], tag, keep_model=True, **kw)
    return agg


for d in (OUT_DIR, RUN_DIR, CKPT_DIR, f'{OUT_DIR}/histories'):
    os.makedirs(d, exist_ok=True)
# =========================== data ===========================================
def _load_landmarks():
    try:
        return dict(np.load(_find('swsl_landmarks_v1.npz'), allow_pickle=True))
    except AssertionError:          # Kaggle upload: the file was split in two parts
        p1 = np.load(_find('swsl_part1.npz'), allow_pickle=True)
        p2 = dict(np.load(_find('swsl_part2.npz'), allow_pickle=True))
        p2['X'] = np.concatenate([p1['X'], p2['X']])
        return p2
D = _load_landmarks()
NC = np.load(_find('normalization_constants.npz'))
X_raw = D['X'].astype(np.float32)
y_idx = D['y'].astype(np.int64)
CLASS_LIST = [str(c) for c in D['classes']]
N_CLASSES = len(CLASS_LIST)
g_raw = D['signers']
SIGNERS = sorted(set(g_raw))

def stratified_split(y, seed=SPLIT_SEED):
    idx = np.arange(len(y))
    tr, tmp = train_test_split(idx, test_size=(VAL_FRAC + TEST_FRAC), stratify=y, random_state=seed)
    rel = TEST_FRAC / (VAL_FRAC + TEST_FRAC)
    va, te = train_test_split(tmp, test_size=rel, stratify=y[tmp], random_state=seed)
    return np.sort(tr), np.sort(va), np.sort(te)

tr_i, va_i, te_i = stratified_split(y_idx)
for a, b, n in ((tr_i, D['train_idx'], 'train'), (va_i, D['val_idx'], 'val'), (te_i, D['test_idx'], 'test')):
    assert np.array_equal(a, np.sort(b)), f'{n} partition differs from the released one'
print(f'Partition reproduced: {len(tr_i)}/{len(va_i)}/{len(te_i)}')

PRIMARY = slice(0, FEAT_DIM)
X_tr_aug, y_tr_aug, g_tr_aug, aug_tag, aug_src = augment(X_raw[tr_i], y_idx[tr_i], g_raw[tr_i])
norm = Normalizer().fit(X_tr_aug)
nmin = NC['min'] if 'min' in NC.files else NC[NC.files[0]]
dmax = float(np.abs(norm.min_ - nmin).max())
print(f'Augmented training set: {X_tr_aug.shape}; max |min - released min| = {dmax:.2e}')
assert dmax < 1e-5, 'normalization constants differ: the training data is not the seed-1 data'
DATA = {'Xtr': norm.transform(X_tr_aug), 'ytr': y_tr_aug,
        'Xva': norm.transform(X_raw[va_i]), 'yva': y_idx[va_i],
        'Xte': norm.transform(X_raw[te_i]), 'yte': y_idx[te_i], 'dim': FEAT_DIM}

ENV = {'python': sys.version.split()[0], 'tensorflow': tf.__version__, 'keras': keras.__version__,
       'numpy': np.__version__, 'platform': platform.platform(),
       'gpu': [g.name for g in tf.config.list_physical_devices('GPU')] or None}
try:
    ENV['gpu_name'] = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                                     capture_output=True, text=True).stdout.strip() or None
except Exception:
    ENV['gpu_name'] = None
print(json.dumps(ENV, indent=2))
json.dump({'env': ENV, 'seeds': SEEDS_TO_RUN, 'epochs': EPOCHS, 'batch_size': BATCH_SIZE, 'lr': LR},
          open(f'{OUT_DIR}/kaggle_run_info.json', 'w'), indent=2)

# =========================== training =======================================
JOBS = [('proposed', build_proposed)] + list(LANDMARK_MODELS.items())
if ONLY:
    JOBS = [j for j in JOBS if j[0] == ONLY]
t_all = time.time()
for seed in SEEDS_TO_RUN:
    for tag, fn in JOBS:
        print(f'\n--- {tag}  seed {seed}', flush=True)
        t0 = time.time()
        r = train_once(fn, DATA, seed, tag, epochs=EPOCHS)
        print(f'    {time.time()-t0:.0f}s  epochs_run={r["epochs_run"]} best_epoch={r["best_epoch"]}', flush=True)
        with zipfile.ZipFile('/kaggle/working/swsl_seeds.zip' if os.path.isdir('/kaggle/working')
                             else f'{WORK}.zip', 'w', zipfile.ZIP_DEFLATED) as z:
            for p in Path(WORK).rglob('*'):
                if p.is_file() and '/ckpt/' not in str(p):
                    z.write(p, p.relative_to(Path(WORK).parent))
print(f'\nAll done in {(time.time()-t_all)/60:.1f} min. Download swsl_seeds.zip from the Output tab.')
