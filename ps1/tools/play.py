#!/usr/bin/env python3
"""Read the game like a player and photograph every full page.  play.py CORE CUE BIOS_DIR OUTDIR SEED [PAGES [PART/RECORD]]

Waits for each text to finish, presses on, makes choices from SEED. OUTDIR/sheet_NN.png shows 20 pages each, under their
part/record, so a person (or Claude) can read a whole route. Says STUCK if nothing changes for 110 presses, and leaves
OUTDIR/end.state. Unlike soak.py it sees what is wrong with the text itself, and it goes far enough to meet real freezes."""
import os, random, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(here, '..', '..', 'common', 'psx')]
from PIL import Image, ImageDraw
from psx_headless import PSX
import jump

PTR, X, Y, PC, BASE, PART = 0x794C0, 0x794B8, 0x794BC, 0x79578, 0x7948C, 0x7929C


def main(core, cue, bios, out, seed, pages=600, at=''):
    os.makedirs(out, exist_ok=True); rnd = random.Random(int(seed))
    if at: g, _ = jump.start(core, cue, bios, out, *map(int, at.split('/')))
    else:
        g = PSX(core, cue, bios)
        for i in range(6): g.run(300); g.press('start')
        for b in ('o', 'x', 'start', 'right', 'o'): g.press(b); g.run(120)
    u16 = lambda a: g.ram[a] | g.ram[a + 1] << 8
    u32 = lambda a: u16(a) | u16(a + 2) << 16

    def where():
        base, off = u32(BASE) & 0x1FFFFF, u32(PC) - u32(BASE)
        n = u16(base) // 2 if base < 0x1FF000 else 0
        return u16(PART), max([k for k in range(n) if u16(base + 2 * k) <= off] or [-1]) if 0 < off < 0xB000 and n < 400 else -1

    def settle():                                   # until the text stands still; returns the highest place the cursor had
        last, n, low = None, 0, 999
        for _ in range(150):
            g.run(6); low = min(low, u16(Y)); now = u32(PTR), u16(Y), u16(X), u32(PC)
            n = n + 1 if now == last else 0; last = now
            if n >= 5: break
        return low

    shots, picks, prev, tag, y, still = [], [], None, '', 0, 0
    def add(im, t):
        if im and (not shots or im.tobytes() != shots[-1][0].tobytes()): shots.append((im, t))
    while len(shots) < int(pages) and still < 110:
        top = settle()
        if top < y or top == y == 17: add(prev, tag)                    # the cursor went back up: a new page
        w, h, rgb = g.rgb(); im = Image.frombytes('RGB', (w, h), rgb)
        still = still + 1 if prev and im.tobytes() == prev.tobytes() else 0
        prev, y, tag = im, u16(Y), '%d/%d' % where(); pc = u32(PC) & 0x1FFFFF
        if 0x16 in (g.ram[pc - 1], g.ram[pc]):                          # a choice
            k = rnd.randrange(3); picks.append('%s+%d' % (tag, k)); add(im, tag + ' CHOICE +%d' % k)
            for _ in range(k): g.press('down', hold=4, after=8)
        elif u16(PART) == 39 and rnd.random() < .5: g.press('up', hold=4, after=8)      # save screen: "overwrite?" stands on No
        g.press('o', hold=3, after=4)
    add(prev, tag + ' LAST'); g.save(out + '/end.state')
    for s in range(0, len(shots), 20):
        sheet = Image.new('RGB', (5 * 322, 4 * 238))
        for i, (im, t) in enumerate(shots[s:s + 20]):
            at_ = i % 5 * 322, i // 5 * 238
            sheet.paste(im, (at_[0], at_[1] + 12)); ImageDraw.Draw(sheet).text(at_, t, fill='yellow')
        sheet.save('%s/sheet_%02d.png' % (out, s // 20))
    print('seed', seed, 'STUCK' if still >= 110 else 'ok', 'at', tag, len(shots), 'pages', g.frames, 'frames', *picks, flush=True)
    os._exit(0)


if __name__ == '__main__': main(*sys.argv[1:])
