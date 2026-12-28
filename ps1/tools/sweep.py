#!/usr/bin/env python3
"""Random play from many scenes of every story part.  sweep.py CORE CUE BIOS_DIR OUTDIR [STEP [OFFSET [FRAMES]]]

Starts soak.py at records OFFSET, OFFSET + STEP, ... of each part, five at a time. Prints only the runs with a problem, then the
coverage. Every run makes a copy of the image: free on a Mac (clones), 550 MB of writing elsewhere."""
import concurrent.futures, glob, os, struct, subprocess, sys
import sce
from discio import Disc

SKIP = {12, 22, 25, 31, 32, 39, 40, 41}            # developer notes, music mode, book menu, title, effect lists


def main(core, cue, bios, out, step=16, offset=0, frames=3500):
    d = Disc(cue[:-4] + '.bin'); root = d.read(struct.unpack_from('<I', d.read(16, 0, 2048), 158)[0], 0, 2048)
    lba = struct.unpack_from('<I', root, root.index(b'SCE.PAC') - 31)[0]; idx = d.read(lba, 0, 2048)
    counts = {p: struct.unpack('<H', d.read(lba + s, 0, 2))[0] // 2 for p, s in (struct.unpack_from('<HH', idx, i) for i in range(0, 168, 4)) if p != 0xFFFF}
    ent = [struct.unpack_from('<HH', idx, i) for i in range(0, 176, 4)]
    part = {p: b''.join(d.read(lba + i, 0, 2048) for i in range(s, e)) for (p, s), (_, e) in zip(ent, ent[1:]) if p in counts}
    options = {x for q in part.values() for _, ids in sce.choices(sce.records(q)) for x in ids}   # these start after a choice cleared the page
    runs = [(p, r) for p, n in counts.items() if p not in SKIP for r in range(int(offset), n, int(step)) if (p, r) not in options]
    soak = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'soak.py')

    def one(job):
        n, (p, r) = job
        try: t = subprocess.run([sys.executable, soak, core, cue, bios, out, str(1000 + n), str(frames), '%d/%d' % (p, r)], capture_output=True, text=True, timeout=60).stdout
        except subprocess.TimeoutExpired: t = 'TIMEOUT'
        if 'bottom: 0 ' not in t or 'FREEZE' in t: print('%d/%d' % (p, r), t.strip(), flush=True)

    with concurrent.futures.ThreadPoolExecutor(5) as ex: list(ex.map(one, enumerate(runs)))
    seen = {l for f in glob.glob(os.path.join(out, 'scenes_*.txt')) for l in open(f).read().split()}
    print(len(runs), 'runs;', len(seen), 'different records reached of', sum(n for p, n in counts.items() if p not in SKIP))


if __name__ == '__main__': main(*sys.argv[1:])
