#!/usr/bin/env python3
"""English labels on the controller picture (Guide > Controls), English names on the four suspects of the bonus scenario, the
marks at the end of a story, and the title on the book covers of the save screen.

The picture is a 320x240, 256-colour TIM, "ike"-compressed in BGD.PAC. The Japanese is wiped by letting the label's own background
grow over it, so the labels keep their place, size and see-through look.

  pictures.py EXTRACT_DIR OUT.png     preview
"""
import os, random, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import pack
from ike import DST, SRC, FUNC, RET, phys, UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_RA, UC_MIPS_REG_SP
from PIL import Image, ImageDraw, ImageFont

AT, ROOM, SIZE, PIXELS = 0x1C70000, 0x6000, 0x12E20, 0x220         # ROOM: up to the next picture
W = 320
# x0, y0, x1, y1, text, True = the button symbol on the left moves behind the text
LABELS = ((56, 15, 119, 33, 'Same as', True), (16, 35, 79, 53, 'Same as', True), (86, 181, 149, 199, 'Same as', True),
          (186, 15, 264, 33, 'Hide text', False), (226, 35, 304, 53, 'Dim screen', False), (221, 86, 299, 104, 'Scene map', False),
          (124, 101, 215, 119, 'Switch choice', False), (235, 141, 307, 159, 'Read / OK', False), (196, 161, 274, 179, 'Cancel', False),
          (13, 151, 104, 169, 'Move cursor', False), (156, 181, 219, 199, 'Read back', False))
# The suspects, pictures 154, 1154, 2154, 3154 (one per fade step): (offset, room), the box of each name, and
# where the English stands: the upper two go below the last option of the choice that is shown over the picture
SUSPECTS = ((0x4A4800, 0xB000), (0xBDE000, 0xD000), (0x13FF000, 0xD000), (0x1A0B000, 0xD000))
PEOPLE = ((44, 84, 112, 104, 113, 'Satoshi Nakajima'), (208, 84, 290, 106, 113, 'Megumi Imamura'),
          (36, 196, 134, 216, 211, 'Tokuko Igarashi'), (205, 196, 288, 216, 211, 'Kazuya Nozaki'))
# End marks: the game cuts 64 x 64 dots at (230, 160) out of these pictures. 9205 (終, most endings) is not compressed; 9209 (完) follows
# the bonus case and the staff credits.
MARK = (230, 160)
THE_END, FIN = (0x1CB1000, 0x13000), (0x1CD2800, 0x800)
# Book covers. 9202 (256 x 256): the bright, selected book. 9201: the three dim ones. All are the same cover, shifted: the area between its
# two lines, as (x, y, first visible x); on the two books at the back a darker strip of 20 dots follows the edge of the book in front.
COVER_W, COVER_H = 97, 88
BRIGHT, DIM = (0x1CA0000, 0x4000, 0x10220), (0x1C98800, 0x7800, SIZE)
TITLE = ((34, 'Kamaitachi'), (64, 'no Yoru'))


def unpack(ike, block, size=SIZE):
    """Ike.decompress for this picture: 77,344 bytes, more than the 16-bit size in the header can say."""
    mu = ike.mu; mu.mem_write(phys(SRC), bytes(block))
    for r, v in ((UC_MIPS_REG_A0, SRC), (UC_MIPS_REG_A1, DST), (UC_MIPS_REG_RA, RET), (UC_MIPS_REG_SP, 0x801FF000)): mu.reg_write(r, v)
    mu.emu_start(FUNC, RET, count=50_000_000)
    return bytes(mu.mem_read(phys(DST), size))


def colours(tim): return [tuple((v >> s & 31) << 3 for s in (0, 5, 10)) for v in struct.unpack_from('<256H', tim, 20)]


