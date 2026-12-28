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
import re, struct, sys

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


SHORT = re.compile(rb'\0((?:\x81\x75n[12]|(?:\x82[\x9f-\xf1]|\x81[\x40\x42\x45\x48\x63\x75\x76]|\x83[\x41\x49\x4a]))[A-Za-z@]*)(?=\0)')


_C = rb'(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|n[1-6]|[A-Za-mo-z@]|n(?=\0))'
PUNCT = re.compile(rb'\0(' + _C + rb'*\x81[\x40-\xac]' + _C + rb'*)(?=\0)')      # signs, names, and one other character at most: see is_text
BREAK = re.compile(rb'(?:(?<=\0\0)()|(?<=\0)(?=@p\0))(@[p@]*)(?=\0)')             # a line break typed as a text of its own: position only


def shorts(rec):
    """[(key, offset, bytes)] of texts that `strings` skips (they could be bytecode): one kana, or only punctuation and names,
    typed out with pauses. key = index of the string before + a fraction. Only used to clear them out of translated records."""
    long, got, out = strings(rec), {}, []
    for rx in (SHORT, PUNCT, BREAK):
        for m in rx.finditer(rec):
            o, e = m.span(m.lastindex)
            if o not in got and not any(a - 1 <= o < a + len(b) + (rx is not BREAK) for a, b in long): got[o] = m[m.lastindex]
    for o in sorted(got): out.append((sum(a < o for a, _ in long) - 1 + (1 + len(out)) / 1000, o, got[o]))
    return out


# A line whose letters are each placed by hand (opcode 18 x), for the hidden vertical messages in part 0. Without group 1 the first
# byte is the end of what comes before, and must stay.
PLACED = re.compile(rb'(\0[\x81-\x9f\xe0-\xea][\x40-\xfc])?(?:\0\x18.\0\0[\x81-\x9f\xe0-\xea][\x40-\xfc])+\0\x18.\0(?=\0)', re.S)


def unplace(rec):
    """[(offset, length, new bytes)] that take those letters out."""
    return [(m.start(), len(m[0]), b'' if m[1] else b'\0') for m in PLACED.finditer(rec)]


# Opcodes that hold a byte offset from the start of the part: they go stale when a text changes its length.
#   45 PIC PIC OFF OFF   if picture PIC is on screen already, go to OFF (past the code that loads it: right after 4D 01)
#   1E OFF OFF           back to a choice (its opcode 16) from the killer's name screen and the scene map
#   39 N OFF OFF X 00 Y 00   animation N, its data at OFF, drawn at X, Y
POINTERS = ((re.compile(rb'(?=\x45..(..))', re.S), 3), (re.compile(rb'(?=\x1e(..))', re.S), 1), (re.compile(rb'(?=\x39[\0-\2](..).\0.\0)', re.S), 2))


def pointers(sub):
    """[(offset of the operand, target)], both from the start of the part."""
    text, out = bytearray(len(sub)), []
    start = struct.unpack_from('<H', sub, 0)[0]
    pos = start
    for rec in records(sub):
        for o, t in strings(rec): text[pos + o:pos + o + len(t)] = b'\1' * len(t)
        pos += len(rec)
    for (rx, k) in POINTERS:
        for m in rx.finditer(sub, start):
            i = m.start(); t = int.from_bytes(m[1], 'little')
            if text[i] or text[i + k + 1] or not start < t < len(sub): continue
            if k == 3 and sub[t - 2:t] != b'\x4d\x01' or k == 1 and sub[t] != 0x16: continue
            out.append((i + k, t))
    return out


def choices(recs):
    """[(record that shows the choice, [(part, record) of each option])]. An option is 'vN cN A 00 14 10 [4B next-id] 02 id 14': id =
    part * 1000 + record, LE; it can be in another part; its text is the start of that record, up to opcode 15."""
    out = []
    for r, rec in enumerate(recs):
        ids = [divmod(int.from_bytes(m[1], 'little'), 1000) for m in re.finditer(rb'\x14\x10(?:\x4b..)?\x02(..)\x14', bytes(rec), re.S)]
        if ids: out.append((r, list(dict.fromkeys(ids))))
    return out


HEIGHT = re.compile(rb'\x19([\x01-\xff])\0(?=\0)', re.S)       # the next text starts at this y (below a picture)


def heights(rec):
    """[(offset, y)] of the opcodes that set the height of the text."""
    m = bytearray(rec)
    for o, t in strings(rec): m[o:o + len(t)] = b'\xff' * len(t)
    return [(x.start(), x[1][0]) for x in HEIGHT.finditer(bytes(m))]


JUMPS = re.compile(rb'(?=[\x01\x56](..)|[\x0e\x0f\x24\x25].(..))', re.S)       # go to ID; go to ID if a flag is (not) set


def links(recs, count):
    """{record: ([(offset, (part, record))], runs on into the next record?)} for each record of one part.
    count = {part: number of records}. Offsets tell which texts were shown before the jump."""
    out = {}
    for r, rec in enumerate(recs):
        rec = bytes(rec); m = bytearray(rec); got = []
        for o, t in strings(rec): m[o:o + len(t)] = b'\xff' * len(t)
        for x in JUMPS.finditer(bytes(m)):
            to = divmod(int.from_bytes(x[1] or x[2], 'little'), 1000)
            if to[1] < count.get(to[0], 0) and (to[0] or x.start() + 3 == len(m)): got.append((x.start(), to))
        ends = len(m) > 2 and m[-3] in (0x01, 0x56) and (len(m) - 3) in [o for o, _ in got] or m[-1:] == b'\3' or m[-2:] == b'\0\x16'
        out[r] = (got, not ends and r + 1 < len(recs))
    return out


def option_strings(rec):
    """How many of a record's strings are its choice text (those before the '00 15' that ends it)."""
    last = 0
    for n, (o, s) in enumerate(strings(rec)):
        if n and b'\0\x15' in rec[last:o]: return n
        last = o + len(s)
    return len(strings(rec))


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
