#!/usr/bin/env python3
"""Play a PS1 game in the real DuckStation on Windows from a script, and take its own screenshots.

  duckstation_win.py DUCKSTATION.exe GAME.cue OUTDIR STEP...
  STEP = seconds (2, 0.5) | o x tri sq start select up down left right l1 r1 | shot:NAME | repeat:N:STEP,STEP,...

Use a separate copy of DuckStation with a file portable.txt in its folder, so that its settings and memory cards are its own. The keys
are the ones DuckStation sets up by default. They are posted to DuckStation's window only: it needs no focus, and nobody's typing is disturbed.
From SSH there is no desktop to draw on; run it as a scheduled task of the logged-in user:
  schtasks /Create /TN duck /TR "python duckstation_win.py ..." /SC ONCE /ST 00:00 /IT /F  &  schtasks /Run /TN duck
"""
import ctypes, glob, os, shutil, subprocess, sys, time
from ctypes import wintypes as T

KEYS = dict(o=0x4C, x=0x4B, tri=0x49, sq=0x4A, start=0x0D, select=0x08, up=0x26, down=0x28, left=0x25, right=0x27, l1=0x51, r1=0x45, f10=0x79)
U = ctypes.WinDLL('user32'); PROC = ctypes.WINFUNCTYPE(T.BOOL, T.HWND, T.LPARAM)
U.PostMessageW.argtypes = (T.HWND, T.UINT, T.WPARAM, T.LPARAM)


def windows(pid):
    """All windows of the process, children included: [(handle, class, title, width, height)]"""
    out = []
    def seen(h, _):
        p = T.DWORD(); U.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and U.IsWindowVisible(h):
            c, t, r = ctypes.create_unicode_buffer(99), ctypes.create_unicode_buffer(199), T.RECT()
            U.GetClassNameW(h, c, 99); U.GetWindowTextW(h, t, 199); U.GetClientRect(h, ctypes.byref(r)); out.append((h, c.value, t.value, r.right, r.bottom))
            U.EnumChildWindows(h, cb, 0)
        return True
    cb = PROC(seen); U.EnumWindows(cb, 0); return list(dict.fromkeys(out))


def main(exe, cue, out, *steps):
    os.makedirs(out, exist_ok=True); shots = os.path.join(os.path.dirname(exe), 'screenshots'); log = open(os.path.join(out, 'log.txt'), 'w')
    def say(*a): print(*a, file=log, flush=True)
    p = subprocess.Popen([exe, cue], cwd=os.path.dirname(exe)); t0 = time.time()
    while not [w for w in windows(p.pid) if w[3] > 300] and time.time() - t0 < 30: time.sleep(.5)
    time.sleep(2); wins = windows(p.pid); say('windows', wins)
    if len(sys.argv) > 1 and os.environ.get('DUCK_WINDOWS'): p.kill(); return
    def key(name, hold=.08):
        vk = KEYS[name]; scan = U.MapVirtualKeyW(vk, 0) << 16 | (1 << 24 if 0x25 <= vk <= 0x28 else 0)
        for h, *_ in windows(p.pid): U.PostMessageW(h, 0x100, vk, 1 | scan)
        time.sleep(hold)
        for h, *_ in windows(p.pid): U.PostMessageW(h, 0x101, vk, 0xC0000001 | scan)
    def shot(name):
        old = set(glob.glob(shots + '/**/*.png', recursive=True)); key('f10')
        for _ in range(40):
            time.sleep(.1); new = set(glob.glob(shots + '/**/*.png', recursive=True)) - old
            if new: time.sleep(.4); shutil.move(new.pop(), os.path.join(out, name + '.png')); say('%.1f s' % (time.time() - t0), name); return
        say('NO SCREENSHOT', name)
    def run(steps):
        for s in steps:
            if p.poll() is not None: say('DUCKSTATION CLOSED, code', p.returncode); return False
            if s in KEYS: key(s); time.sleep(.12)
            elif s.startswith('shot:'): run.n += 1; shot(s[5:].replace('#', '%03d' % run.n))
            elif s.startswith('repeat:'):
                _, n, body = s.split(':', 2)
                for _ in range(int(n)):
                    if run(body.split(',')) is False: return False
            else: time.sleep(float(s))
    run.n = 0
    say('still running' if run(steps) is None and p.poll() is None else 'ENDED EARLY'); p.kill(); say('done')


if __name__ == '__main__': main(*sys.argv[1:])
