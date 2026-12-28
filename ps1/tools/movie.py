#!/usr/bin/env python3
"""English in the opening film (SN2_OP.STR): the copyright screen, the letter ("Tonight, at midnight, ...") and the scrawled "die".

The film is a normal PS1 movie: 15 frames a second, 320x240, in 2352-byte sectors, 7 of 8 for the picture. A picture sector has a 32-byte
header (magic 0x0160, u16 0x8001, sector number, sectors in this frame, u32 frame number, u32 bytes used, width, height, the first
8 bytes of the frame again) and 2,016 bytes of "version 2" MDEC data. New frames go into the sectors of the old ones, so nothing moves
and the sound is untouched. No library is needed: decoder and encoder are below.

  movie.py DISC.bin LBA OUT.png [FRAME ...]    preview of the new frames; with numbers: these frames as they are on the disc
"""
import concurrent.futures, math, os, random, struct, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, SEC, DATA = 320, 240, 2352, 2016
HERE = os.path.dirname(os.path.abspath(__file__))
TEXT, BRUSH = (os.path.join(HERE, '..', 'assets', f) for f in ('RobotoCondensed.ttf', 'CaveatBrush.ttf'))

ZIGZAG = sorted(range(64), key=lambda i: (i // 8 + i % 8, i // 8 if (i // 8 + i % 8) % 2 else i % 8))
QUANT = (2, 16, 19, 22, 26, 27, 29, 34, 16, 16, 22, 24, 27, 29, 34, 37, 19, 22, 26, 27, 29, 34, 34, 38, 22, 22, 26, 27, 29, 34, 37, 40,
         22, 26, 27, 29, 32, 35, 40, 48, 26, 27, 29, 32, 35, 40, 48, 58, 26, 27, 29, 34, 38, 46, 56, 69, 27, 29, 35, 38, 46, 56, 69, 83)
CODES = {(0, 1): '11', (1, 1): '011', (0, 2): '0100', (2, 1): '0101', (0, 3): '00101', (4, 1): '00110', (3, 1): '00111'}    # MPEG-1 table B.14
for _head, _n, _list in (('0001', 2, '7,1 6,1 1,2 5,1'), ('00001', 2, '2,2 9,1 0,4 8,1'), ('00100', 3, '13,1 0,6 12,1 11,1 3,2 1,3 0,5 10,1'),
        ('0000001', 3, '16,1 5,2 0,7 2,3 1,4 15,1 14,1 4,2'),
        ('00000001', 4, '0,11 8,2 4,3 0,10 2,4 7,2 21,1 20,1 0,9 19,1 18,1 1,5 3,3 0,8 6,2 17,1'),
        ('000000001', 4, '10,2 9,2 5,3 3,4 2,5 1,7 1,6 0,15 0,14 0,13 0,12 26,1 25,1 24,1 23,1 22,1'),
        ('0000000001', 4, ' '.join('0,%d' % n for n in range(31, 15, -1))),
        ('00000000001', 4, ' '.join(['0,%d' % n for n in range(40, 31, -1)] + ['1,%d' % n for n in range(14, 7, -1)])),
        ('000000000001', 4, '1,18 1,17 1,16 1,15 6,3 16,2 15,2 14,2 13,2 12,2 11,2 31,1 30,1 29,1 28,1 27,1')):
    for _i, _p in enumerate(_list.split()): CODES[tuple(map(int, _p.split(',')))] = _head + format(_i, '0%db' % _n)
READ = {v: k for k, v in CODES.items()}
COS = [[round((math.sqrt(.125) if u == 0 else .5) * math.cos((2 * x + 1) * u * math.pi / 16), 9) for x in range(8)] for u in range(8)]


def decode(data):
    """Frame data -> picture"""
    n, magic, q, version = struct.unpack_from('<4H', data); assert magic == 0x3800 and version == 2
    bits = ''.join(format(v, '016b') for v in struct.unpack_from('<%dH' % ((len(data) - 8) // 2), data, 8)); at = 0
    planes = [bytearray(W * H // 4), bytearray(W * H // 4), bytearray(W * H)]
    for mx in range(W // 16):
        for my in range(H // 16):
            for b in range(6):
                v = int(bits[at:at + 10], 2); at += 10; k = 0; c = [0.0] * 64; c[0] = (v - 1024 * (v > 511)) * 2.0
                while bits[at:at + 2] != '10':
                    if bits[at:at + 6] == '000001':
                        run, lv = int(bits[at + 6:at + 12], 2), int(bits[at + 12:at + 22], 2); at += 22; lv -= 1024 * (lv > 511)
                    else:
                        e = at + 2
                        while bits[at:e] not in READ: e += 1; assert e - at < 18
                        run, lv = READ[bits[at:e]]; lv = -lv if bits[e] == '1' else lv; at = e + 1
                    k += run + 1; z = ZIGZAG[k]; c[z] = lv * QUANT[z] * q / 8
                at += 2
                rows = [[sum(c[8 * v + u] * COS[u][x] for u in range(8) if c[8 * v + u]) for x in range(8)] for v in range(8)]
                plane, w = (planes[b], W // 2) if b < 2 else (planes[2], W)
                ox, oy = (mx * 8, my * 8) if b < 2 else (mx * 16 + (b - 2) % 2 * 8, my * 16 + (b - 2) // 2 * 8)
                for y in range(8):
                    for x in range(8): plane[(oy + y) * w + ox + x] = max(0, min(255, round(sum(rows[v][x] * COS[v][y] for v in range(8)) + 128)))
    cr, cb = (Image.frombytes('L', (W // 2, H // 2), bytes(p)).resize((W, H), Image.Resampling.BILINEAR) for p in planes[:2])
    return Image.merge('YCbCr', (Image.frombytes('L', (W, H), bytes(planes[2])), cb, cr)).convert('RGB')


def encode(im, room):
    """Picture -> frame data of at most `room` bytes, in the best quality that fits"""
    y, cb, cr = im.convert('YCbCr').split(); cb, cr = (p.resize((W // 2, H // 2), Image.Resampling.BOX).load() for p in (cb, cr)); y = y.load()
    blocks, seen = [], {}
    for mx in range(W // 16):
        for my in range(H // 16):
            for b in range(6):
                p, ox, oy = ((cr, cb)[b], mx * 8, my * 8) if b < 2 else (y, mx * 16 + (b - 2) % 2 * 8, my * 16 + (b - 2) // 2 * 8)
                s = tuple(p[ox + i, oy + j] - 128 for j in range(8) for i in range(8))
                if s not in seen:
                    rows = [[sum(s[8 * j + i] * COS[u][i] for i in range(8)) for u in range(8)] for j in range(8)]
                    seen[s] = [sum(rows[j][u] * COS[v][j] for j in range(8)) for v in range(8) for u in range(8)]
                blocks.append(seen[s])
    for q in range(1, 64):
        out, count = [], 0
        for c in blocks:
            out.append(format(max(-512, min(510, round(c[0] / 2))) & 1023, '010b')); run = 0; count += 2
            for z in ZIGZAG[1:]:
                lv = max(-511, min(511, round(c[z] * 8 / QUANT[z] / q)))
                if not lv: run += 1; continue
                code = CODES.get((run, abs(lv)))
                out.append(code + '01'[lv < 0] if code else '000001' + format(run, '06b') + format(lv & 1023, '010b')); run = 0; count += 1
            out.append('10')
        bits = ''.join(out) + '0111111111'; bits += '0' * (-len(bits) % 32)
        if 8 + len(bits) // 8 <= room:
            head = struct.pack('<4H', (count // 2 + 31) // 32 * 32, 0x3800, q, 2)
            return head + b''.join(int(bits[i:i + 16], 2).to_bytes(2, 'little') for i in range(0, len(bits), 16))
    raise ValueError('frame does not fit')


class Film:
    def __init__(self, path, lba):
        with open(path, 'rb') as f: f.seek(lba * SEC); self.raw = f.read(1284 * 10 * SEC)
        self.lba, self.at = lba, {}
        for s in range(len(self.raw) // SEC):
            h = struct.unpack_from('<4HI', self.raw, s * SEC + 24)
            if h[0] == 0x160 and h[1] == 0x8001 and self.raw[s * SEC + 18] & 0x64 == 0x48 & 0x64: self.at.setdefault(h[4], []).append(s)

    def frame(self, n): return b''.join(self.raw[s * SEC + 56:s * SEC + 56 + DATA] for s in self.at[n])

    def sectors(self, n, data):
        """-> [(sector on the disc, its 2,048 bytes)]"""
        out = []
        for i, s in enumerate(self.at[n]):
            head = bytearray(self.raw[s * SEC + 24:s * SEC + 56]); struct.pack_into('<I', head, 12, len(data)); head[20:28] = data[:8]
            out.append((self.lba + s, bytes(head) + data[i * DATA:(i + 1) * DATA].ljust(DATA, b'\0')))
        return out


# ---- the new frames
# copyright screen: frame -> brightness, as in the original
FADE = dict(enumerate([26, 49, 72, 90, 111, 134, 155, 175, 200, 217, 240] + [255] * 27 + [250, 240, 224, 206, 192, 174, 158, 143, 130, 113, 98, 82, 67,
                       51, 34, 20], 92))


def font(path, size, weight=600):
    f = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)
    if path == TEXT: f.set_variation_by_axes([weight])
    return f


def copyright(level):
    im = Image.new('L', (W, H)); d = ImageDraw.Draw(im)
    for y, name in ((118, 'Chunsoft'), (140, 'Takemaru Abiko')): d.text((49, y), '© 1994/1998   ' + name, level, font(TEXT, 18, 500), 'ls')
    return im.convert('RGB')


def layer(im, text, path, size, x, y, level, blur=0, stretch=1.0, flip=False):
    f = font(path, size); w = int(f.getlength(text)) + 8; m = Image.new('L', (w, size * 2)); ImageDraw.Draw(m).text((4, round(size * 1.4)), text, 255, f, 'ls')
    m = m.resize((round(w * stretch), size * 2)); m = m.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else m
    full = Image.new('L', (W, H)); full.paste(m, (round(x), round(y - size * 1.4)))
    if blur: full = full.filter(ImageFilter.GaussianBlur(blur))
    im.paste(Image.new('L', (W, H), level), mask=full)


def haze(seed, dark, bright):
    r = random.Random(seed); s = Image.new('L', (12, 9)); s.putdata([r.randint(dark, bright) for _ in range(108)])
    return s.resize((W, H), Image.Resampling.BICUBIC)


LETTER, DIE = 'Tonight, at midnight, someone will die.', 'die'


def bars(im):
    d = ImageDraw.Draw(im); d.rectangle((0, 0, W, 7), 0); d.rectangle((0, 232, W, H), 0); return im.convert('RGB')


def letter(k):
    im = haze(7, 40, 90)
    layer(im, LETTER, TEXT, 44, -160 + 26 * k, 74, 120, 3, 1.2, True); layer(im, LETTER, TEXT, 60, -30 - 34 * k, 226, 130, 4)
    layer(im, LETTER, TEXT, 13, 108 - 3 * k, 74, 10); layer(im, LETTER, TEXT, 20, 60 + 4 * k, 128, 150, 1)
    layer(im, LETTER, TEXT, 20, 6 + k, 156, 235); layer(im, LETTER, TEXT, 26, 90 - 22 * k, 100 - 6 * k, 245); layer(im, LETTER, TEXT, 30, 40 - 40 * k + 60, 204 + 3 * k, 235, 0, .8 + .06 * k)
    return bars(im)


def die(k):
    im, r = haze(20 + k, 5, 60), random.Random(k)
    for i in range(7): layer(im, DIE, BRUSH, r.randint(120, 200), r.randint(-60, 220), r.randint(90, 260), r.randint(90, 200), r.randint(3, 6), 1, r.random() < .4)
    for i in range(3): layer(im, DIE, BRUSH, r.randint(40, 70), r.randint(0, 250), r.randint(50, 230), r.randint(120, 200), 1, 1, r.random() < .3)
    layer(im, DIE, BRUSH, 104, 70 + 5 * k, 150 + 3 * k, 250, .6); layer(im, DIE, BRUSH, 64, 14, 88 + 2 * k, 240)
    return bars(im)


def picture(film, n):
    if n in FADE: return copyright(FADE[n])
    if 503 <= n <= 508: return letter(n - 503)
    if 509 <= n <= 510: return Image.blend(decode(film.frame(511)), letter(n - 503), (.5, .15)[n - 509])
    if 518 <= n <= 525: return die(n - 518)
    if 526 <= n <= 527: return Image.blend(decode(film.frame(528)), die(n - 518), (.55, .15)[n - 526])


def one(job):
    path, lba, n = job; film = Film(path, lba); im = picture(film, n)
    return film.sectors(n, encode(im, len(film.at[n]) * DATA))


def frames(): return sorted([*FADE, *range(503, 511), *range(518, 528)])


def patch(path, lba):
    with concurrent.futures.ProcessPoolExecutor(4) as ex: return [s for r in ex.map(one, [(path, lba, n) for n in frames()], chunksize=4) for s in r]


if __name__ == '__main__':
    path, lba, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]; film = Film(path, lba)
    ns = list(map(int, sys.argv[4:])); ims = [decode(film.frame(n)) for n in ns] if ns else [picture(film, n) for n in frames()]; ns = ns or frames()
    sheet = Image.new('RGB', (8 * 240, -(-len(ns) // 8) * 192))
    for i, (n, im) in enumerate(zip(ns, ims)): sheet.paste(im.resize((240, 180)), (i % 8 * 240, i // 8 * 192 + 12)); ImageDraw.Draw(sheet).text((i % 8 * 240, i // 8 * 192), str(n), 'yellow')
    sheet.save(out)
