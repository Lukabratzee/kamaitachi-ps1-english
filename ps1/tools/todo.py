#!/usr/bin/env python3
"""List lines that still have no English, with the English before and after for context.  todo.py PART [PART...]"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import sce
from ike import Ike
here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
rows = [l.split('\t') for l in open(here + '/translation/script.tsv', encoding='utf-8').read().split('\n')[1:] if l.strip()]
en = {tuple(map(int, r[:3])): r[3] for r in rows}
pac = open(here + '/extract/SCE.PAC', 'rb').read()
for pid, _, sub in sce.part_data(pac, Ike(here + '/extract/SLPS_017.94')):
    if str(pid) not in sys.argv[1:]: continue
    ja = {(pid, r, i): o.decode('cp932') for r, rec in enumerate(sce.records(sub)) for i, (_, o) in enumerate(sce.strings(bytes(rec)))}
    keys = sorted(ja); shown = -1
    for n, k in enumerate(keys):
        if en.get(k): continue
        if n and shown < n - 1: print('   <', en.get(keys[n - 1]))
        print('%d/%d/%d' % k, ja[k]); shown = n
        if n + 1 < len(keys) and en.get(keys[n + 1]): print('   >', en[keys[n + 1]][:90])
