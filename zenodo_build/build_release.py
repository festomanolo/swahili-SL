"""Build the SwSL Zenodo deposit (v1.0) from the study files.

Signer names are replaced by the pseudonyms S1 and S2 everywhere. No video, no face
landmarks and no pixel data are included.

Usage: python build_release.py            -> builds zenodo_release/SwSL_v1.0 and the zip
"""
import csv, hashlib, json, os, shutil, sys, zipfile
from pathlib import Path
import numpy as np

SW = Path('/Volumes/MacX/Sw')
HERE = Path(__file__).resolve().parent
OUT = SW / 'zenodo_release' / 'SwSL_v1.0'
RESULTS_SRC = Path(os.environ.get('SWSL_RESULTS', SW / 'outputs'))   # tables after the 3-seed update
RUNS_SRC = Path(os.environ.get('SWSL_RUNS', SW / 'runs'))
PSEUDO = {'Britney': 'S1', 'Grace': 'S2'}
FEAT = 258
SEQ_LEN = 60


def scrub(text):
    for real, p in PSEUDO.items():
        text = text.replace(real, p)
    return text.replace('/Volumes/MacX/Sw', '<project_root>')


def copy_scrubbed(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(scrub(Path(src).read_text(encoding='utf-8')), encoding='utf-8')


def standardize(seq, T=SEQ_LEN):
    if len(seq) >= T:
        return seq[:T].astype(np.float32)
    return np.concatenate([seq, np.zeros((T - len(seq), seq.shape[1]), np.float32)]).astype(np.float32)


if OUT.exists():
    shutil.rmtree(OUT)
for d in ('landmarks/sequences', 'splits', 'code', 'configs', 'results/tables',
          'results/histories', 'results/runs', 'model'):
    (OUT / d).mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------ arrays
D = np.load(SW / 'swsl_release' / 'swsl_landmarks_v1.npz', allow_pickle=True)
signers = np.array([PSEUDO[s] for s in D['signers']], dtype=object)
clip_ids = np.array([scrub(c) for c in D['clip_ids']], dtype=object)
classes = [str(c) for c in D['classes']]

inv = {r['clip_id']: r for r in csv.DictReader(
    open(SW / 'backup_seed1_2026-12-01' / 'outputs' / 'tables' / 'inventory_study_corpus.csv'))}

rows = []
for k, (cid_real, cid) in enumerate(zip(D['clip_ids'], clip_ids)):
    full = np.load(SW / 'landmark_cache' / f'{cid_real}.npy')        # (T, 1662): pose, LH, RH, face
    seq = full[:, :FEAT].astype(np.float32)                           # face stream dropped
    assert np.array_equal(standardize(seq), D['X'][k]), f'mismatch for {cid_real}'
    np.save(OUT / 'landmarks' / 'sequences' / f'{cid}.npy', seq)
    r = inv[str(cid_real)]
    rows.append({'clip_id': cid, 'class': classes[int(D['y'][k])], 'class_index': int(D['y'][k]),
                 'signer_id': signers[k], 'repetition': int(r['take']),
                 'original_length_frames': int(D['raw_lengths'][k]),
                 'fps': float(r['fps']), 'width': int(r['width']), 'height': int(r['height'])})

np.savez_compressed(OUT / 'landmarks' / 'swsl_landmarks_v1.npz', X=D['X'], y=D['y'],
                    classes=np.array(classes, dtype=object), signers=signers,
                    clip_ids=clip_ids, raw_lengths=D['raw_lengths'],
                    train_idx=D['train_idx'], val_idx=D['val_idx'], test_idx=D['test_idx'])
shutil.copy(SW / 'swsl_release' / 'normalization_constants.npz', OUT / 'landmarks')

with open(OUT / 'labels.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)

# ------------------------------------------------------------------ splits
def write_split(name, idx):
    with open(OUT / 'splits' / f'{name}.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['index', 'clip_id', 'class', 'signer_id'])
        for i in idx:
            w.writerow([int(i), clip_ids[i], classes[int(D['y'][i])], signers[i]])

for name in ('train', 'val', 'test'):
    write_split(name, np.sort(D[f'{name}_idx']))
for a, b in (('S1', 'S2'), ('S2', 'S1')):
    tr = np.where(signers == a)[0]; te = np.where(signers == b)[0]
    write_split(f'loso_train_{a}_test_{b}_TRAIN', tr)
    write_split(f'loso_train_{a}_test_{b}_TEST', te)

# ------------------------------------------------------------------ code & configs
for f in ('swsl_loader.py', 'swsl_models.py', 'evaluate.py', 'train_benchmark.py', 'requirements.txt'):
    shutil.copy(HERE / f, OUT / 'code' / f)
nb = json.load(open(SW / 'SwSL_Reviewer_Response_Pipeline_FIXED_(1).ipynb'))
for c in nb['cells']:
    if c['cell_type'] == 'code':
        c['outputs'] = []; c['execution_count'] = None
(OUT / 'code' / 'full_pipeline_extraction_to_tables.ipynb').write_text(scrub(json.dumps(nb, indent=1)))
copy_scrubbed(SW / 'swsl_release' / 'config.json', OUT / 'configs' / 'config_seed1_run.json')
copy_scrubbed(SW / 'swsl_release' / 'attention_specification.json', OUT / 'configs' / 'attention_specification.json')
shutil.copy(HERE / 'hyperparameters.json', OUT / 'configs' / 'hyperparameters.json')
shutil.copy(SW / 'swsl_release' / 'label_to_text.json', OUT / 'configs')
shutil.copy(SW / 'swsl_release' / 'swsl_bilstm_attention.keras', OUT / 'model')

# ------------------------------------------------------------------ results
TABLES = ['table07_baseline_comparison', 'table08_per_class_metrics', 'table09_ablation_study',
          'table_signer_independent', 'table_signer_independent_per_class',
          'table_convergence_summary', 'table_mcnemar_tests', 'all_runs_metrics',
          'table_seed_level_tests', 'table_split_per_class', 'table_signer_distribution',
          'table_overall_metrics_proposed', 'table08b_per_class_metrics_multiseed']
for t in TABLES:
    for ext in ('.csv', '.md'):
        p = RESULTS_SRC / 'tables' / f'{t}{ext}'
        if p.exists():
            copy_scrubbed(p, OUT / 'results' / 'tables' / f'{t}{ext}')
for p in sorted((RESULTS_SRC / 'histories').glob('*.csv')):
    copy_scrubbed(p, OUT / 'results' / 'histories' / scrub(p.name))
for p in sorted(RUNS_SRC.glob('*.json')):
    copy_scrubbed(p, OUT / 'results' / 'runs' / scrub(p.name))
for p in sorted(RUNS_SRC.glob('*_pred.npy')):
    shutil.copy(p, OUT / 'results' / 'runs' / scrub(p.name))

# ------------------------------------------------------------------ docs
for f in ('README.md', 'DATA_CARD.md', 'LICENSE', 'CITATION.cff'):
    shutil.copy(HERE / f, OUT / f)

# ------------------------------------------------------------------ checks
leaks = []
for p in OUT.rglob('*'):
    if p.is_file() and p.suffix in ('.csv', '.md', '.json', '.py', '.ipynb', '.txt', '.cff'):
        t = p.read_text(encoding='utf-8', errors='ignore')
        for real in list(PSEUDO) + ['/Volumes/MacX']:
            if real in t:
                leaks.append((str(p.relative_to(OUT)), real))
    if p.is_file() and any(real in p.name for real in PSEUDO):
        leaks.append((p.name, 'filename'))
assert not leaks, f'identifying strings left in the release: {leaks[:10]}'
assert len(list((OUT / 'landmarks' / 'sequences').glob('*.npy'))) == 837

with open(OUT / 'MANIFEST.sha256', 'w') as f:
    for p in sorted(OUT.rglob('*')):
        if p.is_file() and p.name != 'MANIFEST.sha256':
            f.write(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(OUT)}\n')

zpath = OUT.parent / 'SwSL_v1.0.zip'
with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in sorted(OUT.rglob('*')):
        if p.is_file():
            z.write(p, Path('SwSL_v1.0') / p.relative_to(OUT))
print(f'OK: {OUT}  ->  {zpath} ({zpath.stat().st_size/1e6:.1f} MB)')