def draw(tim, font):
    pal, px = colours(tim), bytearray(tim[PIXELS:])
    back = {i for i, (r, g, b) in enumerate(pal) if r >= 136 and 24 <= r - g <= 56 and 24 <= g - b <= 56}      # label background
    near = {}
    def index(c):
        if c not in near: near[c] = min(range(1, 256), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], c)))
        return near[c]
    f = ImageFont.truetype(font, 12, layout_engine=ImageFont.Layout.BASIC); f.set_variation_by_axes([600])
    for x0, y0, x1, y1, text, symbol in LABELS:
        sym = [[px[y * W + x] for x in range(x0 + 2, x0 + 19)] for y in range(y0, y1)] if symbol else []
        box = [(x, y) for y in range(y0, y1) for x in range(x0, x1)]
        todo = {p for p in box if px[p[1] * W + p[0]] not in back}
        assert len(todo) < len(box), text
        while todo:
            new = {}
            for x, y in todo:
                for q in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if x0 <= q[0] < x1 and y0 <= q[1] < y1 and q not in todo: new[x, y] = px[q[1] * W + q[0]]; break
            for (x, y), v in new.items(): px[y * W + x] = v
            todo -= set(new)
        w = f.getlength(text); left = x0 + (x1 - x0 - w - (18 if symbol else 0)) / 2
        assert left >= x0 + 1, (text, left - x0)
        mask = []
        for stroke in (1, 0):
            m = Image.new('L', (x1 - x0, y1 - y0)); ImageDraw.Draw(m).text((round(left) - x0, 13), text, 255, f, 'ls', stroke_width=stroke); mask.append(m.load())
        for x, y in box:
            o, i = mask[0][x - x0, y - y0] / 255, mask[1][x - x0, y - y0] / 255
            if o or i: px[y * W + x] = index(tuple(round((c * (1 - o)) * (1 - i) + 248 * i) for c in pal[px[y * W + x]]))
        sx = round(left + w) + 1
        for j, row in enumerate(sym):
            for i, v in enumerate(row):
                if v not in back and sx + i < x1: px[(y0 + j) * W + sx + i] = v
    return tim[:PIXELS] + bytes(px)


def draw_names(tim, font):
    """The white kanji and their shadow are filled in from the picture around them, then the English goes on top."""
    pal, px = colours(tim), bytearray(tim[PIXELS:])
    index = lambda c: min(range(1, 256), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], c)))
    f = ImageFont.truetype(font, 15, layout_engine=ImageFont.Layout.BASIC); f.set_variation_by_axes([600])
    for x0, y0, x1, y1, base, text in PEOPLE:
        rgb = {(x, y): pal[px[y * W + x]] for y in range(y0 - 3, y1 + 3) for x in range(x0 - 3, x1 + 3)}
        white = [p for p, c in rgb.items() if min(c) >= 208 and x0 <= p[0] < x1 and y0 <= p[1] < y1]
        assert len(white) > 100, text
        todo = {(x + i, y + j) for x, y in white for i in range(-1, 3) for j in range(-1, 3)}
        while todo:
            new = {}
            for x, y in todo:
                n = [rgb[q] for q in ((x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)) if q in rgb and q not in todo]
                if n: new[x, y] = tuple(sum(c) // len(n) for c in zip(*n))
            rgb.update(new); todo -= set(new)
            for (x, y), c in new.items(): px[y * W + x] = index(c)
        left = round((x0 + x1 - f.getlength(text)) / 2); mask = []
        for stroke in (1, 0):
            m = Image.new('L', (W, 240)); ImageDraw.Draw(m).text((left, base), text, 255, f, 'ls', stroke_width=stroke); mask.append(m.load())
        for y in range(base - 15, base + 6):
            for x in range(left - 2, min(W, left + 130)):
                o, i = mask[0][x, y] / 255, mask[1][x, y] / 255
                if o or i: px[y * W + x] = index(tuple(round(c * (1 - o) * (1 - i) + 248 * i) for c in pal[px[y * W + x]]))
    return tim[:PIXELS] + bytes(px)


def mark(*rows):
    """-> change(tim, font): only these words (size, baseline, text) in the square of the end mark."""
    def change(tim, font):
        pal, px = colours(tim), bytearray(tim[PIXELS:PIXELS + W * 240])
        grey = [min(range(256), key=lambda i: sum((c - v) ** 2 for c in pal[i])) for v in range(256)]
        m = Image.new('L', (64, 64)); d = ImageDraw.Draw(m)
        for size, base, text in rows:
            f = ImageFont.truetype(font, size, layout_engine=ImageFont.Layout.BASIC); f.set_variation_by_axes([700])
            assert f.getlength(text) <= 62, text
            d.text((round((64 - f.getlength(text)) / 2), base), text, 255, f, 'ls')
        back = px[0]
        for y in range(64):
            for x in range(64): v = m.getpixel((x, y)); px[(MARK[1] + y) * W + MARK[0] + x] = grey[v * 248 // 255] if v else back
        return tim[:PIXELS] + bytes(px) + tim[PIXELS + W * 240:]
    return change


def covers(w, books):
    """-> change(tim, font): the English title on every book (x, y of the area between the lines, first visible x)."""
    def change(tim, font):
        pal, px, rnd = colours(tim), bytearray(tim[PIXELS:]), random.Random(1)
        index = lambda c: min(range(256), key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], c)))
        f = ImageFont.truetype(font, 21, layout_engine=ImageFont.Layout.BASIC); f.set_variation_by_axes([700])
        masks = []
        for stroke in (1, 0):
            m = Image.new('L', (COVER_W, COVER_H)); d = ImageDraw.Draw(m)
            for base, text in TITLE:
                assert f.getlength(text) <= COVER_W - 2, (text, f.getlength(text))
                d.text((round((COVER_W - f.getlength(text)) / 2), base), text, 255, f, 'ls', stroke_width=stroke)
            masks.append(m.load())
        for x0, y0, seen in books:
            for zone in ([(max(x0, seen), x0 + COVER_W)] if seen <= x0 else [(seen, seen + 20), (seen + 20, x0 + COVER_W)]):
                box = {(x, y) for y in range(y0, y0 + COVER_H) for x in range(*zone)}
                old = {p: pal[px[p[1] * w + p[0]]] for p in box}
                top = max(c[2] for c in old.values())
                silver = {p for p, c in old.items() if c[2] >= c[0] - 8 and c[2] > top * .45}        # the leather is brown: little blue
                gone = {(x + i, y + j) for x, y in silver for i in range(-3, 4) for j in range(-3, 4)} & box
                keep = sorted(box - gone); assert silver and len(keep) > 100, (x0, len(silver), len(keep))
                light = [sum(c) / len(silver) for c in zip(*(old[p] for p in silver))]
                fill = {}
                for x, y in sorted(gone):                                       # leather from nearby, as noisy as the rest
                    near = [q for q in keep if abs(q[0] - x) < 22 and abs(q[1] - y) < 9] or keep
                    q = rnd.choice(near); fill[x, y] = px[q[1] * w + q[0]]
                for (x, y), v in fill.items(): px[y * w + x] = v
                for x, y in box:
                    o, i = (m[x - x0, y - y0] / 255 for m in masks)
                    if o or i: px[y * w + x] = index([round(c * (1 - .5 * o) * (1 - i) + l * 1.1 * i) for c, l in zip(pal[px[y * w + x]], light)])
        return tim[:PIXELS] + bytes(px)
    return change


