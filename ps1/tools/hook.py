"""One-byte English for the game's text routine (0x80039288 in SLPS_017.94).

The routine reads a byte: < 0x78 goes through a jump table of control codes (only 18 of them do anything), the rest
reaches the glyph path at 0x8003A270, which reads a 2-byte Shift-JIS code. Every other loop that skips over text already
treats a byte < 0x80 as one character. So the unused byte values become English letters and common letter pairs, and the
glyph path jumps to new code (in an unreferenced function at 0x80030828) that:
  * turns the byte into a character (a pair is drawn as two characters, one per step, like the original's pacing),
  * at a space, measures the next word and starts a new line if it does not fit,
  * hands the character's Shift-JIS code back to the original drawing code.
"""
import struct
from mipsasm import assemble

SITE, CODE, CODE_END = 0x8003A29C, 0x80030828, 0x80030E94   # last 32 bytes: default names (build.py)
RIGHT = 306            # last usable x
LINE_H = 0x16
CONTROL = set(b'\0 @CLPRcghknoprsvw')
RESERVED = CONTROL | {0x15, 0x46}    # 15: the "end of choice list" opcode is searched for bytewise; 46: resync scan
FREE = [b for b in range(1, 0x80) if b not in RESERVED]

ASM = '''
  lbu   $a0, 0($v0)
  nop                   # a loaded value is not ready for the next instruction on a real R3000
  sltiu $t0, $a0, 0x80
  bnez  $t0, eng
  nop
  j     0x8003A2A4
  lbu   $a1, 1($v0)
eng:
  lui   $t9, {hi}
  ori   $t9, $t9, {lo}
  sll   $t1, $a3, 2
  addu  $t1, $t1, $t9
  lw    $t2, 0($t1)
  addu  $t3, $a0, $t9
  lbu   $t5, 0x88($t3)
  beq   $t2, $v0, second
  lbu   $t4, 8($t3)
  beqz  $t5, advance
  move  $t6, $zero
  sw    $v0, 0($t1)
  b     got
  move  $t6, $t5
second:
  move  $t4, $t5
  move  $t6, $zero
advance:
  sw    $zero, 0($t1)
  addiu $v0, $v0, 1
  sw    $v0, 0($v1)
got:
  addiu $t0, $zero, 0x20
  sll   $t7, $a3, 1
  addu  $t8, $t7, $s2
  lhu   $a1, 0($t8)
  addu  $a0, $t7, $s3
  lhu   $a0, 0($a0)
  bne   $t4, $t0, draw
  nop
  beq   $a1, $a0, spdone
  addiu $t2, $a1, {space}
  beqz  $t6, scan
  move  $t3, $v0
  addiu $t3, $v0, 1
  beq   $t6, $t0, place
  addu  $t5, $t6, $t9
  lbu   $t5, 0x108($t5)
  nop
  addu  $t2, $t2, $t5
scan:
  lbu   $t4, 0($t3)
  addiu $t3, $t3, 1
  sltiu $t5, $t4, 0x80
  beqz  $t5, place
  addu  $t5, $t4, $t9
  lbu   $t6, 8($t5)
  lbu   $t4, 0x88($t5)
  beqz  $t6, control
  lbu   $a2, -1($t3)
  beq   $t6, $t0, place
  addu  $t5, $t6, $t9
  lbu   $t5, 0x108($t5)
  nop
  beqz  $t4, scan
  addu  $t2, $t2, $t5
  beq   $t4, $t0, place
  addu  $t5, $t4, $t9
  lbu   $t5, 0x108($t5)
  b     scan
  addu  $t2, $t2, $t5
control:
  addiu $t5, $zero, 0x6F
  beq   $a2, $t5, scan
  addiu $t5, $zero, 0x6E
  bne   $a2, $t5, place
  lbu   $t5, 0($t3)
  addiu $t3, $t3, 1
  addiu $t5, $t5, -0x30
  andi  $t5, $t5, 7
  sll   $t5, $t5, 2
  lui   $t4, 0x8007
  addu  $t5, $t5, $t4
  lw    $t5, -0x4FD0($t5)
  nop
name:
  lbu   $t4, 0($t5)
  addiu $t5, $t5, 1
  beqz  $t4, named
  sltiu $a2, $t4, 0x80
  bnez  $a2, name             # a full name in one-byte letters: about as wide as this
  addiu $t2, $t2, 8
  addiu $t5, $t5, 1
  addiu $t2, $t2, -8
  addiu $t4, $t4, -0x82
  beqz  $t4, name
  addiu $t2, $t2, 10
  b     name
  addiu $t2, $t2, 7
named:
  sltiu $a2, $t2, 294         # the game itself breaks a line before a two-byte letter at x >= 288
  bnez  $a2, scan
  nop
  addiu $t2, $t2, 32
place:
  sltiu $t5, $t2, {right}
  beqz  $t5, newline
  addiu $a1, $a1, {space}
  b     spdone
  sh    $a1, 0($t8)
newline:
  sh    $a0, 0($t8)
  addu  $t5, $t7, $s4
  lhu   $t4, 0($t5)
  nop
  addiu $t4, $t4, {line}
  sh    $t4, 0($t5)
spdone:
  j     0x8003A488
  addiu $s0, $zero, 1
draw:
  lui   $t5, 0x8008           # Japanese quotes switch off 'r' and 'P' until they close; English never closes them
  addu  $t5, $t5, $a3
  sb    $zero, -0x6A30($t5)
  sb    $zero, -0x6B10($t5)
  sll   $t5, $t4, 1
  addu  $t5, $t5, $t9
  j     0x8003A42C
  lhu   $a2, 0x188($t5)
'''


def patch(codec, info, space):
    """Return (address of the tables, [(address, bytes)]) for the EXE. codec: {byte: 'x' or 'xy'}; info: {char: (Shift-JIS code, width)}."""
    asm = lambda tab: assemble(
        ASM.format(hi=tab >> 16, lo=tab & 0xFFFF, space=space, right=RIGHT + 1, line=LINE_H), CODE)
    tab = (CODE + len(asm(CODE)) + 3) & ~3
    code = asm(tab)
    first, second, width, sj = bytearray(128), bytearray(128), bytearray(128), [0] * 128
    alias = {'“': 1, '”': 2, 'ø': 3}                     # internal character numbers must be < 0x80
    num = lambda c: alias.get(c, ord(c))
    for b, s in codec.items():
        assert b in FREE
        first[b] = num(s[0])
        if len(s) == 2: second[b] = num(s[1])
    for c, (code_, w) in info.items():
        width[num(c)] = w + 1; sj[num(c)] = code_
    table = bytes(8) + bytes(first) + bytes(second) + bytes(width) + struct.pack('<128H', *sj)
    blob = code + bytes(tab - CODE - len(code)) + table
    assert CODE + len(blob) <= CODE_END - 32, 'hook too big'
    jump = assemble('j %#x\nnop' % CODE, SITE)
    return tab, [(CODE, blob), (SITE, jump)]
