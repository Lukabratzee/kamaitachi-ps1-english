"""Turn one English line into script text: waits, page breaks, one-byte letters.

What the game does with the codes in a Japanese line depends on the quote it is in. Inside 「」 or 『』, 'r' (new line) and
'P' (wait) do nothing, so authors could write 。rP everywhere. English has no such state, so `effective` works out which codes
really act, and the English line gets those: the ones after the last character at its end, the ones in the middle at the
nearest sentence end.
"""
import collections, re
from hook import FREE, RIGHT, LINE_H
from engfont import SPACE, CHARS

LEFT, TOP, ROWS = 8, 0x11, 9      # a tenth row would be cut off at the bottom of the screen (224 lines, a letter has 19)
MARK = 284                             # from about here on the button mark goes to the next row
LAST = (224 - 19 - TOP) / LINE_H   # the lowest row that shows completely, for texts that don't start at the top
SENT = re.compile(r'(?<=[.!?])(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(”?)\s+(?=\S)')
PLAIN = str.maketrans({'ʻ': "'", 'ʼ': "'", '’': "'", '‘': "'", 'ñ': 'n', 'æ': 'ae', 'ï': 'i', 'é': 'e', 'à': 'a',
                       '_': '-', '%': ' percent', '@': '*', '$': '*', '[': '(', ']': ')', '…': '...', '—': '-', '"': '”', '\u3000': ' '})
NAME = '\1'                                    # stands around a name in the text given to Page.text
NAMES = {'n1': 'WWWWWW', 'n2': 'WWWWWW'}      # the player types these (six letters at most): leave room for the widest
CODE = r'\{(?:n[1-6]|C\d)\}'                 # codes allowed inside the English: {n1} name, {C4} text colour
TOK = re.compile(CODE + '|.', re.S)


class Quote:
    def __init__(self): self.a = self.b = False


def effective(ja, q):
    """[(position 0..1, codes)] that act in this Japanese line; position 1 = after the last character. Updates quote state q."""
    out, cur, i, seen = [], '', 0, 0
    total = sum(ord(c) > 0x7F for c in ja) or 1
    auto = False
    def flush():
        nonlocal cur
        if cur: out.append((seen / total, cur)); cur = ''
    while i < len(ja):
        c = ja[i]; i += 1
        if ord(c) > 0x7F:
            if c == '\u3000' and seen == total - 1: seen += 1; continue
            flush(); seen += 1
            if c == '「': q.a = True
            elif c == '」': q.a = False
            elif c == '『': q.b = True
            elif c == '』': q.b = False
            continue
        quoted = q.a or q.b
        if c == 'n': i += 1; flush()                   # a name: text
        elif c in 'Ccvhsw': i += 1
        elif c == 'o': auto = True
        elif c == 'r': cur += '' if quoted or auto else 'r'
        elif c in 'pP':
            if auto and (c == 'p' or not quoted): cur += 'o' + c if ja[i:i + 1] == 'g' else ''   # 'o': no wait and no new line
            elif c == 'p' or not quoted: cur += c
            auto = False
        elif c in 'g@': cur += c
        elif c == 'k': cur += '' if q.a else 'k'
    if cur: out.append((1.0, cur))
    return out


class Page:
    """Follows the cursor the way the patched routine moves it."""
    def __init__(self, width, left=LEFT): self.w, self.left, self.x, self.row, self.top = width, left, left, 0, 0
    def copy(self):
        p = Page(self.w, self.left); p.x, p.row, p.top = self.x, self.row, self.top; return p
    def code(self, codes):
        for c in codes:
            if c in 'r@': self.x = self.left; self.row += 1
            elif c == 'g': self.x, self.row, self.top = self.left, 0, 0
    def height(self, y): self.row = self.top = (y - TOP) / LINE_H
    def text(self, s):
        for i, word in enumerate(s.split(' ')):
            n = guess = sum(self.w[c] + 1 for c in word if c != NAME)
            if NAME in word:                       # the wrap routine (hook.py) counts a name as 10 per letter, and more near the edge
                for name in re.findall(NAME + '(.*?)' + NAME, word): guess += sum(10 - self.w[c] - 1 for c in name)
                if self.x + SPACE + guess - sum(self.w[c] + 1 for c in word[word.rindex(NAME) + 1:]) >= 294: guess += 32
            if i and self.x > self.left:
                if self.x + SPACE + guess > RIGHT: self.x = self.left; self.row += 1
                else: self.x += SPACE
            self.x += n
    def japanese(self, ja):
        for c in ja:
            if ord(c) > 0x7F:
                if self.x >= 0x120: self.x = self.left; self.row += 1
                self.x += 17


def plain(s):
    return re.sub(CODE, lambda m: '' if m[0][1] == 'C' else NAME + NAMES.get(m[0][1:3], 'Mikimoto') + NAME, s)


def clean(en):
    en = re.sub(r'\s+', ' ', en.translate(PLAIN)).strip()
    bad = {c for c in re.sub(CODE, '', en) if c != ' ' and c not in CHARS}
    assert not bad, (bad, en)
    return en


