#!/usr/bin/env python3
"""The title logos and the staff credits in English.

  BGD.PAC  9203 title screen; 191 "The Slightly Naughty ..." (pink); 75 Otogirisou on the TV; 103 and 125 the old logo and copyright on
           the TV; 9210 the scribbled "now loading". Pictures below 1000 have three more copies (+1000, +2000, +3000: fade steps).
  BIN.PAC  part 2: the credits (effect 1C 50): u32 count, count x (u32 offset, u32 size), all big-endian; each strip is an ike-packed
           256 x 128, 256-colour TIM. The game scrolls them one below the other.

  titles.py EXTRACT_DIR OUT_PREFIX     preview: OUT_PREFIX_titles.png, OUT_PREFIX_credits.png
"""
import concurrent.futures, os, random, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import pack
from ike import Ike
from pictures import PIXELS, SIZE, W, colours, unpack
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

BRUSH = os.path.join(os.path.dirname(__file__), '..', 'assets', 'CaveatBrush.ttf')
H = 240
# (y of the Japanese line, indent, English). Names as in ButThouMust's credits where the same people appear; the others are the usual
# reading of the kanji and can be wrong: the game doesn't say how they are read.
CREDITS = ((29, 0, 'Scenario'), (70, 1, 'Takemaru Abiko'), (191, 0, 'Direction & Supervision'), (223, 1, 'Kazuya Asano'),
    (322, 0, 'Music'), (358, 1, 'Kōta Katō'), (393, 1, 'Kōjirō Nakashima'), (504, 0, 'Graphics'), (541, 1, 'Shinji Sasaki'),
    (578, 1, 'Fuyuhiko Koizumi'), (617, 1, 'Toshimi Aoyagi'), (719, 0, 'Music Production'), (754, 1, 'Tenpei Satō'),
    (887, 0, 'Programming Director'), (919, 1, 'Astroll Co., Ltd.'), (946, 1, "Jun'ichi Mizutari"), (1038, 0, 'Programming'),
    (1073, 1, 'Naoto Niida'), (1110, 1, 'Jun Terabayashi'), (1154, 1, 'Hidefumi Itano'), (1223, 0, 'Assistants'), (1256, 1, 'Ryōko Niida'),
    (1292, 1, 'Akane Hyōō'), (1377, 0, 'Photography'), (1417, 1, 'Shōichirō Yamaura'), (1507, 0, 'Photography Support'),
    (1542, 1, 'Pension Knulp'), (1576, 1, '(Hakuba, Nagano)'), (1691, 0, 'Sound Effects'), (1730, 1, 'Magical Co., Ltd.'),
    (1818, 0, 'Scale Models'), (1851, 1, 'Lucky Wide'), (1877, 1, 'Co., Ltd.'), (1971, 0, 'Animation'), (2009, 1, 'Toshihiko Takiguchi'),
    (2056, 0, 'SFX STUDIO LOOP HOLL'), (2081, 1, 'Ran Himeda'), (2122, 0, 'Cuore Co., Ltd.'), (2148, 1, 'Masako Nakayama'),
    (2226, 0, 'Testing'), (2259, 1, 'Yasuyuki Sone'), (2296, 1, 'Hiroki Ishigami'), (2369, 0, 'Production Assistants'),
    (2401, 1, 'Kazuhiko Nakanishi'), (2436, 1, 'Yukio Nishihata'), (2514, 0, 'Publicity'), (2541, 0, 'Peace Co., Ltd.'),
    (2568, 1, 'Keisuke Yamamoto'), (2598, 1, 'Taeko Shimizu'), (2712, 0, 'Composition'), (2748, 1, "Shin'ya Ochiai"), (2814, 0, 'Producer'),
    (2853, 1, 'Fukashi Ohmorita'), (2992, 0, 'Executive Producer'), (3036, 1, 'Kōichi Nakamura'), (3157, 1, 'Produced by'),
    (3207, 1, 'Chunsoft'), (3233, 1, 'Co., Ltd.'))


def image(tim):
    pal = colours(tim); im = Image.new('RGB', (W, H)); im.putdata([pal[v] for v in tim[PIXELS:PIXELS + W * H]]); return im


