#!/usr/bin/env python3
"""Merge new English into translation/script.tsv.  addlines.py FILE   lines: PART/RECORD/INDEX|English  (src becomes 'ps1')"""
import os, sys
tsv = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'translation', 'script.tsv')
rows = open(tsv, encoding='utf-8').read().rstrip('\n').split('\n')
at = {tuple(r.split('\t')[:3]): n for n, r in enumerate(rows)}
for l in open(sys.argv[1], encoding='utf-8'):
    if not l.strip(): continue
    k, en = l.rstrip('\n').split('|', 1)
    k = tuple(k.split('/')); assert k in at, k
    rows[at[k]] = '\t'.join(k + (en, 'ps1'))
open(tsv, 'w', encoding='utf-8').write('\n'.join(rows) + '\n')
none = sum(r.split('\t')[3] == '' for r in rows[1:])
print(len(rows) - 1, 'lines,', none, 'without English')
