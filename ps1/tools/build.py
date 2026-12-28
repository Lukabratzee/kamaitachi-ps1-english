#!/usr/bin/env python3
"""Build a patched disc image of Kamaitachi no Yoru Tokubetsu Hen (PS1).

  build.py ORIGINAL.bin OUT.bin en FILE     English from FILE (translation/script.tsv: part, record, index, en)
                                            en '' keeps the Japanese; '-' keeps only the line's waits/page breaks;
                                            '~' drops the line altogether.
  build.py ORIGINAL.bin OUT.bin test        every line becomes its ID, e.g. 'P01R002S3' (+ its end codes)
  build.py ORIGINAL.bin OUT.bin same        rebuild with no text changes (layout check)

What changes on the disc:
  SCE.PAC      rebuilt with every part uncompressed (the game accepts plain parts), appended after the last sector; its
               directory record and the volume size are updated. The game finds files by name, so nothing else moves.
  SLPS_017.94  (en only) the one-byte English hook, see hook.py, and the default names Tooru / Mari
  BIN.PAC      (en only) English glyphs in the game's font, see engfont.py
               and the staff credits, see titles.py
  BGD.PAC      (en only) pictures with text: see pictures.py (controller, suspects, end marks, book covers) and titles.py (logos)
  SN2_OP.STR   (en only) the text in the opening film, see movie.py
EDC/ECC are regenerated for every sector written.
"""
import collections, os, re, shutil, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
import sce
from ike import Ike
from discio import Disc
from psx_sector import fix_form1
import engfont, hook, layout, movie, pictures, scenemap, system, titles

SEC = 2352
PLACED = ((0, 2), (0, 70), (0, 98), (0, 101))   # records with letters placed one by one; English lines need none of that
PART_MAX = 0xB000   # the game keeps parts in fixed buffers and copies exactly this much around choices
END_CODES = re.compile(r'[A-Za-z@0-9]*$')  # trailing inline codes (rp, pg, rP, Pg, ...) kept on every line


LBA = {'SLPS_017.94': 38, 'BIN.PAC': 29098, 'BGD.PAC': 5600, 'SN2_OP.STR': 38360}

NAMES_AT = ((0x800792D4, hook.CODE_END - 32, 'Tooru'), (0x800792CC, hook.CODE_END - 16, 'Mari'))   # old string, new place


def fullwidth(s):
    return ''.join(chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else '\u3000' if c == ' ' else c for c in s)


def rebuild_part(sub, new_text, placed=()):
    """Return part bytes with every text span replaced by new_text(record, index, old_bytes) -> bytes."""
    recs = sce.records(sub)
    out, moved, pos = [], [], 2 * len(recs)            # moved: (old offset, bytes added from there on)
    offs, old_pos = [], pos
    for r, rec in enumerate(recs):
        offs.append(pos)
        texts = [(off, i, old) for i, (off, old) in enumerate(sce.strings(rec))] + [(off, i, old) for i, off, old in sce.shorts(rec) if r not in placed]
        new, steps = rec, [[(off, len(old), new_text(r, i, old)) for off, i, old in texts]]
        for step in range(1 + (r in placed)):
            if step: steps.append(sce.unplace(new))
            new = bytearray(new)
            for off, n, t in sorted(steps[-1], reverse=True): new[off:off + n] = t
            new = bytes(new)
        out.append(new); moved.append((old_pos, pos, steps)); pos += len(new); old_pos += len(rec)

    def follow(p):
        """Where the byte at old offset p is now."""
        old, new, steps = max(m for m in moved if m[0] <= p)
        p -= old
        for step in steps:
            assert not any(o < p < o + n for o, n, _ in step), 'pointer into a text'
            p += sum(len(t) - n for o, n, t in step if o + n <= p)
        return new + p

    part = bytearray(struct.pack('<%dH' % len(offs), *offs) + b''.join(out))
    for at, target in sce.pointers(sub):
        t = follow(target); at = follow(at)
        assert part[at:at + 2] == target.to_bytes(2, 'little') and (part[t] == sub[target] or part[t - 1] == sub[target - 1])
        part[at:at + 2] = t.to_bytes(2, 'little')
    return bytes(part)