def to_tim(tim, im, mask=None):
    """The picture back into the colours of its own palette; pixels outside the mask keep their value."""
    pal, px, old, near = colours(tim), bytearray(tim[PIXELS:PIXELS + W * H]), im.load(), {}
    used = sorted(set(px))
    keep = mask and mask.load()
    for y in range(H):
        for x in range(W):
            if keep and not keep[x, y]: continue
            c = old[x, y]
            if c not in near: near[c] = min(used, key=lambda i: sum((a - b) ** 2 for a, b in zip(pal[i], c)))
            px[y * W + x] = near[c]
    return tim[:PIXELS] + bytes(px) + tim[PIXELS + W * H:]


def lettering(rows, path=BRUSH, big=4):
    """-> mask of (x centre, baseline, size, text) rows, drawn large and scaled down"""
    m = Image.new('L', (W * big, H * big)); d = ImageDraw.Draw(m)
    for x, y, size, text in rows:
        f = ImageFont.truetype(path, size * big, layout_engine=ImageFont.Layout.BASIC)
        assert f.getlength(text) < (W - 16) * big, text
        d.text((x * big, y * big), text, 255, f, 'ms')
    return m.resize((W, H), Image.Resampling.LANCZOS)


def glow(m, r, gain):
    return m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(r)).point(lambda v: min(255, int(v * gain)))


def paint(im, m, colour, light, dark):
    """Letters with a lit upper left and a dark lower right edge, like wet paint."""
    soft = m.filter(ImageFilter.GaussianBlur(1.2))
    lit = ImageChops.subtract(soft, ImageChops.offset(soft, 2, 2)); shade = ImageChops.subtract(soft, ImageChops.offset(soft, -2, -2))
    body = Image.new('RGB', (W, H), colour)
    body.paste(Image.new('RGB', (W, H), dark), mask=shade); body.paste(Image.new('RGB', (W, H), light), mask=lit)
    im.paste(body, mask=m)


def heal(im, hole, base=None, step=1):
    """Fill the hole from its rim inwards. With base: what is carried inwards is the difference to that other picture of the same scene."""
    src = im.load(); b = base and base.load(); h = hole.load()
    todo = {(x, y) for y in range(H) for x in range(W) if h[x, y]}
    diff = {(x, y): tuple(s - (b[x, y][i] if b else 0) for i, s in enumerate(src[x, y])) for y in range(H) for x in range(W) if not h[x, y]}
    fresh = []
    while todo:
        new = {}
        for x, y in todo:
            n = [diff[q] for q in ((x + i, y + j * step) for i in (-1, 0, 1) for j in (-1, 0, 1)) if q in diff]
            if n: new[x, y] = tuple(sum(c) / len(n) for c in zip(*n))
        assert new; diff.update(new); todo -= set(new); fresh += new
    for _ in range(12):                                                         # smooth what was filled in
        diff.update({(x, y): tuple(sum(c) / 4 for c in zip(*(diff.get(q, diff[x, y]) for q in ((x - 1, y), (x + 1, y), (x, y - step), (x, y + step)))))
                     for x, y in fresh})
    out = im.copy(); o = out.load()
    for x, y in fresh: o[x, y] = tuple(max(0, min(255, round(v + (b[x, y][i] if b else 0)))) for i, v in enumerate(diff[x, y]))
    return out


def where(im, test, grow, keep=()):
    """Mask of the pixels that pass the test, grown; without the circles in keep (x, y, radius)."""
    m = Image.new('L', (W, H)); m.putdata([255 * bool(test(*c)) for c in im.get_flattened_data()])
    m = m.filter(ImageFilter.MaxFilter(3)) if grow else m
    m = m.filter(ImageFilter.MaxFilter(2 * grow + 1)) if grow else m
    d = ImageDraw.Draw(m)
    for x, y, r in keep: d.ellipse((x - r, y - r, x + r, y + r), 0)
    return m


def back(im, logo, kept):
    """Drops or hearts of the original stay in front of the new glow."""
    m = Image.new('L', (W, H)); d = ImageDraw.Draw(m)
    for x, y, r in kept: d.ellipse((x - r, y - r, x + r, y + r), 255)
    logo.paste(im, mask=m.filter(ImageFilter.GaussianBlur(1)))


