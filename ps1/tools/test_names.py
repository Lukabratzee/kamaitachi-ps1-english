#!/usr/bin/env python3
"""Type every accepted name of the killer on the real screen with the pad.  test_names.py CORE CUE BIOS_DIR OUTDIR

The game asks three times (three stages of the mystery), each with its own right answers and its own result numbers."""
import os, subprocess, sys
import jump, system

RESULTS = {33: ('mode 20', 5, {0: 0, 1: 1, 4: 2, 7: 3}, 4), 0: ('mode 21', 4, {0: 0, 1: 1, 6: 2}, 3),
           44: ('mode 22', 5, {0: 0, 8: 1, 9: 1, 10: 1, 11: 2, 5: 3}, 4)}      # record of part 13: (label, no match, suspect: result, other suspects)
SLOT = {33: 3, 0: 4, 44: 5}


def type_name(g, name):
    grid, x, y = ''.join(system.ROWS), 0, 0
    tap = lambda b: g.press(b, hold=2, after=4)
    for c in name:
        r, q = divmod(grid.index(c), 15)
        while y < r: tap('down'); y += 1
        while y > r: tap('up'); y -= 1
        while x < q: tap('right'); x += 1
        while x > q: tap('left'); x -= 1
        tap('o')


def main(core, cue, bios, out, rec):
    label, nobody, right, other = RESULTS[rec]
    g, _ = jump.start(core, cue, bios, out, 13, rec); g.run(600)
    state = '%s/names%d.state' % (out, rec); g.save(state); g.shot('%s/names%d_empty.png' % (out, rec))
    bad = 0
    tests = [(w, i) for i, (ws, _) in enumerate(system.SUSPECTS) for w in ws.split()] + [('XYZ', None), ('TANAK', None)]
    for n, (w, i) in enumerate(tests):
        g.load(state); g.run(2)
        g.ram[0x79297] = 0x77
        w = w if n % 2 else w[0] + w[1:].lower()
        type_name(g, w)
        if n in (0, 5): g.shot('%s/names%d_typed%d.png' % (out, rec, n))
        g.press('tri'); g.run(240)
        got, want = g.ram[0x79297], nobody if i is None else right.get(i, other)
        if n in (0, len(tests) - 1): g.shot('%s/names%d_after%d.png' % (out, rec, n))
        p = int.from_bytes(bytes(g.ram[0x6B030 + 4 * SLOT[rec]:0x6B034 + 4 * SLOT[rec]]), 'little') & 0x1FFFFF
        name = bytes(g.ram[p:p + 16]).split(b'\0')[0]
        if got != want: bad += 1; print(label, w, 'result', hex(got), 'wanted', want, name)
    os.remove(state)
    print(label, len(tests), 'names,', bad, 'wrong; last name bytes', name, flush=True)
    os._exit(0)


if __name__ == '__main__':
    a = sys.argv[1:]; os.makedirs(a[3], exist_ok=True)
    sys.excepthook = lambda *e: (print(e[0].__name__, e[1], flush=True), os._exit(1))
    if len(a) == 5: main(*a[:4], int(a[4]))
    for p in [subprocess.Popen([sys.executable, __file__, *a, str(r)]) for r in RESULTS]: p.wait()
    jump.clean(a[3])