def raised(parts):
    """Texts below a picture at y 168 have room for two rows; from 158 three rows fit."""
    out = []
    for pid, packed, sub in parts:
        new = bytearray(sub); at = struct.unpack_from('<H', sub, 0)[0]
        for rec in sce.records(sub):
            for o, y in sce.heights(bytes(rec)):
                if y == 168: new[at + o + 1] = 158
            at += len(rec)
        out.append((pid, packed, bytes(new)))
    return out


def build_pac(pac, ike, new_text_for_part, english=False):
    parts = sce.part_data(pac, ike)
    if english: parts = raised(parts)
    body, index, sector, sizes = [], [], 1, {}
    for pid, _, sub in parts:
        data = rebuild_part(sub, lambda r, i, old: new_text_for_part(pid, r, i, old),
                            [r for p, r in PLACED if p == pid] if english else ())
        sizes[pid] = len(data)
        data += b'\0' * (-len(data) % 2048)
        index.append(struct.pack('<HH', pid, sector)); sector += len(data) // 2048
        body.append(data)
    index.append(struct.pack('<HH', 0xFFFF, sector))
    over = {p: n - PART_MAX for p, n in sizes.items() if n > PART_MAX}
    print('largest parts:', sorted(sizes.items(), key=lambda t: -t[1])[:14])
    if over: raise SystemExit('over the 0xB000-byte part buffer by: %s' % over)
    head = b''.join(index); head += b'\0' * (2048 - len(head))
    return head + b''.join(body)


