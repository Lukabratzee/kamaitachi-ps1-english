#!/usr/bin/env python3
"""List Japanese text that is still on a built disc in records that have English.  leftovers.py BUILT.bin ORIGINAL_SCE.PAC EXE"""
import re, struct, sys
import sce
from discio import Disc
from ike import Ike

TEXT = re.compile(rb'\0((?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|[A-Za-z0-9@])*[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc](?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|[A-Za-z0-9@])*)(?=\0)')

if __name__ == '__main__':
    d = Disc(sys.argv[1]); root = d.read(struct.unpack_from('<I', d.read(16, 0, 2048), 158)[0], 0, 2048)
    lba = struct.unpack_from('<I', root, root.index(b'SCE.PAC') - 31)[0]
    ent = [struct.unpack_from('<HH', d.read(lba, 0, 2048), i) for i in range(0, 2048, 4)]
    old = {t[0]: t[-1] for t in sce.part_data(open(sys.argv[2], 'rb').read(), Ike(sys.argv[3]))}
    n = 0
    for (p, s), (_, e) in zip(ent, ent[1:]):
        if p == 0xFFFF: break
        new = b''.join(d.read(lba + x, 0, 2048) for x in range(s, e))
        for r, (rec, was) in enumerate(zip(sce.records(new), sce.records(old[p]))):
            if rec.rstrip(b'\0') == was.rstrip(b'\0'): continue
            for m in TEXT.finditer(rec):
                try: t = m[1].decode('cp932')
                except UnicodeDecodeError: continue
                if re.fullmatch('v[0-9]c[0-9][Ａ-Ｚ]', t) or m[0] not in was + b'\0': continue
                n += 1; print('%d/%d %s' % (p, r, t))
    print(n, 'left')
