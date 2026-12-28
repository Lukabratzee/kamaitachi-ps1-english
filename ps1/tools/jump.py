#!/usr/bin/env python3
"""Show any scene without playing to it.  jump.py CORE CUE BIOS_DIR OUTDIR PART/RECORD[:PRESSES] ...

For each scene: a throw-away copy of the disc in which the game's first part is swapped for a copy of PART in which every
record starts at RECORD; a new game is started and every page photographed (OUTDIR/pPART_rRECORD_n.png). Jumps from there
to any scene work. Works on discs from tools/build.py (plain, uncompressed parts).

jump.py image CUE OUTDIR PART/RECORD ...   only makes the discs (about 550 MB each), to play in any emulator: start a new game. There the
swapped part stays swapped, so jumps to part 27 go wrong and everything else works."""
import concurrent.futures, glob, os, shutil, struct, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(here, '..', '..', 'common', 'psx')]
from psx_headless import PSX
from discio import Disc
from build import append_file

FIRST = 27                                     # the part a new game starts in


def image(cue, out, part, rec):
    """The throw-away disc. -> (its .bin, [(bytes that are different on it, what they are on the real disc)])"""
    img = os.path.join(out, 'jump_%d_%d.bin' % (part, rec)); src = cue[:-4] + '.bin'
    if sys.platform != 'darwin' or subprocess.run(['cp', '-c', src, img], capture_output=True).returncode: shutil.copyfile(src, img)
    d = Disc(img)
    root = d.read(struct.unpack_from('<I', d.read(16, 0, 2048), 158)[0], 0, 2048)
    lba = struct.unpack_from('<I', root, root.index(b'SCE.PAC') - 31)[0]
    idx = bytearray(d.read(lba, 0, 2048)); ent = [struct.unpack_from('<HH', idx, i) for i in range(0, 2048, 4)]
    was = bytes(idx); ids = [e[0] for e in ent]; k, end = ids.index(part), ids.index(0xFFFF)
    new = bytearray(b''.join(d.read(lba + i, 0, 2048) for i in range(ent[k][1], ent[k + 1][1]))); d.finish()
    n = struct.unpack_from('<H', new, 0)[0]
    table = bytes(new[:n]); new[:n] = new[2 * rec:2 * rec + 2] * (n // 2)
    at = append_file(img, bytes(new)) - lba    # last in the file and in the list, under the number of the first part
    struct.pack_into('<H', idx, 4 * ids.index(FIRST), 99)
    struct.pack_into('<HHHH', idx, 4 * end, FIRST, at, 0xFFFF, at + len(new) // 2048)
    d = Disc(img); d.write(lba, 0, bytes(idx)); d.finish()
    open(img[:-4] + '.cue', 'w').write('FILE "%s" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n' % os.path.basename(img))
    return img, ((bytes(idx[:4 * end + 8]), was), (bytes(new[:n]), table))


def start(core, cue, bios, out, part, rec, buttons=('o', 'x', 'start', 'right', 'o')):
    """A running game that has just entered record `rec` of `part`. buttons: from the title into a new game (here: no memory card)."""
    img, changed = image(cue, out, part, rec)
    g = PSX(core, img[:-4] + '.cue', bios)
    if os.name != 'nt': os.remove(img)         # the core keeps it open; Windows can delete it only later: clean()
    part_now = lambda: g.ram[0x7929C] | g.ram[0x7929D] << 8
    for i in range(6): g.run(300); g.press('start')
    for b in buttons: g.press(b); g.run(120)
    for i in range(200):
        if part_now() == FIRST: break
        g.press('o'); g.run(10)
    g.run(60); ram = bytes(g.ram)
    for key, real in changed:    # both are in memory by now: put the real index
        i = ram.find(key)                                                           # and record table back, so jumps go right
        if i < 0: print('not found in memory: jumps will go wrong')
        while i >= 0: g.ram[i:i + len(key)] = list(real[:len(key)]); i = ram.find(key, i + len(key))
    g.ram[0x7929C] = part                      # and its real number, or a jump to a scene in part FIRST would stay in this one
    return g, lambda: part_now() == part


def clean(out):
    for f in glob.glob(os.path.join(out, 'jump_*')): os.remove(f)


def main(core, cue, bios, out, scene):
    where, _, n = scene.partition(':'); part, rec = map(int, where.split('/'))
    g, inside = start(core, cue, bios, out, part, rec)
    for i in range(int(n or 4)):
        g.run(240); g.shot('%s/p%d_r%d_%d.png' % (out, part, rec, i)); g.press('o')
    print(scene, 'done' if inside() else 'left the part', flush=True)
    os._exit(0)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'image':
        os.makedirs(a[2], exist_ok=True)
        for s in a[3:]: print(image(a[1], a[2], *map(int, s.split('/')))[0])
        sys.exit()
    os.makedirs(a[3], exist_ok=True)
    if len(a) == 5: main(*a)
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda s: subprocess.run([sys.executable, __file__, *a[:4], s]), a[4:]))
    clean(a[3])