def compose(en, codes, page, prev, breaks=True):
    """-> list of ('t', text) / ('c', codes). prev: the previous line's list; its closing wait may become a page break."""
    en = clean(en)
    inner = [(p, c) for p, c in codes if p < 1 and 'o' not in c]   # 'o' + P: no wait
    tail = ''.join(c for p, c in codes if p == 1)
    parts, last = [], 0
    for m in SENT.finditer(en):
        parts.append(en[last:m.start() + len(m[1])]); last = m.end()
    parts.append(en[last:])
    ends, n = [], 0
    for s in parts: n += len(s); ends.append(n / max(1, len(en)))
    after = collections.defaultdict(str)
    for p, c in inner:                                 # nearest sentence end that is still free
        free = [i for i in range(len(parts) - 1) if i not in after]
        if free: after[min(free, key=lambda i: abs(ends[i] - p))] = c
    out = []
    for i, s in enumerate(parts):
        trial = page.copy(); trial.text(plain(s if not out or out[-1][0] == 'c' and page.x == page.left else ' ' + s))
        waits = re.search('[pP]', after[i] if i in after else tail if i == len(parts) - 1 else '')
        low = trial.row > LAST or waits and trial.x >= MARK and trial.row + 1 > LAST        # the button mark needs room too
        if breaks and low and page.row > page.top:                      # would run off the bottom: turn the page first
            holder = out if out else prev
            if holder and holder[-1][0] == 'c' and re.search('[pP]', holder[-1][1]) and 'g' not in holder[-1][1]:
                holder[-1] = ('c', 'pg')
            else: holder = out; out.append(('c', 'pg'))
            top = page.top; page.code('g')
            if top: y = round(top * LINE_H + TOP); page.height(y); holder.append(('y', y))      # still below the picture
        if page.x > page.left and (out or prev): out.append(('t', ' '))
        out.append(('t', s)); page.text((' ' if page.x > page.left else '') + plain(s))
        if i in after: out.append(('c', visible(after[i], page))); page.code(after[i])
    if tail: out.append(('c', visible(tail, page))); page.code(tail)
    return out


def visible(codes, page):
    """On a full page 'rp' would put the button mark on a row that is cut off: wait first, then go down."""
    return re.sub('^r([pP])', r'\1r', codes) if page.row + 1 > LAST else codes


def pairs(corpus, n):
    """The n most useful letter pairs (greedy, recounted after each choice)."""
    words = collections.Counter()
    for s in corpus:
        for piece in re.split(CODE, s):
            for w in re.findall(r' ?[^ ]+| ', piece): words[tuple(w)] += 1
    got = []
    for _ in range(n):
        cnt = collections.Counter()
        for w, k in words.items():
            for a, b in zip(w, w[1:]):
                if len(a) == len(b) == 1: cnt[a + b] += k
        if not cnt: break
        best = cnt.most_common(1)[0][0]; got.append(best)
        new = collections.Counter()
        for w, k in words.items():
            o, i = [], 0
            while i < len(w):
                if i + 1 < len(w) and w[i] + w[i + 1] == best and len(w[i]) == 1: o.append(best); i += 2
                else: o.append(w[i]); i += 1
            new[tuple(o)] += k
        words = new
    return got


class Codec:
    def __init__(self, corpus):
        singles = ' ' + CHARS
        self.pairs = pairs(corpus, len(FREE) - len(singles))
        same = {c: ord(c) for c in singles if ord(c) in FREE}
        rest = [b for b in FREE if b not in same.values()]
        self.enc = dict(same)
        for s in [c for c in singles if c not in same] + self.pairs: self.enc[s] = rest.pop(0)
        self.dec = {b: s for s, b in self.enc.items()}

    def encode(self, items):
        out = bytearray()
        for kind, s in items:
            if kind == 'c': out += s.encode(); continue
            if kind == 'y': out += bytes([0, 0x19, s, 0, 0]); continue      # end the text, set the height, begin a text
            t, i = TOK.findall(s), 0
            while i < len(t):
                if len(t[i]) > 1: out += t[i][1:3].encode(); i += 1
                elif i + 1 < len(t) and t[i] + t[i + 1] in self.enc: out.append(self.enc[t[i] + t[i + 1]]); i += 2
                else: out.append(self.enc[t[i]]); i += 1
        return bytes(out)


if __name__ == '__main__':
    q = Quote()
    assert effective('「無駄ですよ。rpこのあたりは。rP」Pg', q) == [(7 / 15, 'p'), (1.0, 'Pg')]
    assert effective('風が吹いた。rP', q) == [(1.0, 'rP')]
    assert effective('終わりo。rp', Quote()) == []
    assert effective('終わりo。pg', Quote()) == [(1.0, 'opg')]
    c = Codec(['the thin thing. {n1} ran'] * 3 + ['abcdefg'])
    assert len(SENT.findall('Hi, Mr. Kayama. Mrs. Kayama! Go. Now')) == 3
    b = c.encode([('t', 'the {n1}'), ('c', 'rp')])
    assert b.endswith(b'n1rp') and len(b) < 9
    print('ok')
