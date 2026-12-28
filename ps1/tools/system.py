"""Everything outside the story: menus and messages, the name entry screen, and the check of the killer's name.

  * 0x80038658 draws all menu text (x, y, string, fixed step or 0). It is written anew: same codes (c0-c7 colour, n1/n2 names,
    s8/ss space, rr new line), plus the one-byte English letters of hook.py.
  * 0x800432EC(result, name number, value, suspect 0-11) returns value if the typed name is one of the suspect's, and
    replaces it with the full name. It is written anew with a table: upper/lower case ignored, first six letters count.
  * The character grids (0x8006FBA4: big-endian offsets, section 11 = killer, 0 = the other two names) get the alphabet.
Menu strings (translation/system.tsv: address in 0x8001xxxx, English; | = new line) stay at their address if they fit, and move
to the space of the old answers if not.
"""
import os, re, struct
from mipsasm import assemble

DRAW, DRAW_END = 0x80038658, 0x80038B88
CHECK, CHECK_END = 0x800432EC, 0x80043B8C
POOL, POOL_END = 0x80011FDC, 0x80012424       # the Japanese answers
GRID = 0x8006FBA4
NAME_MAX = 15                                 # name buffers and the save file hold 16 bytes

# suspect number -> (accepted answers, first six letters; name used from then on)
SUSPECTS = [
    ('MIKIMO YOUSUK YOSUKE BEARD CAMERA PHOTOG', 'Mikimoto'),
    ('TANAKA ICHIRO', 'Tanaka'),
    ('KOBAYA JIROU JIRO OWNER UNCLE', 'Mr. Kobayashi'),
    ('KYOUKO KYOKO AUNT', 'Kyouko'),
    ('KAYAMA SEIICH PRESID BOSS OSAKA', 'Mr. Kayama'),
    ('HARUKO MRSKAY', 'Haruko'),
    ('TOSHIO KUBOTA', 'Toshio'),
    ('MIDORI SHINOZ PONYTA', 'Midori'),
    ('AKI KAWAMU', 'Aki'),
    ('KANAKO WATASE', 'Kanako'),
    ('KEIKO KITANO', 'Keiko'),
    ('GIRLS OFFICE OLS OL TRIO THREE', 'the three girls'),
]
# strings kept next to other data, up to 7 bytes: address, English
# The book screen. English puts the number last ("Play 1") and its words are wider than one kanji: (instruction, new operand)
BOOK = [(0x80033A24, 0x2644003A), (0x800339FC, 0x2644005C),      # addiu a0, s2, x: "Play", its number
        (0x80033A30, 0x2644001C), (0x80033A58, 0x26440046), (0x80033A6C, 0x26440043),      # "Good", its number: one digit, two digits
        (0x80033AB4, 0x26240073), (0x80033AF8, 0x26240072)]                                # the number of "Bad", likewise
SHORT = [(0x80079208, 'Card 1'), (0x80079210, 'Card 2'), (0x80079218, 'Play'), (0x80079220, 'Good'), (0x80079224, 'Bad'), (0x80079228, 'Empty'),
         (0x80079168, 'Move'), (0x80079170, 'Options'), (0x80079174, 'Save'), (0x8007917C, 'R1:scroll'), (0x80079180, 'Yes'), (0x80079188, 'No'), (0x80079190, 'Continue'), (0x800791A8, 'Yes'), (0x800791B0, 'No'),
         (0x8007932C, 'Delх'), (0x80079334, 'Endф'), (0x800793CC, 'Mikimoto'), (0x800793D4, 'Tanaka'),
         (0x800793DC, 'Toshio'), (0x800793E4, 'Haruko')]
ROWS = ['ABCDEFGHIJKLM  ', 'NOPQRSTUVWXYZ  ', 'abcdefghijklm  ', 'nopqrstuvwxyz  ', "0123456789     ", ' ' * 15]

