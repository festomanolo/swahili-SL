"""Train the 10 SwSL benchmark architectures. Env: SWSL_DATA (folder with swsl_landmarks_v1.npz and normalization_constants.npz), SWSL_SEEDS (default 2,3; the paper uses 1,2,3), SWSL_EPOCHS (default 40), SWSL_OUT."""
import swsl_models as _M
globals().update({k: v for k, v in vars(_M).items() if not k.startswith("__")})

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
