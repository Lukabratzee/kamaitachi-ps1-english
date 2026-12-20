#!/usr/bin/env python3
"""Give every PS1 line the English of ButThouMust's SFC translation where the Japanese is the same.

  match.py work/sce_ja.tsv work/sfc_pairs.tsv translation/script.tsv

Japanese is compared after norm() (kana/kanji only). Each PS1 line is located in the SFC script, first just after
the previous match (so short and repeated lines land in the right place), then anywhere; the English of
every SFC segment it touches is attached to the first PS1 line that reaches that segment. Later PS1 lines of the
same segment get '-' (meaning: this line's text is already said by the line above; the build keeps only its end
codes). Lines with no match get '' (untranslated; the build leaves the Japanese).

Output columns: part, record, index (string number in the record), en, src (sfc / sfc-cont / none).
The output holds no Japanese, so it can be published.
"""
import bisect, csv, sys
from collections import defaultdict
sys.path.insert(0, __import__('os').path.dirname(__file__))
from sfc_pairs import norm


def load(path):
    return list(csv.DictReader(open(path, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))


def main(ja_path, pairs_path, out_path):
    segs = load(pairs_path)
    starts, big = [], []
    pos = 0
    for s in segs:
        starts.append(pos); n = norm(s['ja']); big.append(n); pos += len(n)
    big = ''.join(big)

    def seg_at(p):
        return bisect.bisect_right(starts, p) - 1

    rows = load(ja_path)
    index = defaultdict(int)
    out, done = [], set()
    hit = total = 0
    last = 0
    WINDOW = 3000  # chars of SFC Japanese searched after the previous match before searching everywhere
    for r in rows:
        key = (r['part'], r['record'])
        i = index[key]; index[key] += 1
        n = norm(r['ja'])
        total += len(n)
        p = -1
        if n:
            p = big.find(n, last, last + WINDOW + len(n))
            if p < 0 and len(n) >= 3:
                p = big.find(n)
        if p < 0:
            out.append((r['part'], r['record'], i, '', 'none')); continue
        hit += len(n)
        last = p + len(n)
        first, end = seg_at(p), seg_at(p + len(n) - 1)
        new = [k for k in range(first, end + 1) if (r['part'], k) not in done]
        for k in new:
            done.add((r['part'], k))
        if new:
            out.append((r['part'], r['record'], i, ' '.join(segs[k]['en'] for k in new), 'sfc'))
        else:
            out.append((r['part'], r['record'], i, '-', 'sfc-cont'))
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('part\trecord\tindex\ten\tsrc\n')
        for row in out:
            f.write('%s\t%s\t%d\t%s\t%s\n' % row)
    print('lines %d; Japanese chars with SFC English: %d/%d (%.1f%%)' % (len(out), hit, total, 100 * hit / total))


if __name__ == '__main__':
    main(*sys.argv[1:4])