DRAW_ASM = '''
  addiu $sp, $sp, -0x40
  sw    $ra, 0x3C($sp)
  sw    $s7, 0x38($sp)
  sw    $s6, 0x34($sp)
  sw    $s5, 0x30($sp)
  sw    $s4, 0x2C($sp)
  sw    $s3, 0x28($sp)
  sw    $s2, 0x24($sp)
  sw    $s1, 0x20($sp)
  sw    $s0, 0x1C($sp)
  move  $s1, $a0
  move  $s6, $a0
  move  $s3, $a1
  move  $s0, $a2
  andi  $s4, $a3, 0xFF
  lui   $s5, {hi}
  ori   $s5, $s5, {lo}
  move  $s2, $zero
loop:
  lbu   $t0, 0($s0)
  nop
  beqz  $t0, end
  sltiu $t2, $t0, 0x80
  lbu   $t1, 1($s0)
  bnez  $t2, small
  sll   $a2, $t0, 8
  addu  $a2, $a2, $t1
  addiu $s0, $s0, 2
  jal   {glyph}
  move  $t9, $s4
  b     loop
  nop
small:
  addiu $t2, $zero, 0x63      # c
  beq   $t0, $t2, colour
  addiu $t2, $zero, 0x6E      # n
  beq   $t0, $t2, name
  addiu $t2, $zero, 0x73      # s
  beq   $t0, $t2, step
  addiu $t2, $zero, 0x72      # r
  beq   $t0, $t2, line
  addu  $t3, $t0, $s5
  lbu   $t4, 8($t3)
  lbu   $s7, 0x88($t3)
  addiu $s0, $s0, 1
letter:
  beqz  $t4, loop
  addiu $t5, $zero, 0x20
  beq   $t4, $t5, space
  sll   $t5, $t4, 1
  addu  $t5, $t5, $s5
  lhu   $a2, 0x188($t5)
  jal   {glyph}
  move  $t9, $zero
  b     second
  nop
space:
  addiu $s1, $s1, {space}
second:
  move  $t4, $s7
  b     letter
  move  $s7, $zero
colour:
  addiu $t1, $t1, -0x28
  sb    $t1, 0x1A0($gp)
  b     loop
  addiu $s0, $s0, 2
name:
  addiu $t1, $t1, -0x30
  sll   $t1, $t1, 2
  lui   $t2, 0x8007
  addu  $t1, $t1, $t2
  addiu $s2, $s0, 2
  lw    $s0, -0x4FD0($t1)
  b     loop
  nop
step:
  addiu $t2, $zero, 0x38
  bne   $t1, $t2, wide
  addiu $s0, $s0, 2
  b     loop
  addiu $s1, $s1, 8
wide:
  b     loop
  addiu $s1, $s1, 16
line:
  move  $s1, $s6
  sltiu $t0, $s6, 64
  bnez  $t0, near
  addiu $s3, $s3, 16
  addiu $s3, $s3, 2           # the character profiles have room for the tails of g and y
near:
  b     loop
  addiu $s0, $s0, 2
end:
  beqz  $s2, done
  nop
  move  $s0, $s2
  b     loop
  move  $s2, $zero
done:
  jal   0x800492B4
  move  $a0, $zero
  lui   $t0, 0x8008
  sh    $s1, -0x69F0($t0)
  sh    $s3, -0x69EE($t0)
  lw    $ra, 0x3C($sp)
  lw    $s7, 0x38($sp)
  lw    $s6, 0x34($sp)
  lw    $s5, 0x30($sp)
  lw    $s4, 0x2C($sp)
  lw    $s3, 0x28($sp)
  lw    $s2, 0x24($sp)
  lw    $s1, 0x20($sp)
  lw    $s0, 0x1C($sp)
  jr    $ra
  addiu $sp, $sp, 0x40
glyph:
  sw    $ra, 0x10($sp)
  sw    $t9, 0x14($sp)
  sw    $a2, 0x18($sp)
  jal   0x800492B4
  move  $a0, $zero
  lw    $a2, 0x18($sp)
  move  $a0, $s1
  jal   0x800380EC
  move  $a1, $s3
  lw    $t9, 0x14($sp)
  lw    $ra, 0x10($sp)
  bnez  $t9, fixed
  nop
  lbu   $t9, 0x19E($gp)
  nop
  addiu $t9, $t9, 1
fixed:
  jr    $ra
  addu  $s1, $s1, $t9
'''

CHECK_ASM = '''
  andi  $a3, $a3, 0xFFFF
  sll   $t0, $a3, 3
  lui   $t9, {hi}
  ori   $t9, $t9, {lo}
  addu  $t9, $t9, $t0
  lw    $t0, 0($t9)
  sll   $t1, $a1, 2
  lui   $t2, 0x8007
  addu  $t1, $t1, $t2
  lw    $t1, -0x4FD0($t1)
word:
  lbu   $t3, 0($t0)
  nop
  beqz  $t3, no
  move  $t4, $t1
char:
  lbu   $t5, 0($t4)
  lbu   $t6, 1($t4)
  beqz  $t5, typed
  sltiu $t7, $t5, 0x80        # already replaced by a full name
  bnez  $t7, no
  addiu $t4, $t4, 2
  addiu $t7, $zero, 0x82
  bne   $t5, $t7, char        # spaces
  sltiu $t7, $t6, 0x81
  bnez  $t7, upper
  nop
  addiu $t6, $t6, -0x21
upper:
  addiu $t6, $t6, -0x1F
  lbu   $t3, 0($t0)
  nop
  bne   $t3, $t6, skip
  nop
  b     char
  addiu $t0, $t0, 1
typed:
  lbu   $t3, 0($t0)
  nop
  beqz  $t3, yes
  nop
skip:
  lbu   $t3, 0($t0)
  addiu $t0, $t0, 1
  bnez  $t3, skip
  nop
  b     word
  nop
yes:
  addiu $sp, $sp, -0x20
  sw    $ra, 0x18($sp)
  sw    $a2, 0x14($sp)
  move  $a0, $a1
  jal   0x8003A744            # copy the full name
  lw    $a1, 4($t9)
  lw    $a0, 0x14($sp)
  lw    $ra, 0x18($sp)
  addiu $sp, $sp, 0x20
no:
  jr    $ra
  andi  $v0, $a0, 0xFFFF
'''

