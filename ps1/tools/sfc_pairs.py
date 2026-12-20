#!/usr/bin/env python3
"""Read ButThouMust's SFC English script dump ('script/script dump.txt' in kamaitachi-sfc-english, GPL-3.0)
into segments: (Japanese lines, English lines). In that file each Japanese line is a '//' comment and the
English that replaces it follows; one English block can cover several Japanese lines.

norm() reduces Japanese to kana/kanji only, so PS1 and SFC text compare equal despite different control codes.

Usage: sfc_pairs.py "script dump.txt" OUT.tsv   (segment id, Japanese joined with ' / ', English joined with ' ')
"""
import re, sys

TAG = re.compile(r'<[^>]*>')
JA = re.compile(r'[\u3040-\u30ff\u4e00-\u9fff\u3005\uff10-\uff19]')  # kana, kanji, 々, full-width digits


def norm(s):
    return ''.join(JA.findall(TAG.sub('', s)))


def clean_en(s):
    """English line -> plain text. Player names become {n1} (Tooru) and {n2} (Mari), the PS1 script's codes."""
    s = s.replace('<TOORU 1B>', '{n1}').replace('<MARI 1C>', '{n2}')
    s = re.sub(r'<LINE 0E>', ' ', s)
    return re.sub(r'\s+', ' ', TAG.sub('', s).replace('\\', '')).strip()


def segments(lines):
    """[(ja_lines, en_lines)] in script order."""
    segs, ja, en = [], [], []
    for line in lines:
        line = line.rstrip('\n')
        if line.startswith('//'):
            body = line[2:]
            if JA.search(TAG.sub('', body)):  # a Japanese source line (English notes have no kana/kanji)
                if en:
                    segs.append((ja, en)); ja, en = [], []
                ja.append(TAG.sub('', body).strip())
            continue
        if line.startswith('#') or not ja:
            continue
        text = clean_en(line)
        if re.search(r'[A-Za-z]', text):
            en.append(text)
    if ja and en:
        segs.append((ja, en))
    return segs


def _selftest():
    s = segments(['//宝はシュプールの中にある<。58>', '// a note', 'Hark, a <X>treasure\\.<LINE 0E>',
                  '<END 15>', '//血だ<。58>', "It's blood."])
    assert s == [(['宝はシュプールの中にある'], ['Hark, a treasure.']), (['血だ'], ["It's blood."])], s
    assert norm('「n2の、手rp」') == 'の手'
    assert clean_en('<MARI 1C> and <TOORU 1B>.<LINE 0E>') == '{n2} and {n1}.'


if __name__ == '__main__':
    _selftest()
    segs = segments(open(sys.argv[1], encoding='utf-8'))
    with open(sys.argv[2], 'w', encoding='utf-8') as f:
        f.write('seg\tja\ten\n')
        for i, (ja, en) in enumerate(segs):
            f.write('%d\t%s\t%s\n' % (i, ' / '.join(ja), ' '.join(en)))
    print(len(segs), 'segments')
