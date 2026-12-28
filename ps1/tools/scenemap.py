"""English names on the scene map (triangle button): translation/map.tsv, one line per name: number, English.

They are in the EXE at 0x800680B8 (a copy in BIN.PAC part 3 is not used), packed with plain LZSS: "LZS", then flag bytes, lowest bit
first; 1 = one byte as it is, 0 = two bytes: 12-bit place in a 4 KB ring (writing starts at 0xFEE, filled with spaces), 4-bit length - 3.
The packed size without "LZS" is in the instruction at SIZE. Unpacked: big-endian u32 count (3), 3 x (offset, size). The third section
is the names: u32 offsets from the start of the section, then strings with the codes of the menu text. "Choice: ", "End: ", "Fin: "
(good end) and "Killer: " stand for the coloured words of the Japanese.

The list of endings (in the Guide and Options menus once the game unlocks it, flag 0x801F74E4): translation/endings.tsv. In the EXE at 0x80067914 (copy in BIN.PAC part 4, not
used): 46 x (offset of "No. 1:", offset of the name), big-endian u32 from the start of the list, then the strings."""
import re, struct
import system

BLOCK, ROOM, SIZE = 0x800680B8, 9010, 0x80019D04
KINDS = {'Choice': '{c2}Choice{c0}: ', 'End': '{ss}{c7}End{c0}: ', 'Fin': '{ss}{c7}Fin{c0}: ', 'Killer': 'Killer: '}
LIST, LIST_ROOM, LIST_LIMIT = 0x80067914, 0x768, 232       # the names start at x = 77
LIMIT = 296                                    # pixels: the names start 16 or so from the left


def unpack(d):
    ring, r, out, i = bytearray(b' ' * 4096), 0xFEE, bytearray(), 0
    while i < len(d):
        flags = d[i] | 0x100; i += 1
        while flags > 1 and i + 2 - (flags & 1) <= len(d):
            if flags & 1: place, n = None, 1
            else: place, n = d[i] | (d[i + 1] & 0xF0) << 4, (d[i + 1] & 15) + 3
            for j in range(n):
                c = d[i] if place is None else ring[place + j & 4095]
                out.append(c); ring[r] = c; r = r + 1 & 4095
            i += 1 if place is None else 2; flags >>= 1
        if flags > 1: break
    return bytes(out)


def pack(data):
    out, i, items = bytearray(), 0, []
    while i < len(data):
        n = 18
        while n >= 3:
            at = data.rfind(data[i:i + n], max(0, i - 4078), i + n - 1) if i + n <= len(data) else -1
            if at >= 0: break
            n -= 1
        if n >= 3: p = at + 0xFEE & 4095; items.append(bytes([p & 255, p >> 4 & 0xF0 | n - 3])); i += n
        else: items.append(data[i:i + 1]); i += 1
    for k in range(0, len(items), 8):
        out.append(sum((len(x) == 1) << b for b, x in enumerate(items[k:k + 8]))); out += b''.join(items[k:k + 8])
    return bytes(out)


def names(data):
    at, size = struct.unpack_from('>II', data, 20); s = data[at:at + size]
    first = struct.unpack_from('>I', s)[0]
    return at, [s[p:s.index(b'\0', p)] for p in struct.unpack_from('>%dI' % (first // 4), s)]


def pixels(width, space, e): return sum(width.get(c, space - 1) + 1 for c in re.sub(r'\{n.\}', 'WWWWWW', re.sub(r'\{[cs].\}', '', e)))


def endings(exe, codec, width, space, tsv):
    en = [l.rstrip('\n').split('\t')[1] for l in open(tsv, encoding='utf-8')]; assert len(en) == 46
    o = LIST - 0x80010000 + 0x800; assert struct.unpack_from('>II', exe, o) == (0x582, 0x170)
    table, text = b'', b''
    for k, e in enumerate(en):
        if pixels(width, space, e) > LIST_LIMIT: print('WIDE ENDING %d: %d px  %s' % (k, pixels(width, space, e), e))
        for s in ('No. %d:' % (k + 1), e): table += struct.pack('>I', 8 * len(en) + len(text)); text += system.encode(codec, s) + b'\0'
    assert len(table + text) <= LIST_ROOM, 'list of endings too long'
    return [(LIST, (table + text).ljust(LIST_ROOM, b'\0'))]


def patch(exe, codec, width, space, tsv):
    """[(address, bytes)] for the EXE"""
    o = BLOCK - 0x80010000 + 0x800; assert exe[o:o + 3] == b'LZS'
    old = unpack(exe[o + 3:o + ROOM]); at, ja = names(old)
    en = [l.rstrip('\n').split('\t')[1] for l in open(tsv, encoding='utf-8')]; assert len(en) == len(ja)
    table, text, seen = b'', b'', {}
    for k, (e, j) in enumerate(zip(en, ja)):
        kind, _, rest = e.partition(': '); e = KINDS[kind] + rest if kind in KINDS else e
        px = pixels(width, space, e)
        if px > LIMIT: print('WIDE MAP NAME %d: %d px  %s' % (k, px, e))
        assert ('{n1}' in e, '{n2}' in e) == (b'n1' in j, b'n2' in j), (k, e)
        if e not in seen: seen[e] = 4 * len(en) + len(text); text += system.encode(codec, e) + b'\0'
        table += struct.pack('>I', seen[e])
    new = table + text; size = len(old) - at
    assert len(new) <= struct.unpack_from('>I', old, 24)[0], 'map names too long'
    data = old[:24] + struct.pack('>I', len(new)) + old[28:at] + new
    z = pack(data); assert unpack(z) == data and len(z) + 3 <= ROOM, len(z)
    print('scene map: %d names, %d of %d bytes' % (len(en), len(z) + 3, ROOM))
    return [(BLOCK + 3, z.ljust(ROOM - 3, b'\0')), (SIZE, struct.pack('<H', len(z)))]