def main_title(tim, scene):
    im = image(tim); drops = ((91, 50, 17), (205, 147, 20), (222, 164, 13))
    hole = where(im, lambda r, g, b: r > g + 45 and r > b + 45, 6, drops); ImageDraw.Draw(hole).rectangle((0, 184, W, H), 0)
    out = heal(im, hole, scene)
    big = lettering(((160, 107, 62, 'Kamaitachi'), (112, 152, 50, 'no Yoru'))); small = lettering(((184, 38, 17, 'Sound Novel Evolution 2'), (112, 173, 17, 'Special Edition')))
    for m, r, k in ((big, 4, 2.2), (small, 2, 2.2)): out.paste(Image.new('RGB', (W, H), (248, 240, 232)), mask=glow(m, r, k))
    paint(out, big, (184, 8, 8), (248, 96, 80), (88, 0, 0)); out.paste(Image.new('RGB', (W, H), (152, 0, 0)), mask=small)
    back(im, out, drops); return to_tim(tim, out)


def naughty_title(tim, scene):
    im = image(tim); hearts = ((88, 60, 19), (199, 163, 15), (220, 177, 12))
    hole = where(im, lambda r, g, b: r > 90 and g < r * .42 and b > r * .7, 6, hearts); d = ImageDraw.Draw(hole)
    d.rectangle((0, 0, 72, H), 0); d.rectangle((262, 0, W, H), 0); d.rectangle((0, 0, W, 24), 0); d.rectangle((0, 188, W, H), 0)
    by = {}                                                                     # brightness of the plain photo -> pink of this picture
    for s, c, h in zip(scene.convert('L').get_flattened_data(), im.get_flattened_data(), hole.get_flattened_data()):
        if not h: by.setdefault(s // 16, []).append(c)
    tone = {k: tuple(sum(x) / len(v) for x in zip(*v)) for k, v in by.items()}
    pink = Image.new('RGB', (W, H)); pink.putdata([tuple(map(round, tone[min(tone, key=lambda k: abs(k - s // 16))])) for s in scene.convert('L').get_flattened_data()])
    out = heal(im, hole, pink.filter(ImageFilter.GaussianBlur(.7)))
    big = lettering(((160, 122, 62, 'Kamaitachi'), (108, 170, 50, 'no Yoru'))); small = lettering(((196, 62, 23, 'The Slightly Naughty'),))
    for m, r in ((big, 4), (small, 2)): out.paste(Image.new('RGB', (W, H), (248, 232, 248)), mask=glow(m, r, 2.2))
    paint(out, big, (192, 24, 184), (248, 136, 240), (96, 0, 96)); out.paste(Image.new('RGB', (W, H), (136, 0, 112)), mask=small)
    back(im, out, hearts); return to_tim(tim, out)


def otogirisou(tim, _):
    im = image(tim); red = [c for c in im.get_flattened_data() if c[0] > 60 and c[0] > 2.2 * c[1] and c[0] > 2 * c[2]]
    top = max(c[0] for c in red); full = [c for c in red if c[0] > top * .8]
    letter = tuple(sum(x) // len(full) for x in zip(*full))
    hole = where(im, lambda r, g, b: r > top * .3 and r > 1.5 * g and r > 1.5 * b, 5); d = ImageDraw.Draw(hole)
    d.rectangle((0, 0, 24, H), 0); d.rectangle((290, 0, W, H), 0); d.rectangle((0, 0, W, 44), 0); d.rectangle((0, 182, W, H), 0)
    old = [c for c in im.get_flattened_data() if c[1] > top * .35 and c[1] > c[2] * 1.4]    # the yellow-green light around the letters
    light = tuple(sum(x) // len(old) for x in zip(*old)) if old else tuple(v // 2 for v in letter)
    out = heal(im, hole, step=2)
    big = lettering(((160, 134, 66, 'Otogirisou'),)); small = lettering(((160, 70, 17, 'Sound Novel Evolution 1'), (160, 172, 26, 'Resurrection')))
    for m, r in ((big, 3), (small, 2)): out.paste(Image.new('RGB', (W, H), light), mask=glow(m, r, 1.5))
    for m in (big, small): out.paste(Image.new('RGB', (W, H), letter), mask=m)
    return to_tim(tim, out)


def speckled(rows, area):
    """Only text on one flat colour: new text in the brighter half of its colours. area: x from which it is replaced."""
    def change(tim, _):
        px, rnd = bytearray(tim[PIXELS:PIXELS + W * H]), random.Random(1); empty = max(set(px), key=px.count)
        pal = colours(tim); inks = sorted((v for v in px if v != empty), key=lambda v: sum(pal[v])); inks = inks[len(inks) // 2:]; m = lettering(rows).load()
        for y in range(H):
            for x in range(area, W): px[y * W + x] = rnd.choice(inks) if m[x, y] > 80 else empty
        return tim[:PIXELS] + bytes(px) + tim[PIXELS + W * H:]
    return change


PICTURES = ((9203, main_title), (191, naughty_title), (75, otogirisou),
            (103, speckled(((160, 112, 66, 'Kamaitachi'), (160, 170, 66, 'no Yoru')), 0)),
            (125, speckled(((214, 88, 29, 'Chunsoft'), (214, 132, 29, 'Takemaru Abiko'), (214, 166, 29, 'Pinpoint')), 126)),
            (9210, speckled(((160, 118, 58, "Now Loadin'"),), 0)))


def credits(ike, part, font):
    n = struct.unpack_from('>I', part)[0]; old = [struct.unpack_from('>II', part, 4 + 8 * i) for i in range(n)]
    roll = Image.new('L', (256, 128 * n)); d = ImageDraw.Draw(roll)
    for (y, indent, text) in CREDITS:
        f = ImageFont.truetype(font, 19, layout_engine=ImageFont.Layout.BASIC); f.set_variation_by_axes([600 if indent else 500])
        assert 6 + 40 * indent + f.getlength(text) < 254, text
        d.text((6 + 40 * indent, y + 17), text, 255, f, 'ls')
    packed = []
    for i, (at, size) in enumerate(old):
        block = part[at:at + size]; tim = unpack(ike, block, PIXELS + 256 * 128); pal = colours(tim)
        grey = [min(range(16), key=lambda k: abs(pal[k][0] - v)) for v in range(256)]
        new = tim[:PIXELS] + bytes(grey[v] for v in roll.crop((0, 128 * i, 256, 128 * i + 128)).tobytes())
        p = pack.compress(new, block); p += b'\0' * (len(p) & 1)
        assert unpack(ike, p, len(new)) == new; packed.append(p)
    out, table = b'', struct.pack('>I', n)
    for p in packed: table += struct.pack('>II', 4 + 8 * n + len(out), len(p)); out += p
    assert len(table + out) <= len(part), len(table + out)
    return (table + out).ljust(len(part), b'\0'), roll


def one(job):
    ext, number, k = job; ike = Ike(os.path.join(ext, 'SLPS_017.94'))
    with open(os.path.join(ext, 'BGD.PAC'), 'rb') as f: bgd = f.read()
    a, b = find(bgd, 2); scene = image(unpack(ike, bgd[a:b])); a, b = find(bgd, number + k); block = bgd[a:b]
    new = dict(PICTURES)[number](unpack(ike, block), scene); data = pack.compress(new, block).ljust(b - a, b'\0')
    assert len(data) == b - a and unpack(ike, data) == new, (number + k, len(data), b - a)
    return ('BGD.PAC', a, data), (number + k, image(new))


def find(pac, number):
    ix = [struct.unpack_from('<HH', pac, i) for i in range(0, 4096, 4)]; i = [x[0] for x in ix].index(number)
    return ix[i][1] * 2048, ix[i + 1][1] * 2048


def patch(ext, font):
    """-> [(file, offset, bytes)] and the images for the preview"""
    with open(os.path.join(ext, 'BIN.PAC'), 'rb') as f: bins = f.read()
    with concurrent.futures.ProcessPoolExecutor(4) as ex:
        jobs = ex.map(one, [(ext, n, k) for n, _ in PICTURES for k in ((0, 1000, 2000, 3000) if n < 1000 else (0,))])
        a, b = find(bins, 2); data, roll = credits(Ike(os.path.join(ext, 'SLPS_017.94')), bins[a:b], font)
        out, seen = zip(*jobs)
    return [*out, ('BIN.PAC', a, data)], seen, roll


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__)); ext, pre = sys.argv[1:]
    _, seen, roll = patch(ext, os.path.join(here, '..', 'assets', 'RobotoCondensed.ttf'))
    sheet = Image.new('RGB', (4 * 324, -(-len(seen) // 4) * 254))
    for i, (n, im) in enumerate(seen): sheet.paste(im, (i % 4 * 324, i // 4 * 254 + 12)); ImageDraw.Draw(sheet).text((i % 4 * 324, i // 4 * 254), str(n), 'yellow')
    sheet.save(pre + '_titles.png'); sheet = Image.new('L', (5 * 260, 6 * 128))
    for i in range(5): sheet.paste(roll.crop((0, 768 * i, 256, 768 * i + 768)), (260 * i, 0))
    sheet.save(pre + '_credits.png')
