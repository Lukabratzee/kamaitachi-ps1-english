"""English glyphs for the game's own font (BIN.PAC part 0), drawn from Roboto Condensed (SIL OFL 1.1, assets/).

Font file: big-endian u16 table, entry * 4 = glyph offset; glyph = width byte, height byte (low 6 bits each), then
4-bit pixels, high nibble first: 0 clear, 1 black .. 14 white; 15 = run (next nibble = colour, next = length - 4).
The game finds a glyph through a hash table in the EXE (0x8006B754: u16 Shift-JIS code, u16 glyph number) and moves
the cursor by width + 1. The full-width Latin letters already have slots. Punctuation the font lacks takes the slots of kanji
that no text on the disc uses.
"""
import os, struct
from PIL import Image, ImageDraw, ImageFont

FONT_OFF, FONT_PART = 0x800, 107 * 2048   # in BIN.PAC
HASH = 0x8006B754 - 0x80010000 + 0x800    # in SLPS_017.94
H, BASE, SIZE, WEIGHT = 19, 15, 16, 450   # cell height, baseline row, px size, weight
TH = 110                                  # how faint an edge pixel still counts as ink (0-255)
SPACE = 4                                 # cursor step of a space
LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
FULL = LETTERS + '!?():'                  # drawn into their own full-width slots
EXTRA = '.,\'-;“”*#ø'                      # drawn into unused kanji slots
CHARS = FULL + EXTRA


def hash_table(exe):
    t = struct.unpack_from('<8192H', exe, HASH)
    return {t[i]: t[i + 1] for i in range(0, 8192, 2) if t[i] != 0xFFFF}


def draw(ch, font):
    x0, _, x1, _ = font.getbbox(ch, anchor='ls')
    im = Image.new('L', (x1 - x0 + 2, H), 0)
    ImageDraw.Draw(im).text((1 - x0, BASE), ch, font=font, fill=255, anchor='ls')
    w, px = im.width, im.load()
    out = []
    for y in range(H):
        for x in range(w):
            v = px[x, y]
            near = max(px[i, j] for i in range(max(0, x - 1), min(w, x + 2)) for j in range(max(0, y - 1), min(H, y + 2)))
            out.append(max(1, round(v * 14 / 255)) if near > TH else 0)
    # drop empty side columns, keep the outline
    cols = [x for x in range(w) if any(out[y * w + x] for y in range(H))]
    a, b = cols[0], cols[-1] + 1
    return b - a, [out[y * w + x] for y in range(H) for x in range(a, b)]


def pack(w, px):
    nib, i = [], 0
    while i < len(px):
        n = 1
        while i + n < len(px) and px[i + n] == px[i] and n < 19:
            n += 1
        if n >= 4:
            nib += [15, px[i], n - 4]
        else:
            nib += [px[i]] * n
        i += n
    nib += [0] * (len(nib) % 2)
    d = bytes([w, H]) + bytes(a << 4 | b for a, b in zip(nib[::2], nib[1::2]))
    return d + b'\0' * (-len(d) % 4)


def build(bin_pac, exe, ttf, used_codes):
    """Return (new font part, {char: (Shift-JIS code, width)}). used_codes: every double-byte code used by any text."""
    f = bytearray(bin_pac[FONT_OFF:FONT_OFF + FONT_PART])
    font = ImageFont.truetype(ttf, SIZE); font.set_variation_by_axes([WEIGHT])
    table = hash_table(exe)
    n = struct.unpack_from('>H', f)[0] * 2
    off = [x * 4 for x in struct.unpack_from('>%dH' % n, f)]
    spare = sorted(c for c in table if 0x889F <= c < 0xEB00 and c not in used_codes)
    code = {c: int.from_bytes(chr(ord(c) + 0xFEE0).encode('cp932'), 'big') for c in FULL}
    code.update(zip(EXTRA, spare))
    assert len(code) == len(CHARS), 'not enough unused kanji'
    # Free space: the old glyphs being replaced, plus the padding at the end of the part.
    order = sorted(set(off)) + [len(f)]
    glyph_end = {a: b for a, b in zip(order, order[1:])}
    free = sorted((off[table[code[c]]], glyph_end[off[table[code[c]]]]) for c in CHARS if table[code[c]] != n - 1)
    end = len(bytes(f).rstrip(b'\0')); free.append(((end + 7) & ~3, len(f)))
    runs = []
    for a, b in free:
        if runs and runs[-1][1] == a: runs[-1][1] = b
        else: runs.append([a, b])
    info = {}
    for c, (w, px) in sorted(((c, draw(c, font)) for c in CHARS), key=lambda t: -len(pack(*t[1]))):
        d = pack(w, px)
        run = next(r for r in sorted(runs, key=lambda r: r[1] - r[0]) if r[1] - r[0] >= len(d))
        f[run[0]:run[0] + len(d)] = d
        struct.pack_into('>H', f, 2 * table[code[c]], run[0] // 4)
        run[0] += len(d)
        info[c] = (code[c], w)
    return bytes(f), info
