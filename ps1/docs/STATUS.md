# Kamaitachi no Yoru Tokubetsu Hen (PS1, SLPS-01794): status

Updated 21 Dec 2026. Work so far was done on the Mac; **the in-game testing continues on the Windows GPU PC (192.168.1.6)**.
Read [WRITEUP.md](WRITEUP.md) first: it has the disc layout, the script format and how the tools work.

## Where we are
- **Done**
  - Script found (`SCE.PAC`), all 42 parts readable, including the 11 compressed ones (`tools/ike.py` runs the game's own
    decompressor in Unicorn).
  - 14,050 lines extracted; 89.1% of the Japanese matched to ButThouMust's SFC English (`translation/script.tsv`).
  - Disc rebuild: `SCE.PAC` stored uncompressed, appended at the end of the image and repointed. A no-change build
    round-trips.
  - **Boot test passed (Mac, DuckStation):** the rebuilt ID-test disc plays the intro movies and the title. Its attract
    demo draws our line IDs (`P33R000S0`, ...), so the game loads the relocated, uncompressed `SCE.PAC`.
- **Not tested yet:** starting a new game and reaching a part that was compressed on the original disc (for example
  parts 1, 2, 7). On the Mac, pad input couldn't be automated: Claude Code lacks macOS Accessibility permission, so key
  events are dropped.
- **Blocking a release:** English only fits once the game can draw **one byte per letter** (see "Next steps" 2).
  Full-width English (2 bytes per letter) pushes five parts past their 64 KiB limit, and `build.py en` stops with an
  error.

## What you need on the PC
| what | where |
|---|---|
| Code, docs, English script | clone the fork: `git clone https://github.com/Lukabratzee/kamaitachi-ps1-english` (PS1 work is in `ps1/`, the SFC English it uses is `script/script dump.txt`). The workbench repo has the same files on branch `kamaitachi` (local commit on the Mac, not pushed). |
| Disc dump (never commit) | NAS share `ROMS`: `GameBackups\Games\PS1\PSX_ISO_JP\Sound Novel Evolution 2 - Kamaitachi no Yoru Tokubetsu Hen (Japan).zip` (CRC32 of the .bin: `0ca59b07`) |
| Python | 3.12 is installed on the PC; add `pip install unicorn` |
| Emulator | DuckStation (install if missing). Drive it with the PlayStation Visual Lab helpers: `C:\Users\Luke\Documents\playstation-visual-lab\tools\emulator-capture\` (`win.ps1`: `Get-Wins`, `Focus-Win`, `Send-Key`, `Snap-Win`), run from a Claude Code session on the PC desktop, as for Boku 3. |

## Resume
```bat
cd /d C:\Users\Luke\Documents
git clone https://github.com/Lukabratzee/kamaitachi-ps1-english
cd kamaitachi-ps1-english\ps1
mkdir disc
rem copy the .zip from the NAS into disc\ and unzip it there
python -m venv .venv && .venv\Scripts\pip install unicorn
.venv\Scripts\python tools\iso_extract.py "disc\Sound Novel Evolution 2 - Kamaitachi no Yoru Tokubetsu Hen (Japan).bin" extract
.venv\Scripts\python tools\sce.py extract\SCE.PAC extract\SLPS_017.94 work\sce_ja.tsv
.venv\Scripts\python tools\build.py "disc\Sound Novel Evolution 2 - Kamaitachi no Yoru Tokubetsu Hen (Japan).bin" build\kmt_test.bin test
```
Then write `build\kmt_test.cue`:
```
FILE "kmt_test.bin" BINARY
  TRACK 01 MODE2/2352
    INDEX 01 00:00:00
```
(`work\` and `build\` must exist: `mkdir work build`.)

## Driving the game (what we learned on the Mac)
- Boot: intro movies (Chunsoft logo, prologue footage) last ~60 s and don't seem to skip with Start; fast-forward or
  wait. Then the title: はじめる (start) / 説明 (instructions) / 特報！ (news). Left idle on the title, it goes into the
  attract demo after ~30 s, which is where the IDs were seen.
- **Which button confirms on the title is still unknown** (no input got through on the Mac). Try ○ first, then ×, then
  Start.
- New game probably asks for names (name entry for n1/n2) and a memory card. Save a state as soon as you reach the
  first line of the story.
- Default DuckStation keyboard pad on the Mac: Start = Enter, ○ = L, × = K, △ = I, □ = J, arrows. Check the PC's bindings.

## Next steps, in order
1. **Finish the boot test on the PC.** Start a new game on `kmt_test.bin`, play until text shows, and note the IDs on
   screen. Confirm that a part that was compressed on the disc (1, 2, 7, 9, 10, 23, 24, 27–30) also shows IDs. Note how
   many full-width characters fit on a line and how lines wrap.
2. **1-byte English (the main job).** Find the text routine in `SLPS_017.94` (or a BIN.PAC overlay): it reads a byte,
   treats `0x81–0x9F`/`0xE0–0xFC` as a Shift-JIS lead byte and anything else as a control code (rp, pg, n1, @, o, L, P,
   k). Plan: move the control codes behind an escape byte (or into an unused range) and make printable ASCII draw from
   a narrow Latin font, ideally variable width, with word wrap. Method: in DuckStation's debugger, set a read breakpoint
   on a known line in RAM while it prints, or search the disassembly (`work/exe.asm` from capstone) for compares against
   `'r'`, `'p'`, `'n'`, `'@'`. Then `build.py` writes plain ASCII instead of full-width.
3. **Fit the three largest parts** (2, 9, 30 land at ~65–67 KB with 1-byte English): shorten some lines or split a record.
4. **Translate the PS1-only text:** the bonus scenario (parts 34–36), music mode (part 22), and the unmatched lines in parts
   14 and 16 (`src` = `none` in `translation/script.tsv`). Read through the merged SFC lines too.
5. **Menus and graphics:** system strings in the EXE (149 Shift-JIS runs), the title menu buttons (pictures), name entry.
6. **Release:** build `kmt_en.bin`, make an `.xdelta` against the original (`xdelta3 -e -s original.bin kmt_en.bin
   kamaitachi-ps1-en.xdelta`), and write the patching steps in the fork README (Delta Patcher / xdelta UI, and DuckStation
   with the original .cue renamed).

## Known issues
- 4 lines cross a record boundary (parts 23/109, 24/98, 27/94, 29/43) and are left in Japanese by the tools.
- One PS1 line and one SFC English block don't always split at the same place; merged lines (`-`) need a read-through.
