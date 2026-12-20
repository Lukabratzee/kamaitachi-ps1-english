#!/usr/bin/env python3
"""Build a patched disc image of Kamaitachi no Yoru Tokubetsu Hen (PS1).

  build.py ORIGINAL.bin OUT.bin test        every line becomes its ID, e.g. 'Ｐ０１Ｒ００２Ｓ３' (+ its end codes)
  build.py ORIGINAL.bin OUT.bin same        rebuild with no text changes (layout check)
  build.py ORIGINAL.bin OUT.bin en FILE     English from FILE (translation/script.tsv: part, record, index, en)
                                            en '' keeps the Japanese; '-' keeps only the line's end codes.
English is written as full-width Shift-JIS letters for now: in this script a single ASCII byte is a control code
(rp, pg, n1 ...), so ordinary half-width text needs a change to the game's text routine first. {n1}/{n2} in the
English become the name codes n1 (Tooru) / n2 (Mari).

How the disc changes: only SCE.PAC. Every part is written uncompressed (the game accepts plain parts: the
original already mixes both kinds), so SCE.PAC grows. The new SCE.PAC is appended after the last sector of the
image and its root directory record (LBA, size) and the volume size in the PVD are updated. The game finds
files by name, so nothing else moves. EDC/ECC are regenerated for every sector written.
"""
import os, re, shutil, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import sce
from ike import Ike
from discio import Disc
from psx_sector import fix_form1

SEC = 2352
END_CODES = re.compile(r'[A-Za-z@0-9]*$')  # trailing inline codes (rp, pg, rP, Pg, ...) kept on every line


def fullwidth(s):
    return ''.join(chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else '\u3000' if c == ' ' else c for c in s)


NO_SJIS = str.maketrans({'ʻ': '‘', 'ʼ': '’', 'ø': 'o', 'ñ': 'n', 'æ': 'ae', 'ï': 'i'})  # no Shift-JIS form


def to_script(en):
    """English -> script text: full-width letters, names as the n1/n2 codes."""
    en = en.translate(NO_SJIS)
    parts = re.split(r'(\{n[12]\})', en)
    return ''.join(x[1:3] if re.fullmatch(r'\{n[12]\}', x) else fullwidth(x) for x in parts)


def rebuild_part(sub, new_text):
    """Return part bytes with every text span replaced by new_text(record, index, old_bytes) -> bytes."""
    recs = sce.records(sub)
    out_recs = []
    for r, rec in enumerate(recs):
        rec = bytearray(rec)
        for i, (off, old) in reversed(list(enumerate(sce.strings(bytes(rec))))):
            rec[off:off + len(old)] = new_text(r, i, old)
        out_recs.append(bytes(rec))
    table = 2 * len(out_recs)
    offs, pos = [], table
    for rec in out_recs:
        offs.append(pos); pos += len(rec)
    assert pos < 0x10000, 'part over 64 KiB: record offsets are u16'
    return struct.pack('<%dH' % len(offs), *offs) + b''.join(out_recs)


def build_pac(pac, ike, new_text_for_part):
    parts = sce.part_data(pac, ike)
    body, index, sector = [], [], 1
    for pid, _, sub in parts:
        data = rebuild_part(sub, lambda r, i, old: new_text_for_part(pid, r, i, old))
        data += b'\0' * (-len(data) % 2048)
        index.append(struct.pack('<HH', pid, sector)); sector += len(data) // 2048
        body.append(data)
    index.append(struct.pack('<HH', 0xFFFF, sector))
    head = b''.join(index); head += b'\0' * (2048 - len(head))
    return head + b''.join(body)


def bcd(v):
    return ((v // 10) << 4) | (v % 10)


def append_file(path, data):
    """Append data as Form 1 sectors to a MODE2/2352 image; return its first LBA."""
    size = os.path.getsize(path)
    assert size % SEC == 0
    lba0 = size // SEC
    n = len(data) // 2048
    with open(path, 'ab') as f:
        for i in range(n):
            a = lba0 + i + 150
            s = bytearray(SEC)
            s[0] = 0; s[1:11] = b'\xff' * 10; s[11] = 0
            s[12:15] = bytes([bcd(a // 4500), bcd(a // 75 % 60), bcd(a % 75)]); s[15] = 2
            sub = 0x89 if i == n - 1 else 0x08  # data; last sector: EOR | EOF | data
            s[16:24] = bytes([0, 0, sub, 0, 0, 0, sub, 0])
            s[24:2072] = data[i * 2048:(i + 1) * 2048]
            f.write(fix_form1(s))
    return lba0


def repoint(disc, name, lba, size, total):
    """Patch the root directory record of `name` and the PVD volume size."""
    pvd = disc.read(16, 0, 2048)
    root_lba, root_size = struct.unpack_from('<I', pvd, 156 + 2)[0], struct.unpack_from('<I', pvd, 156 + 10)[0]
    d = disc.read(root_lba, 0, root_size)
    i = 0
    while i < len(d):
        n = d[i]
        if n == 0:
            i = (i // 2048 + 1) * 2048; continue
        nl = d[i + 32]
        if d[i + 33:i + 33 + nl].split(b';')[0] == name.encode():
            rec = struct.pack('<I', lba) + struct.pack('>I', lba) + struct.pack('<I', size) + struct.pack('>I', size)
            disc.write(root_lba, i + 2, rec)
            break
        i += n
    else:
        raise SystemExit('%s not in root directory' % name)
    disc.write(16, 80, struct.pack('<I', total) + struct.pack('>I', total))


def main():
    orig, out, mode = sys.argv[1:4]
    here = os.path.dirname(os.path.abspath(__file__))
    ext = os.path.join(here, '..', 'extract')
    pac = open(os.path.join(ext, 'SCE.PAC'), 'rb').read()
    ike = Ike(os.path.join(ext, 'SLPS_017.94'))

    if mode == 'same':
        def new_text(p, r, i, old): return old
    elif mode == 'test':
        def new_text(p, r, i, old):
            tail = END_CODES.search(old.decode('cp932')).group()
            return (fullwidth('P%02dR%03dS%d' % (p, r, i)) + tail).encode('cp932')
    elif mode == 'en':
        lines = {}
        for row in open(sys.argv[4], encoding='utf-8').read().split('\n')[1:]:
            if row.strip():
                p, r, i, en = row.split('\t')[:4]
                if en: lines[int(p), int(r), int(i)] = en
        def new_text(p, r, i, old):
            en = lines.get((p, r, i))
            if en is None:
                return old
            tail = END_CODES.search(old.decode('cp932')).group()
            body = '' if en == '-' else to_script(en)
            return (body + tail).encode('cp932')
    else:
        raise SystemExit(__doc__)

    new_pac = build_pac(pac, ike, new_text)
    shutil.copyfile(orig, out)
    lba = append_file(out, new_pac)
    total = os.path.getsize(out) // SEC
    disc = Disc(out)
    repoint(disc, 'SCE.PAC', lba, len(new_pac), total)
    disc.finish()
    print('SCE.PAC: %d -> %d bytes, now at LBA %d; image %d sectors' % (len(pac), len(new_pac), lba, total))


if __name__ == '__main__':
    assert fullwidth('P1 a') == 'Ｐ１\u3000ａ'
    assert to_script('{n2} ran.') == 'n2\u3000ｒａｎ．'
    main()
