#!/usr/bin/env python3
"""Japanese and English side by side, for checking.  pairs_view.py PART[/RECORD[-RECORD]] ...   or   pairs_view.py grep REGEX"""
import os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import sce
from ike import Ike


def load():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    en = {tuple(map(int, l.split('\t')[:3])): l.split('\t')[3] for l in open(here + '/translation/script.tsv', encoding='utf-8').read().split('\n')[1:] if l.strip()}
    out = []
    for p, _, sub in sce.part_data(open(here + '/extract/SCE.PAC', 'rb').read(), Ike(here + '/extract/SLPS_017.94')):
        for r, rec in enumerate(sce.records(sub)):
            out += [((p, r, i), s.decode('cp932'), en.get((p, r, i), '')) for i, (_, s) in enumerate(sce.strings(bytes(rec)))]
    return out


if __name__ == '__main__':
    rows = load()
    if sys.argv[1] == 'grep': rows = [x for x in rows if re.search(sys.argv[2], x[1] + '|' + x[2])]
    else:
        want = []
        for a in sys.argv[1:]:
            p, _, r = a.partition('/'); lo, _, hi = r.partition('-')
            want.append((int(p), int(lo or 0), int(hi or lo or 9999)))
        rows = [x for x in rows if any(x[0][0] == p and lo <= x[0][1] <= hi for p, lo, hi in want)]
    for k, ja, e in rows: print('%d/%d/%d' % k, ja, '|', e)
