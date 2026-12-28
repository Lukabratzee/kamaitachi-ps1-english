#!/usr/bin/env python3
"""Release patch for any PS1 game: xdelta3 from the original dump to our build.

  python3 common/psx/make_patch.py ORIGINAL.bin BUILT.bin OUT.xdelta

Takes two or three minutes for a full disc. Makes the patch, applies it again, checks that the result is the build byte for byte, and prints the checksums for the release notes.
The patch holds no local file names and uses no secondary compression, so every xdelta3 program can read it. Never commit it: attach it
to a GitHub release. (PS3 games are patched per file instead: bokunatsu3-translation/tools/build_release_patch.py.)"""
import hashlib, os, shutil, subprocess, sys, tempfile, zlib


def sums(path):
    crc, md5 = 0, hashlib.md5()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): crc = zlib.crc32(b, crc); md5.update(b)
    return '%d bytes, CRC32 %08x, MD5 %s' % (os.path.getsize(path), crc, md5.hexdigest())


def main(old, new, out):
    x = shutil.which('xdelta3')
    if not x: raise SystemExit('xdelta3 not found (Mac: brew install xdelta; Windows: github.com/jmacd/xdelta-gpl/releases, on PATH)')
    window = 1 << 26
    while window < os.path.getsize(old): window <<= 1          # the whole disc as source: files may have moved far
    subprocess.run([x, '-e', '-9', '-f', '-A', '-S', 'none', '-B', str(window), '-s', old, new, out], check=True)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(out))) as tmp:
        back = os.path.join(tmp, 'back.bin')
        subprocess.run([x, '-d', '-B', str(window), '-s', old, out, back], check=True)
        want, got = sums(new), sums(back)
    if want != got: os.remove(out); raise SystemExit('the patch does not reproduce the build: deleted')
    print('patch verified: %s (%d bytes)\noriginal: %s\npatched:  %s' % (out, os.path.getsize(out), sums(old), want))
    print('apply: xdelta3 -d -s ORIGINAL.bin %s PATCHED.bin' % os.path.basename(out))


if __name__ == '__main__':
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    main(*sys.argv[1:])
