#!/usr/bin/env python3
"""SCE.PAC (scenario archive) of Kamaitachi no Yoru Tokubetsu Hen (PS1, SLPS-01794).

SCE.PAC layout (all little-endian):
  sector 0: index of u16 pairs (part id, start sector); id 0xFFFF ends it and its sector = total sectors.
  each part = whole 2048-byte sectors, zero padded.
  part kinds:
    plain: u16 record offsets (first offset = table size), then records (script bytecode).
    compressed: starts with magic 9D 89 69 6B 65 00 ("ike"; tools/ike.py decompresses it, and the result is
    laid out like a plain part).
In the bytecode, text is Shift-JIS between 0x00 bytes, with inline ASCII codes
(rp = wait + new line, pg = wait + new page, n1/n2 = names, @ = line break, o / L / P = timing).

Usage: sce.py SCE.PAC SLPS_017.94 OUT.tsv   -> one row per string: part, record, byte offset in record, text
       (the EXE is needed for the decompressor)
"""
import struct, sys

MAGIC = bytes.fromhex('9d89696b6500')


def parts(pac):
    """[(id, start_byte, end_byte)] from the index in sector 0."""
    ents = []
    for i in range(0, 0x800, 4):
        a, s = struct.unpack_from('<HH', pac, i)
        ents.append((a, s))
        if a == 0xFFFF:
            break
    return [(a, s * 2048, e * 2048) for (a, s), (_, e) in zip(ents, ents[1:])]


def records(sub):
    """Part -> list of record byte strings. The last record runs to the end of the part, so for a part read
    from the disc it includes the sector padding (harmless, and nothing real is cut off)."""
    n = struct.unpack_from('<H', sub, 0)[0] // 2
    offs = list(struct.unpack_from('<%dH' % n, sub, 0))
    return [sub[o:e] for o, e in zip(offs, offs[1:] + [len(sub)])]


def is_text(b):
    """True for a span that is Shift-JIS text: >= 2 double-byte chars, single bytes printable ASCII only."""
    try:
        s = b.decode('cp932')
    except UnicodeDecodeError:
        return False
    if any(ord(c) < 0x20 or ord(c) == 0x7f or '\uff61' <= c <= '\uff9f' for c in s):  # control / half-width kana
        return False
    return sum(ord(c) >= 0x3000 for c in s) >= 2


def strings(rec):
    """[(offset, bytes)] for every 0x00-delimited span of a record that is text."""
    out, i = [], 0
    while i < len(rec):
        if rec[i] == 0:
            j = rec.find(b'\0', i + 1)
            if j < 0:
                break
            if j > i + 1 and is_text(rec[i + 1:j]):
                out.append((i + 1, rec[i + 1:j]))
                i = j
                continue
        i += 1
    return out


def part_data(pac, ike):
    """[(id, compressed?, plain bytes)] for every part."""
    out = []
    for pid, s, e in parts(pac):
        sub = pac[s:e]
        if sub.startswith(MAGIC):
            out.append((pid, True, ike.decompress(sub)))
        else:
            out.append((pid, False, sub))
    return out


def dump(pac, ike):
    """Yield (part, record, offset, text) for every string in every part."""
    for pid, _, sub in part_data(pac, ike):
        for r, rec in enumerate(records(sub)):
            for off, b in strings(rec):
                yield pid, r, off, b.decode('cp932')


def _selftest():
    rec = b'\x15\x08\x00' + 'ぼくは行った。'.encode('cp932') + b'rp\x00\x01\x00\x29\x00'
    assert [(o, b.decode('cp932')) for o, b in strings(rec)] == [(3, 'ぼくは行った。rp')]
    assert not is_text(b'\x29\x05\x0a') and not is_text('あ'.encode('cp932'))
    assert is_text('「きれいだo」rP……外国'.encode('cp932'))  # … is U+2026: punctuation outside the CJK block


if __name__ == '__main__':
    _selftest()
    from ike import Ike
    pac = open(sys.argv[1], 'rb').read()
    with open(sys.argv[3], 'w', encoding='utf-8') as f:
        f.write('part\trecord\toffset\tja\n')
        n = 0
        for row in dump(pac, Ike(sys.argv[2])):
            f.write('%d\t%d\t%d\t%s\n' % row)
            n += 1
    print(n, 'rows')