def patch(ext, ike, font):
    """-> [(offset in BGD.PAC, bytes)]"""
    out = []
    dim = [(35 + 80 * k, 61 + 10 * k, (0, 136, 216)[k]) for k in range(3)]
    for at, room, size, change in [(AT, ROOM, SIZE, draw)] + [(*s, SIZE, draw_names) for s in SUSPECTS] + [
            (*FIN, SIZE, mark((38, 45, 'Fin'))), (*BRIGHT, covers(256, [(48, 8, 0)])), (*DIM, covers(W, dim))]:
        with open(os.path.join(ext, 'BGD.PAC'), 'rb') as f: f.seek(at); block = f.read(room)
        new = change(unpack(ike, block, size), font)
        data = pack.compress(new, block)
        assert len(data) <= room and unpack(ike, data.ljust(room, b'\0'), size) == new, (hex(at), len(data), room)
        out.append((at, data.ljust(room, b'\0')))
    with open(os.path.join(ext, 'BGD.PAC'), 'rb') as f: f.seek(THE_END[0]); block = f.read(THE_END[1])
    return out + [(THE_END[0], mark((27, 29, 'The'), (27, 55, 'End'))(block, font))]


if __name__ == '__main__':
    from ike import Ike
    ext = sys.argv[1]; ike = Ike(os.path.join(ext, 'SLPS_017.94')); out = Image.new('RGB', (3 * W, 3 * 256))
    made = patch(ext, ike, os.path.join(os.path.dirname(__file__), '..', 'assets', 'RobotoCondensed.ttf'))
    for k, (at, data) in enumerate(made):
        w = 256 if at == BRIGHT[0] else W; size = BRIGHT[2] if w == 256 else SIZE
        tim = data if at == THE_END[0] else unpack(ike, data, size); pal = colours(tim); h = 256 if w == 256 else 240
        im = Image.new('RGB', (w, h)); im.putdata([pal[v] for v in tim[PIXELS:PIXELS + w * h]]); out.paste(im, (k % 3 * W, k // 3 * 256))
    out.save(sys.argv[2])