def bcd(v):
    return ((v // 10) << 4) | (v % 10)


def append_file(path, data):
    """Append data as Form 1 sectors to a MODE2/2352 image; return its first LBA."""
    size = os.path.getsize(path)
    assert size % SEC == 0
    lba0 = size // SEC
    n = len(data) // 2048
    with open(path, 'ab') as f:
        for i in range(n):
            a = lba0 + i + 150
            s = bytearray(SEC)
            s[0] = 0; s[1:11] = b'\xff' * 10; s[11] = 0
            s[12:15] = bytes([bcd(a // 4500), bcd(a // 75 % 60), bcd(a % 75)]); s[15] = 2
            sub = 0x89 if i == n - 1 else 0x08  # data; last sector: EOR | EOF | data
            s[16:24] = bytes([0, 0, sub, 0, 0, 0, sub, 0])
            s[24:2072] = data[i * 2048:(i + 1) * 2048]
            f.write(fix_form1(s))
    return lba0


def repoint(disc, name, lba, size, total):
    """Patch the root directory record of `name` and the PVD volume size."""
    pvd = disc.read(16, 0, 2048)
    root_lba, root_size = struct.unpack_from('<I', pvd, 156 + 2)[0], struct.unpack_from('<I', pvd, 156 + 10)[0]
    d = disc.read(root_lba, 0, root_size)
    i = 0
    while i < len(d):
        n = d[i]
        if n == 0:
            i = (i // 2048 + 1) * 2048; continue
        nl = d[i + 32]
        if d[i + 33:i + 33 + nl].split(b';')[0] == name.encode():
            rec = struct.pack('<I', lba) + struct.pack('>I', lba) + struct.pack('<I', size) + struct.pack('>I', size)
            disc.write(root_lba, i + 2, rec)
            break
        i += n
    else:
        raise SystemExit('%s not in root directory' % name)
    disc.write(16, 80, struct.pack('<I', total) + struct.pack('>I', total))


def put(page, kind, s):
    """Move `page` as an item of layout.compose does ('j': Japanese text)."""
    if kind == 'c': page.code(s)
    elif kind == 't': page.text(layout.plain(s))
    elif kind == 'y': page.height(s)
    else: page.japanese(s)


def turn_earlier(items, keys, width, room):
    """Make the text above a choice fit in `room` rows: turn the latest possible wait in it into a page break."""
    page = layout.Page(width)
    spots = [(k, i) for k in keys if k in items for i, (t, c) in enumerate(items[k]) if t == 'c' and re.search('[pP]', c)]
    best = None
    for k, i in spots:                                  # earliest break that leaves few enough rows keeps the most context
        page = layout.Page(width)
        for q in keys:
            for j, (t, c) in enumerate(items.get(q, [])):
                if (q, j) <= (k, i): continue
                put(page, t, c)
        if page.row + (page.x > page.left) <= room: best = (k, i); break
    if best is None or best == spots[-1] and items[best[0]][best[1]][1].count('g'): return False
    k, i = best
    if 'g' not in items[k][i][1]: items[k][i] = ('c', 'pg')
    return True


def lay(key, page, quote, prev, items, japanese, lines, breaks):
    """Lay out one text on `page`, its result in items[key]; returns the new `prev` for layout.compose."""
    ja, en = japanese[key], lines.get(key); codes = layout.effective(ja, quote)
    if key[2] % 1 and not ja.strip('@p'):         # stays as it is, but on a full page the button mark must not go down first
        if ja == '@p' and page.row + 1 > layout.LAST: items[key] = [('c', 'p@')]
        page.code(ja); return prev
    if en is None: page.japanese(ja); page.code(''.join(c for _, c in codes)); return None
    if en == '~': items[key] = []; return prev
    if en == '-':
        empty = page.x == page.left             # nothing written since the last wait or page break: no second one
        items[key] = [('c', layout.visible(c, page)) for p, c in codes if p == 1 and not (empty and (page.row == 0 or 'g' not in c))]; page.code(''.join(c for _, c in items[key]))
        return items[key] if items[key] or not prev else prev
    items[key] = layout.compose(en, codes, page, prev, breaks)
    return items[key]


def english(pac, ike, ext, tsv):
    """-> (new_text function, [(file, offset, bytes)] patches)."""
    exe, binpac = (open(os.path.join(ext, n), 'rb').read() for n in ('SLPS_017.94', 'BIN.PAC'))
    lines = {}
    for row in open(tsv, encoding='utf-8').read().split('\n')[1:]:
        if row.strip():
            p, r, i, en = row.split('\t')[:4]
            if en: lines[int(p), int(r), int(i)] = en
    japanese, option, screens, recs = {}, set(), [], {}       # option: keys drawn as choice text
    for pid, _, sub in raised(sce.part_data(pac, ike)):
        for r, rec in enumerate(sce.records(sub)):
            for i, (_, old) in enumerate(sce.strings(bytes(rec))): japanese[pid, r, i] = old.decode('cp932')
            if (pid, r) not in PLACED and any((pid, r, i) in lines for i in range(3)):
                for i, _, old in sce.shorts(bytes(rec)): japanese[pid, r, i] = old.decode('cp932'); lines[pid, r, i] = '-'
        recs[pid] = [bytes(x) for x in sce.records(sub)]
        screens += [(pid, r, ids) for r, ids in sce.choices(recs[pid])]
    for _, _, ids in screens:
        option |= {(p, k, i) for p, k in ids for i in range(sce.option_strings(recs[p][k]))}
    used = {int.from_bytes(c.encode('cp932'), 'big') for k, s in japanese.items() if k not in lines for c in s if ord(c) > 0x7F}
    for m in re.finditer(rb'(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){2,}', exe):              # EXE menus and messages
        used |= {m[0][k] << 8 | m[0][k + 1] for k in range(len(m[0]) - 1)}
    font, info = engfont.build(binpac, exe, os.path.join(ext, '..', 'assets', 'RobotoCondensed.ttf'), used)
    codec = layout.Codec([layout.clean(e) for e in lines.values() if e not in '-~'])
    width = {c: w for c, (_, w) in info.items()}
    count = {p: len(x) for p, x in recs.items()}
    flow = {(p, r): v for p, x in recs.items() for r, v in sce.links(x, count).items()}
    offset = {(p, r, i): o for p, x in recs.items() for r, rec in enumerate(x)
              for i, o in [(i, o) for i, (o, _) in enumerate(sce.strings(rec))] + [(i, o) for i, o, _ in sce.shorts(rec)]}
    by_rec = collections.defaultdict(list)
    for key in sorted(japanese): by_rec[key[:2]].append(key)
    heights = {(p, r): sce.heights(rec) for p, x in recs.items() for r, rec in enumerate(x)}
    # A scene can be entered from several others, with their text still on the page. start = the fullest page each record can begin with:
    # lay everything out, pass the pages on along the jumps, and repeat until no page gets fuller.
    start = {}
    for turn in range(60):
        items, rows_of, ends, changed = {}, {}, {}, False
        for rec_id in sorted(flow):
            keys = by_rec[rec_id]; opts = [k for k in keys if k in option]
            if opts:                               # drawn on the choice screen, further in; no page breaks possible
                page, quote, prev = layout.Page(width, layout.LEFT + 16), layout.Quote(), None
                for k in opts: prev = lay(k, page, quote, prev, items, japanese, lines, False)
                rows_of[rec_id] = page.row + (page.x > page.left)
            # once a choice is made the page is cleared and the option's text shown again, as story text
            page = layout.Page(width); quote, prev = layout.Quote(), None
            if not opts: page.row, page.x = start.get(rec_id, (0, layout.LEFT))
            jumped = layout.Page(width); jumped.row, jumped.x = start.get(rec_id, (0, layout.LEFT))      # or a jump leads here: no new page
            states = [(-1, page.row, page.x)]; low = list(heights[rec_id])
            for k in keys:
                while low and low[0][0] < offset[k]: page.height(low.pop(0)[1])
                if k in option:
                    layout.effective(japanese[k], quote)
                    for p in (page, jumped):
                        for t, c in items.get(k, [('j', japanese[k])]): put(p, t, c)
                    if (jumped.row, jumped.x) > (page.row, page.x) and (*rec_id, int(k[2]) + 1) not in option: page = jumped
                    prev = None
                else: prev = lay(k, page, quote, prev, items, japanese, lines, True)
                states.append((offset[k], page.row, page.x))
            ends[rec_id] = page.row + (page.x > page.left)
            jumps, on = flow[rec_id]
            for o, to in jumps + ([(1 << 30, (rec_id[0], rec_id[1] + 1))] if on else []):
                s = max(states[:1] + [s for s in states if s[0] < o], key=lambda s: s[0])[1:]
                if s > start.get(to, (0, layout.LEFT)): start[to] = s; changed = True
        if not changed: break
    else: print('page model did not settle')
    for pid, r, ids in screens:
        n = sum(rows_of.get(k, 0) for k in ids); top = ends.get((pid, r), 0)
        if top + n <= layout.ROWS: continue
        above = [(pid, r)] if by_rec[pid, r] else [k for k, (js, on) in flow.items() if ends[k] + n > layout.ROWS and
                 ((pid, r) in [to for _, to in js] or on and (k[0], k[1] + 1) == (pid, r))]       # no text of its own: the scenes before it
        if not all([turn_earlier(items, by_rec[k], width, layout.ROWS - n) for k in above]):
            print('TALL CHOICE %d/%d: %d rows of text above + %d' % (pid, r, top, n))
            for k in ids:
                for i in range(9):
                    if (*k, i) in option: print('   %d/%d/%d|%s' % (*k, i, lines.get((*k, i), japanese[(*k, i)])))
    blank = [k for k in sorted(option) if k[2] == 0 and all(lines.get((*k[:2], i)) == '-' for i in range(99) if (*k[:2], i) in option)]
    for k in blank:
        i = sorted(japanese).index(k); a = sorted(japanese)[i - 1]
        print('CHOICE WITHOUT TEXT %d/%d/%d %s' % (*k, japanese[k]), '| before: %d/%d/%d' % a, japanese[a], '|', lines.get(a), '| after:', lines.get((*k[:2], 1)))
    patches = [('BIN.PAC', engfont.FONT_OFF, font)]
    tab, hooked = hook.patch(codec.dec, info, engfont.SPACE)
    hooked += system.patch(exe, codec, tab, engfont.SPACE, os.path.join(os.path.dirname(tsv), 'system.tsv'), width)
    hooked += scenemap.patch(exe, codec, width, engfont.SPACE, os.path.join(os.path.dirname(tsv), 'map.tsv'))
    hooked += scenemap.endings(exe, codec, width, engfont.SPACE, os.path.join(os.path.dirname(tsv), 'endings.tsv'))
    patches += [('SLPS_017.94', a - 0x80010000 + 0x800, d) for a, d in hooked]
    # Default player names: pointer table at 0x8006B74C. The originals are 8-byte slots, so the longer names go after the hook.
    for old, at, name in NAMES_AT:
        patches.append(('SLPS_017.94', at - 0x80010000 + 0x800, fullwidth(name).encode('cp932') + b'\0'))
        k = next(k for k in (0x8006B74C, 0x8006B750) if struct.unpack_from('<I', exe, k - 0x80010000 + 0x800)[0] == old)
        patches.append(('SLPS_017.94', k - 0x80010000 + 0x800, struct.pack('<I', at)))
    # In two scenes (3/72, 20/2) a voice calls her name: clip 84 if she has the default name, 153 if not. Compare with the English one.
    at = NAMES_AT[1][1]
    for hi, lo in system.refs(exe, 0x80079324):
        patches += [('SLPS_017.94', a - 0x80010000 + 0x800, struct.pack('<H', v)) for a, v in ((hi, (at + 0x8000) >> 16), (lo, at & 0xFFFF))]
    print('letter pairs:', ' '.join(p.replace(' ', '_') for p in codec.pairs))
    return (lambda p, r, i, old: codec.encode(items[p, r, i]) if (p, r, i) in items else old), patches


def main():
    orig, out, mode = sys.argv[1:4]
    here = os.path.dirname(os.path.abspath(__file__))
    ext = os.path.join(here, '..', 'extract')
    pac = open(os.path.join(ext, 'SCE.PAC'), 'rb').read()
    ike = Ike(os.path.join(ext, 'SLPS_017.94'))

    patches, film = [], []
    if mode == 'same':
        def new_text(p, r, i, old): return old
    elif mode == 'test':
        def new_text(p, r, i, old):
            if i % 1: return old
            tail = END_CODES.search(old.decode('cp932')).group()
            return (fullwidth('P%02dR%03dS%d' % (p, r, i)) + tail).encode('cp932')
    elif mode == 'en':
        new_text, patches = english(pac, ike, ext, sys.argv[4])
        ttf = os.path.join(here, '..', 'assets', 'RobotoCondensed.ttf')
        patches += [('BGD.PAC', at, data) for at, data in pictures.patch(ext, ike, ttf)] + titles.patch(ext, ttf)[0]
        film = movie.patch(orig, LBA['SN2_OP.STR'])
    else:
        raise SystemExit(__doc__)

    new_pac = build_pac(pac, ike, new_text, mode == 'en')
    shutil.copyfile(orig, out)
    lba = append_file(out, new_pac)
    total = os.path.getsize(out) // SEC
    disc = Disc(out)
    repoint(disc, 'SCE.PAC', lba, len(new_pac), total)
    for name, off, data in patches:
        disc.write(LBA[name], off, data)
    for sector, data in film: disc.write(sector, 0, data)
    disc.finish()
    print('SCE.PAC: %d -> %d bytes, now at LBA %d; image %d sectors' % (len(pac), len(new_pac), lba, total))


if __name__ == '__main__':
    assert fullwidth('P1 a') == 'Ｐ１\u3000ａ'
    main()
