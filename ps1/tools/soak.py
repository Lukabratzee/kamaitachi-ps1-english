#!/usr/bin/env python3
"""Play the built disc with random choices and look for trouble.  soak.py CORE CUE BIOS_DIR OUTDIR SEED [FRAMES [PART/RECORD]]

With PART/RECORD it starts there (see jump.py): from a new game, random play never leaves the opening parts.

Reports: text drawn below the last row (cursor y in RAM), Japanese story text still shown, and freezes (picture and
text position both unchanged for 100 button presses: the longest pause in the script is 1,500 frames). Saves a screenshot of each."""
import os, random, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(here, '..', '..', 'common', 'psx')]
from psx_headless import PSX
import jump

sys.excepthook = lambda *e: (print(e[0].__name__, e[1], flush=True), os._exit(1))       # the core keeps the process alive

core, cue, bios, out, seed = sys.argv[1:6]
frames = int(sys.argv[6]) if len(sys.argv) > 6 else 60000
os.makedirs(out, exist_ok=True); rnd = random.Random(int(seed))
at = sys.argv[7] if len(sys.argv) > 7 else ''
if at: g, _ = jump.start(core, cue, bios, out, *map(int, at.split('/')))
else:
    g = PSX(core, cue, bios)
    for i in range(6): g.run(300); g.press('start')
    for b in ('o', 'x', 'start', 'right', 'o'): g.press(b); g.run(120)
frames += g.frames if at else 0
u16 = lambda a: g.ram[a & 0x1FFFFF] | g.ram[(a & 0x1FFFFF) + 1] << 8
u32 = lambda a: u16(a) | u16(a + 2) << 16
# x 8, 10, 18 and 24 = left edges (story, option letter, after it, option text): nothing drawn there yet
X, Y, PTR, PART = 0x800794B8, 0x800794BC, 0x800794C0, 0x8007929C
DEPTH = 0x8007913c                             # entries on the script's call stack
def where():
    base, pc = u32(0x8007948C), u32(0x80079578); off, count = pc - base, u16(base) // 2
    if not 0 < off < 0xB000 or not 0 < count < 400: return -1
    return max([k for k in range(count) if u16(base + 2 * k) <= off] or [-1])


low, still, last, seen, parts, scenes, n = 0, 0, None, set(), [], set(), 0
while g.frames < frames:
    if rnd.random() < .4: g.press(rnd.choice(['down', 'down', 'up']), hold=3, after=3)
    g.press('o', hold=3, after=4)
    for _ in range(4):
        g.run(3); y = u16(Y)
        if 224 - 19 < y < 400 and u16(X) not in (8, 10, 18, 24) and (u32(PTR)) not in seen:
            seen.add(u32(PTR)); low += 1
            if low <= 6: g.shot('%s/low_%s_%d.png' % (out, seed, low))
            print('LOW %d/%d x %d y %d' % (u16(PART), where(), u16(X), y), end=' ', flush=True)
    p = u16(PART)
    if not parts or parts[-1] != p: parts.append(p)
    scenes.add((p, where()))
    now = (hash(g.frame[3]), u32(PTR), u16(X), u16(Y))
    still = still + 1 if now == last else 0; last = now
    if at and u16(DEPTH) & 0xFF >= 0x80:  # opcode 03 = return, but we jumped in and nobody called: the real scene ends here
        print('seed', seed, 'returned from the scene it started in', flush=True); break
    if still == 100:                     # a freeze: record where in the script, keep a state to debug, stop
        base, pc = u32(0x8007948C), u32(0x80079578)
        off = pc - base; rec = where()
        g.shot('%s/still_%s.png' % (out, seed)); g.save('%s/still_%s.state' % (out, seed))
        print('seed', seed, 'FREEZE at frame', g.frames, 'part', p, 'record', rec, 'offset', hex(off), 'bytes', bytes(g.ram[(pc - 24) & 0x1FFFFF:(pc + 24) & 0x1FFFFF]).hex(' '), flush=True)
        break
    n += 1
    if n % 150 == 0: g.shot('%s/s%s_%05d.png' % (out, seed, n))
print('seed', seed, at, 'frames', g.frames, 'rows past the bottom:', low, 'parts visited', parts[:40], flush=True)
open('%s/scenes_%s.txt' % (out, seed), 'w').write(''.join('%d/%d\n' % x for x in sorted(scenes) if x[1] >= 0))
os._exit(0)