TOK = re.compile(r'\{(\w\w)\}|(\|)|([\u0370-\u04FF])|([^{|\u0370-\u04FF]+)')


def encode(codec, s):
    out = b''
    for m in TOK.finditer(s):
        if m[1]: out += m[1].encode()
        elif m[2]: out += b'rr'
        elif m[3]: out += m[3].encode('cp932')      # button pictures sit at Cyrillic codes
        else: out += codec.encode([('t', m[4])])
    return out


def wide(s):
    return b''.join((b'\x81\x40' if c == ' ' else chr(ord(c) + 0xFEE0).encode('cp932')) for c in s)


def refs(exe, target):
    """[(address of lui, address of addiu)] of code that builds this address."""
    n = (len(exe) - 0x800) // 4
    w = struct.unpack_from('<%dI' % n, exe, 0x800)
    hi, lo, found = (target + 0x8000) >> 16, target & 0xFFFF, []
    for i, x in enumerate(w):
        if x >> 26 == 9 and x & 0xFFFF == lo:
            r = x >> 21 & 31
            for j in range(i - 1, max(-1, i - 9), -1):
                if w[j] >> 26 == 15 and w[j] >> 16 & 31 == r:
                    if w[j] & 0xFFFF == hi: found.append((0x80010000 + 4 * j, 0x80010000 + 4 * i))
                    break
    return found


def patch(exe, codec, tab, space, tsv, width):
    """[(address, bytes)] for the EXE. tab: address of the tables that hook.py put into the EXE."""
    out, off = [], lambda a: a - 0x80010000 + 0x800
    # menu text drawer
    fmt = dict(hi=tab >> 16, lo=tab & 0xFFFF, space=space)
    n = DRAW_ASM.split('glyph:')[0]
    n = sum(1 for l in n.split('\n') if l.split('#')[0].strip() and not l.strip().endswith(':'))
    code = assemble(DRAW_ASM.format(glyph=hex(DRAW + 4 * n), **fmt), DRAW)
    assert DRAW + len(code) <= DRAW_END
    out.append((DRAW, code))
    # the killer's name
    size = len(assemble(CHECK_ASM.format(hi=0, lo=0), CHECK))
    at, table, data = CHECK + size + 8 * len(SUSPECTS), b'', b''
    for words, name in SUSPECTS:
        assert all(len(x) <= 6 for x in words.split())
        full = encode(codec, name); assert len(full) <= NAME_MAX, name
        table += struct.pack('<I', at + len(data)); data += b''.join(x.encode() + b'\0' for x in words.split()) + b'\0'
        table += struct.pack('<I', at + len(data)); data += full + b'\0'
    blob = assemble(CHECK_ASM.format(hi=CHECK + size >> 16, lo=CHECK + size & 0xFFFF), CHECK) + table + data
    assert CHECK + len(blob) <= CHECK_END, 'answers too long'
    out.append((CHECK, blob))
    # grids: only the first list is used for the killer, the other one runs up to FFFF
    be = lambda i: GRID + struct.unpack_from('>I', exe, off(GRID) + 4 * i)[0]
    cells = wide(''.join(ROWS)) + b'\xFF\xFF'
    assert len(''.join(ROWS)) == 90
    out += [(be(11), cells), (be(0), cells), (be(10), b'\0\0')]      # list 10: characters that get a heading mark
    # strings
    pool, words = POOL, [(0x80010000 + int(a, 16), en) for a, en in (l.rstrip('\n').split('\t') for l in open(tsv, encoding='utf-8'))]
    for a, en in words + SHORT:
        old = exe[off(a):exe.index(b'\0', off(a))]
        end = off(a) + len(old)
        while exe[end] == 0 and end % 4: end += 1
        room = max(end, off(a) + len(old) + 1) - off(a)
        new = encode(codec, en) + b'\0'
        ink = lambda s: max(sum(width.get(c, space - 1) + 1 for c in re.sub(r'\{..\}', '    ', l)) for l in s.split('|'))
        if ink(en) > 300: print('WIDE MENU TEXT %x: %d px' % (a, ink(en)))
        if len(new) > room:
            r = refs(exe, a)
            assert r, 'no room and nothing points to %x' % a
            for lui, addiu in r:
                out += [(lui, struct.pack('<H', (pool + 0x8000) >> 16)), (addiu, struct.pack('<H', pool & 0xFFFF))]
            a, pool = pool, pool + len(new)
            assert pool <= POOL_END, 'no more room for menu text'
        else: new += bytes(room - len(new))
        out.append((a, new))
    out += [(a, struct.pack('<I', x)) for a, x in BOOK]
    print('menu text: %d strings, %d of %d spare bytes used' % (len(words), pool - POOL, POOL_END - POOL))
    return out
