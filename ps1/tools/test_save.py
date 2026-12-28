#!/usr/bin/env python3
"""Does the memory card work?  test_save.py CORE CUE BIOS_DIR OUTDIR

Starts a new game on card 1 just before a bad end (7/59), saves when the game asks, then restarts the console with that card, opens the
book and goes on from it. Look at the pictures: OUTDIR/end_*.png (the ending and the save), again_*.png (after the restart)."""
import ctypes, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(here, '..', '..', 'common', 'psx')]
from psx_headless import PSX
import jump

KEYS = ['', 'o', 'o', 'o', 'o', 'down', 'o', 'o', 'o', 'o', 'o', 'tri', 'up', 'o', 'o', 'o']      # after choosing the card


def main(core, cue, bios, out, phase, *keys):
    path = os.path.join(out, 'card.mcd'); k = 0; last = None
    g = jump.start(core, cue, bios, out, 7, 59, ('o',))[0] if phase == 'end' else PSX(core, cue, bios)
    p, n = g.lib.retro_get_memory_data(0), g.lib.retro_get_memory_size(0)
    assert p and n == 0x20000, 'the core shows no memory card'
    card = lambda: ctypes.string_at(p, n)
    u16 = lambda a: g.ram[a] | g.ram[a + 1] << 8
    where = lambda: 'part %d offset %#x' % (u16(0x7929C), u16(0x79578) - u16(0x7948C) & 0xFFFF)
    if phase == 'end':
        old, wrote, end = card(), 0, g.frames + 5200
        while g.frames < end:
            g.press('o'); g.run(60); now = where()
            if now != last and end - g.frames < 2300: g.shot('%s/end_%02d.png' % (out, k)); k += 1
            wrote += card() != old; old = card(); last = now
        print('saved' if wrote else 'NOTHING SAVED', wrote, flush=True); open(path, 'wb').write(old)
    else:
        ctypes.memmove(p, open(path, 'rb').read(), n)
        for i in range(4): g.run(300); g.press('start')
        g.run(300); g.press('o'); g.run(200); g.press('o'); g.run(500)
        for i, key in enumerate(keys or KEYS):
            if key: g.press(key); g.run(200)
            g.shot('%s/again_%02d.png' % (out, i)); print(i, key, where(), flush=True)
    os._exit(0)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) > 4: main(*a)
    os.makedirs(a[3], exist_ok=True)
    for phase in ('end', 'again'): subprocess.run([sys.executable, __file__, *a, phase], timeout=120)
    jump.clean(a[3])
