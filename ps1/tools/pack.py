#!/usr/bin/env python3
"""Compressor for the game's "ike" format (the game's own decompressor is at 0x800356C8).

Body: flag bits, lowest first, in 16-bit words that are fetched as soon as the previous one is used up, mixed with bytes.
  1                    one literal byte
  0 0 byte 0           2 bytes from 1-256 back (byte 0xFF = 1 back means: one more bit, 0 = end of data)
  0 0 byte 1 b b b     2 bytes from 257-2304 back
  0 1 byte + distance bits + length bits     3-272 bytes
"""
import collections, itertools

HEAD = 13                                       # magic 5, ? 1, packed size 2, checksum 2, flags 1, unpacked size (low half) 2


def _distances():
    """{(distance - 1) // 256: flag bits} for 2-byte and for longer copies"""
    short, long = {}, {}
    def put(t, d, bits):
        if d not in t or len(bits) < len(t[d]): t[d] = bits
    put(short, 0, '0')
    for b in itertools.product('01', repeat=3): put(short, 1 + sum(n for n, x in zip((4, 2, 1), b) if x == '0'), '1' + ''.join(b))
    for c1 in '01':
        t = int(c1 == '0'); put(long, t, c1 + '1'); put(long, t + 2, c1 + '01')
        for d1 in '01':
            u = 2 * t + (d1 == '0'); put(long, u + 4, c1 + '00' + d1 + '1')
            for d2 in '01':
                v = 2 * u + (d2 == '0'); put(long, v + 8, c1 + '00' + d1 + '0' + d2 + '1')
                for d3 in '01': put(long, 2 * v + (d3 == '0') + 16, c1 + '00' + d1 + '0' + d2 + '0' + d3)
    return short, long


SHORT, LONG = _distances()
LENGTH = {3: '1', 4: '01', 5: '001', 6: '0001', 7: '000010', 8: '000011'}
for n in range(8): LENGTH[9 + n] = '000000' + format(n, '03b')
FAR = (max(LONG) + 1) * 256


def compress(data, head, tries=48):
    """head: the 13 header bytes of the original; the packed size in it is updated, nothing reads the checksum."""
    n = len(data); best = [None] * n; seen = collections.defaultdict(collections.deque)
    pairs = {}
    for i in range(n - 1):                      # candidates per position: {length: distance}, nearest first
        c = {}; k = data[i:i + 2]; j = pairs.get(k)
        if j is not None and 1 < i - j <= 2304: c[2] = i - j
        pairs[k] = i; k = data[i:i + 3]
        if len(k) == 3:
            top = 2; q = seen[k]
            for j in itertools.islice(q, tries):
                if i - j > FAR: break
                m = min(272, n - i); l = top + 1
                if l > m: break
                if data[j:j + l] != data[i:i + l]: continue
                while l < m and data[j + l] == data[i + l]: l += 1
                for x in range(top + 1, l + 1): c[x] = i - j
                top = l
            q.appendleft(i)
            if len(q) > tries: q.pop()
        best[i] = c
    cost = [0] * (n + 1); step = [(1, 0)] * n   # cheapest way from each position to the end, in bits
    for i in range(n - 1, -1, -1):
        b, s = 9 + cost[i + 1], (1, 0)
        for l, d in (best[i] or {}).items():
            h = (d - 1) >> 8
            w = 10 + (len(SHORT[h]) if l == 2 else len(LONG[h]) + (len(LENGTH[l]) if l < 17 else 13)) + cost[i + l]
            if w < b: b, s = w, (l, d)
        cost[i], step[i] = b, s
    out = bytearray(2); at, used, word = 0, 0, 0

    def bits(s):
        nonlocal at, used, word
        for x in s:
            word |= int(x) << used; used += 1
            if used == 16:
                out[at:at + 2] = word.to_bytes(2, 'little'); at, used, word = len(out), 0, 0; out.extend(b'\0\0')

    i = 0
    while i < n:
        l, d = step[i]
        if l == 1: bits('1'); out.append(data[i])
        else:
            bits('00' if l == 2 else '01'); out.append(-d & 0xFF)
            if l == 2: bits(SHORT[(d - 1) >> 8])
            else:
                bits(LONG[(d - 1) >> 8])
                if l < 17: bits(LENGTH[l])
                else: bits('000001'); out.append(l - 17)
        i += l
    bits('00'); out.append(0xFF); bits('00')
    out[at:at + 2] = word.to_bytes(2, 'little')
    h = bytearray(head[:HEAD]); h[6:8] = (len(out) & 0xFFFF).to_bytes(2, 'little')
    assert int.from_bytes(h[11:13], 'little') == n & 0xFFFF
    return bytes(h + out)
