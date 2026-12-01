"""Aggregate the benchmark runs over initialization seeds 1-3.

python aggregate_seeds.py <runs_dir> <out_dir>
Writes table07_baseline_comparison.{csv,md}, table_seed_level_runs.csv,
fig05_baseline_comparison.{png,pdf} and table7.json (for the manuscript script).
SD is the sample standard deviation (ddof = 1) over seeds.
"""
import json, sys
from pathlib import Path
import numpy as np

RUNS, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
SEEDS = (1, 2, 3)
N_TEST = 126
MODELS = [  # tag, display name (as in the manuscript), family, input, parameters
    ('Transformer_encoder_2_layers', 'Transformer encoder (2 layers)', 'Self-attention', '258-d landmarks'),
    ('Unidirectional_LSTM', 'Unidirectional LSTM', 'Recurrent', '258-d landmarks'),
    ('BiGRU', 'BiGRU', 'Recurrent', '258-d landmarks'),
    ('ST_GCN_skeleton_graph', 'ST-GCN (skeleton graph)', 'Graph convolutional', '75-node graph'),
    ('proposed', 'BiLSTM + attention', 'Recurrent + attention', '258-d landmarks'),
    ('Temporal_CNN_1_D', 'Temporal CNN (1-D)', 'Convolutional', '258-d landmarks'),
    ('Unidirectional_GRU', 'Unidirectional GRU', 'Recurrent', '258-d landmarks'),
    ('BiLSTM_no_attention', 'BiLSTM (no attention)', 'Recurrent', '258-d landmarks'),
    ('CNN_LSTM_landmarks', 'CNN-LSTM (landmarks)', 'Convolutional + recurrent', '258-d landmarks'),
    ('MLP_flattened_landmarks', 'MLP (flattened landmarks)', 'Feed-forward', '60 × 258 flat'),
]

rows, seed_rows = [], []
for tag, name, fam, inp in MODELS:
    runs = []
    for s in SEEDS:
        p = RUNS / f'{tag}__seed{s}.json'
        assert p.exists(), f'missing {p}'
        runs.append(json.load(open(p)))
    acc = np.array([r['accuracy'] for r in runs]) * 100
    f1 = np.array([r['macro_f1'] for r in runs]) * 100
    params = {r['params'] for r in runs}
    assert len(params) == 1, (tag, params)
    for r in runs:
        seed_rows.append(dict(model=name, seed=r['seed'], accuracy=round(r['accuracy'] * 100, 2),
                              correct=int(round(r['accuracy'] * N_TEST)), macro_f1=round(r['macro_f1'] * 100, 2),
                              epochs_run=r['epochs_run'], best_epoch=r['best_epoch'],
                              train_time_s=r['train_time_s'], best_val_accuracy=round(r['best_val_accuracy'] * 100, 2)))
    rows.append(dict(model=name, tag=tag, family=fam, input=inp, params=f'{params.pop():,}',
                     acc_mean=float(acc.mean()), acc_sd=float(acc.std(ddof=1)),
                     f1_mean=float(f1.mean()), f1_sd=float(f1.std(ddof=1)),
                     acc_seeds=[round(a, 2) for a in acc], correct=[int(round(a * N_TEST / 100)) for a in acc],
                     best_epochs=[r['best_epoch'] for r in runs], epochs_run=[r['epochs_run'] for r in runs]))

rows.sort(key=lambda r: -r['acc_mean'])
json.dump(rows, open(OUT / 'table7.json', 'w'), indent=1)

hdr = ['Model', 'Family', 'Input', 'Test accuracy (%)', 'Macro F1 (%)', 'Correct of 126 (seeds 1/2/3)', 'Parameters']
lines = [hdr] + [[r['model'], r['family'], r['input'], f"{r['acc_mean']:.2f} +/- {r['acc_sd']:.2f}",
                  f"{r['f1_mean']:.2f} +/- {r['f1_sd']:.2f}", '/'.join(map(str, r['correct'])), r['params']] for r in rows]
import csv
with open(OUT / 'table07_baseline_comparison.csv', 'w', newline='') as f:
    csv.writer(f).writerows(lines)
with open(OUT / 'table07_baseline_comparison.md', 'w') as f:
    f.write('Mean +/- sample SD over initialization seeds 1, 2, 3; identical partition (random_state = 42).\n\n')
    f.write('| ' + ' | '.join(hdr) + ' |\n|' + '---|' * len(hdr) + '\n')
    for l in lines[1:]:
        f.write('| ' + ' | '.join(l) + ' |\n')
with open(OUT / 'table_seed_level_runs.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(seed_rows[0]))
    w.writeheader(); w.writerows(seed_rows)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(10, 6))
y = np.arange(len(rows))[::-1]
for yi, r in zip(y, rows):
    c = '#1b5e20' if r['tag'] == 'proposed' else '#1565c0'
    ax.barh(yi, r['acc_mean'], xerr=r['acc_sd'], color=c, height=0.65, capsize=4, error_kw=dict(lw=1.2))
    ax.text(r['acc_mean'] + r['acc_sd'] + 0.6, yi, f"{r['acc_mean']:.2f} ± {r['acc_sd']:.2f}",
            va='center', fontsize=9, fontweight='bold')
    seeds = np.array(r['acc_seeds'])
    ax.scatter(seeds, yi + np.array([-0.15, 0, 0.15]), s=12, color='black', zorder=3)
ax.set_yticks(y)
ax.set_yticklabels([r['model'] + (' (proposed)' if r['tag'] == 'proposed' else '') for r in rows])
ax.set_xlim(0, 110)
ax.set_xlabel('Test accuracy (%): mean ± SD over 3 seeds (dots: individual seeds)')
for s in ('top', 'right'):
    ax.spines[s].set_visible(False)
ax.grid(axis='x', alpha=0.3)
plt.tight_layout()
plt.savefig(OUT / 'fig05_baseline_comparison.png', dpi=300)
plt.savefig(OUT / 'fig05_baseline_comparison.pdf')
for r in rows:
    print(f"{r['model']:32s} {r['acc_mean']:6.2f} ± {r['acc_sd']:.2f}   correct {r['correct']}  best_ep {r['best_epochs']}")
