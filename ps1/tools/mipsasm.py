"""Just enough MIPS I assembler for small hooks: one instruction or 'label:' per line, delay slots written out by hand."""
import re, struct

REG = {n: i for i, n in enumerate('zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split())}
I = dict(addiu=9, sltiu=11, andi=12, ori=13)
M = dict(lb=32, lh=33, lw=35, lbu=36, lhu=37, sb=40, sh=41, sw=43)
R = dict(addu=33, subu=35, sltu=43)


def assemble(src, base):
    lines, labels = [], {}
    for l in src.split('\n'):
        l = l.split('#')[0].strip()
        if l.endswith(':'): labels[l[:-1]] = base + 4 * len(lines)
        elif l: lines.append(l)
    out = []
    for i, l in enumerate(lines):
        pc = base + 4 * i
        op, *a = [x for x in re.split(r'[\s,()]+', l.replace('$', '')) if x]
        r = lambda k: REG[a[k]]
        n = lambda s: labels[s] if s in labels else int(s, 0)
        def imm(v, lo=-0x8000, hi=0xFFFF):
            assert lo <= v <= hi, l
            return v & 0xFFFF
        rel = lambda s: imm((n(s) - pc - 4) >> 2, hi=0x7FFF)
        if op == 'nop': w = 0
        elif op == 'move': w = r(1) << 21 | r(0) << 11 | 33
        elif op == 'jr': w = r(0) << 21 | 8
        elif op == 'lui': w = 15 << 26 | r(0) << 16 | imm(n(a[1]))
        elif op == 'sll': w = r(1) << 16 | r(0) << 11 | n(a[2]) << 6
        elif op in I: w = I[op] << 26 | r(1) << 21 | r(0) << 16 | imm(n(a[2]), hi=0x7FFF if op in ('addiu', 'sltiu') else 0xFFFF)
        elif op in M: w = M[op] << 26 | r(2) << 21 | r(0) << 16 | imm(n(a[1]), hi=0x7FFF)
        elif op in R: w = r(1) << 21 | r(2) << 16 | r(0) << 11 | R[op]
        elif op in ('j', 'jal'): w = (2 if op == 'j' else 3) << 26 | (n(a[0]) >> 2 & 0x3FFFFFF)
        elif op == 'b': w = 4 << 26 | rel(a[0])
        elif op in ('beq', 'bne'): w = (4 if op == 'beq' else 5) << 26 | r(0) << 21 | r(1) << 16 | rel(a[2])
        elif op in ('beqz', 'bnez'): w = (4 if op == 'beqz' else 5) << 26 | r(0) << 21 | rel(a[1])
        else: raise SyntaxError(l)
        out.append(w)
    return struct.pack('<%dI' % len(out), *out)


if __name__ == '__main__':  # words taken from the game's own code
    assert assemble('lui $v0, 0x8008\nlw $v0, -0x6a88($v0)\nsll $v1, $a3, 2\naddu $v1, $v1, $s1', 0) == \
        struct.pack('<4I', 0x3C028008, 0x8C429578, 0x00071880, 0x00711821)
    assert assemble('x:\nbne $a1, $v0, x\nnop\nj 0x8003a488', 0x80010000) == struct.pack('<3I', 0x14A2FFFF, 0, 0x0800E922)
    print('ok')
