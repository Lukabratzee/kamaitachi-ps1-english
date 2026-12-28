#!/usr/bin/env python3
"""Run a PS1 game with no window: a small libretro front end for test automation.

Buttons, screenshots, save states and RAM are function calls, so nothing depends on window focus, macOS
Accessibility permission or a logged-in Windows desktop (all of which defeated key injection before).
Runs far faster than real time. Needs a libretro core (SwanStation = DuckStation's engine) and a BIOS folder.

  from psx_headless import PSX
  g = PSX(core, 'game.cue', system_dir); g.run(600); g.press('start'); g.shot('a.png'); g.ram[0x80100000 & 0x1fffff]

Command line:  psx_headless.py CORE CUE SYSTEM_DIR STEP...
  STEP = N (run N frames) | start, o, x, tri, sq, up, down, left, right, select, l1, r1 (tap)
       | shot:FILE.png | save:FILE | load:FILE | ram:FILE
"""
import ctypes as C, os, struct, sys, zlib

PAD = dict(x=0, sq=1, select=2, start=3, up=4, down=5, left=6, right=7, o=8, tri=9, l1=10, r1=11, l2=12, r2=13)


class GameInfo(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p), ('size', C.c_size_t), ('meta', C.c_char_p)]


class Var(C.Structure):
    _fields_ = [('key', C.c_char_p), ('value', C.c_char_p)]


ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
AUDIO = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
BATCH = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL = C.CFUNCTYPE(None)
STATE = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)


def png(path, w, h, rgb):
    raw = b''.join(b'\0' + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 1)) + chunk(b'IEND', b''))


class PSX:
    def __init__(self, core, cue, system_dir, options=None):
        self.held, self.frame, self.fmt, self.frames, self.want, self._ram = set(), None, 0, 0, True, None
        self.sys = os.path.abspath(system_dir).encode()
        self.opts = {k.encode(): v.encode() for k, v in (options or {}).items()}
        self.lib = L = C.CDLL(os.path.abspath(core))
        self.cb = [ENV(self._env), VIDEO(self._video), AUDIO(lambda l, r: None), BATCH(lambda d, n: n),
                   POLL(lambda: None), STATE(self._input)]
        for name, cb in zip(('environment', 'video_refresh', 'audio_sample', 'audio_sample_batch', 'input_poll',
                             'input_state'), self.cb):
            getattr(L, 'retro_set_' + name)(cb)
        L.retro_init()
        L.retro_load_game.restype = C.c_bool
        self.path = os.path.abspath(cue).encode()
        if not L.retro_load_game(C.byref(GameInfo(self.path, None, 0, None))):
            raise SystemExit('core refused the game (BIOS missing from %s?)' % system_dir)
        L.retro_set_controller_port_device(0, 1)
        L.retro_get_memory_data.restype = C.c_void_p; L.retro_get_memory_size.restype = C.c_size_t
        L.retro_serialize_size.restype = C.c_size_t
        L.retro_serialize.restype = L.retro_unserialize.restype = C.c_bool
        L.retro_serialize.argtypes = L.retro_unserialize.argtypes = [C.c_void_p, C.c_size_t]

    def _env(self, cmd, data):
        cmd &= 0xFFFF
        if cmd in (9, 31, 30):   # system / save / core assets directory
            C.cast(data, C.POINTER(C.c_char_p))[0] = self.sys; return True
        if cmd == 10:            # pixel format: 0 = 0RGB1555, 1 = XRGB8888, 2 = RGB565
            self.fmt = C.cast(data, C.POINTER(C.c_int))[0]; return True
        if cmd == 15:            # core option value
            v = C.cast(data, C.POINTER(Var))[0]
            if v.key in self.opts:
                C.cast(data, C.POINTER(Var))[0].value = self.opts[v.key]; return True
            if os.environ.get('PSX_SHOW_OPTIONS'): print('option', v.key)
            return False
        if cmd == 17:            # options changed?
            C.cast(data, C.POINTER(C.c_bool))[0] = False; return True
        if cmd == 3:             # can dupe frames
            C.cast(data, C.POINTER(C.c_bool))[0] = True; return True
        return False

    def _video(self, data, w, h, pitch):
        if self.want and data and data != C.c_void_p(-1).value and w and h:   # copying every frame is slow
            self.frame = (w, h, pitch, C.string_at(data, pitch * h))

    def _input(self, port, device, index, ident):
        if port or (device & 0xFF) != 1: return 0
        if ident == 256: return sum(1 << b for b in self.held)
        return int(ident in self.held)

    def run(self, n=1):
        for i in range(n):
            self.want = i >= n - 2       # the last two: a core may skip a repeated frame
            self.lib.retro_run()
        self.frames += n

    def press(self, *names, hold=6, after=10):
        self.held = {PAD[n] for n in names}; self.run(hold); self.held = set(); self.run(after)

    def rgb(self):
        w, h, pitch, d = self.frame; out = bytearray(w * h * 3)
        for y in range(h):
            row = d[y * pitch:y * pitch + w * (4 if self.fmt == 1 else 2)]; o = y * w * 3
            if self.fmt == 1:
                out[o:o + w * 3:3], out[o + 1:o + w * 3:3], out[o + 2:o + w * 3:3] = row[2::4], row[1::4], row[0::4]
            else:
                px = struct.unpack('<%dH' % w, row)
                r, g = (11, 5) if self.fmt == 2 else (10, 5)
                out[o:o + w * 3:3] = bytes((p >> r & 31) * 255 // 31 for p in px)
                out[o + 1:o + w * 3:3] = bytes((p >> g & 63) * 255 // 63 if self.fmt == 2 else (p >> g & 31) * 255 // 31 for p in px)
                out[o + 2:o + w * 3:3] = bytes((p & 31) * 255 // 31 for p in px)
        return w, h, bytes(out)

    def shot(self, path): png(path, *self.rgb())

    @property
    def ram(self):
        """Live 2 MB main RAM as a writable ctypes array (index = address & 0x1FFFFF)."""
        if self._ram is not None: return self._ram
        p, n = self.lib.retro_get_memory_data(2), self.lib.retro_get_memory_size(2)
        self._ram = (C.c_ubyte * n).from_address(p); return self._ram

    def save(self, path):
        n = self.lib.retro_serialize_size(); b = C.create_string_buffer(n)
        if not self.lib.retro_serialize(b, n): raise RuntimeError('save state failed')
        open(path, 'wb').write(b.raw)

    def load(self, path):
        d = open(path, 'rb').read()
        if not self.lib.retro_unserialize(d, len(d)): raise RuntimeError('load state failed')


if __name__ == '__main__':
    g = PSX(*sys.argv[1:4])
    for s in sys.argv[4:]:
        k, _, a = s.partition(':')
        if s.isdigit(): g.run(int(s))
        elif k in PAD: g.press(k)
        elif k == 'shot': g.shot(a)
        elif k == 'save': g.save(a)
        elif k == 'load': g.load(a)
        elif k == 'ram': open(a, 'wb').write(bytes(g.ram))
        else: raise SystemExit('unknown step ' + s)
    print('frames run:', g.frames, 'last frame', g.frame and g.frame[:2])
