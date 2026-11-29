"""Step 2: is the SB/NB thru excess bursty or a steady trickle? Per-minute diffs."""
import sys
from collections import Counter, defaultdict
import numpy as np
from common import *
ev = events()
ours = defaultdict(Counter)
for e in ev: ours[e['minute']][e['cell']] += 1
for cell in (('SB', 'thru'), ('NB', 'thru')):
    rows = [(k, mio[k].get(cell, 0), ours[k][cell]) for k in MINUTES]
    d = np.array([o - r for _, r, o in rows])
    print(f'\n{cell}: minutes {len(d)} total {d.sum():+d}; +ve minutes {(d>0).sum()} sum {d[d>0].sum()}, -ve {(d<0).sum()} sum {d[d<0].sum()}, zero {(d==0).sum()}')
    print(f'  minutes >=+3: {(d>=3).sum()} carrying {d[d>=3].sum():+d}; in [-2,2]: {((d>=-2)&(d<=2)).sum()}')
    print('  histogram', dict(sorted(Counter(d.tolist()).items())))
    print('  worst', [(k.strftime('%H:%M'), r, o) for k, r, o in sorted(rows, key=lambda x: -(x[2]-x[1]))[:10]])
    # 5-minute rolling: does the diff drift (clock offset) or sit flat?
    cs = np.cumsum(d); print('  cumulative every 10 min', [int(cs[i]) for i in range(9, len(cs), 10)])
    # adjacent-minute anticorrelation = time-shift, not excess
    print(f'  lag-1 corr of diffs {np.corrcoef(d[:-1], d[1:])[0,1]:+.2f}; sum of |d| {np.abs(d).sum()} vs |sum| {abs(d.sum())}')
