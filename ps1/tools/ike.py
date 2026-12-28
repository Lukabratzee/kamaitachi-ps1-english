#!/usr/bin/env python3
"""Decompress the game's "ike" blocks (magic 9D 89 69 6B 65, mode byte, 5 unknown bytes, u16 LE size).

The decompressor is the game's own routine at 0x800356C8 in SLPS_017.94 (a leaf function:
a0 = source, a1 = destination; flag bits come from 16-bit LE words, LSB first, 1 = literal byte).
Rather than re-implement its variable-length codes, this runs that routine in Unicorn, so the result is
exact by construction. Needs: pip install unicorn  (in kamaitachi-ps1/.venv).

Usage: ike.py SLPS_017.94 IN OUT     (IN = one compressed block, OUT = decompressed bytes)
"""
import struct, sys
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import UC_MIPS_REG_V0, UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_RA, UC_MIPS_REG_SP

MAGIC = bytes.fromhex('9d89696b65')
FUNC = 0x800356C8
EXE_BASE = 0x80010000
SRC, DST, RET = 0x80100000, 0x80140000, 0x801F0000


def phys(a):
    return a & 0x1FFFFFFF


def size(blk):
    return int.from_bytes(blk[11:13], 'little')


class Ike:
    def __init__(self, exe_path):
        exe = open(exe_path, 'rb').read()
        self.code = exe[0x800:]
        self.mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN)
        # Unicorn translates KSEG0 (0x80xxxxxx) for the CPU, but mem_read/mem_write take physical addresses.
        self.mu.mem_map(0, 0x200000)
        self.mu.mem_write(phys(EXE_BASE), self.code)

    def decompress(self, blk):
        assert blk[:5] == MAGIC, 'not an ike block'
        n = size(blk)
        mu = self.mu
        mu.mem_write(phys(SRC), bytes(blk))
        mu.mem_write(phys(DST), b'\0' * (n + 16))
        mu.reg_write(UC_MIPS_REG_A0, SRC)
        mu.reg_write(UC_MIPS_REG_A1, DST)
        mu.reg_write(UC_MIPS_REG_RA, RET)
        mu.reg_write(UC_MIPS_REG_SP, 0x801FF000)
        mu.emu_start(FUNC, RET, count=50_000_000)
        assert mu.reg_read(UC_MIPS_REG_V0) == n, 'the routine returns the size it wrote; the header disagrees'
        return bytes(mu.mem_read(phys(DST), n))


if __name__ == '__main__':
    ike = Ike(sys.argv[1])
    out = ike.decompress(open(sys.argv[2], 'rb').read())
    open(sys.argv[3], 'wb').write(out)
    print(len(out), 'bytes')
