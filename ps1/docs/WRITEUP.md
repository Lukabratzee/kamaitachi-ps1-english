# How the Kamaitachi no Yoru Tokubetsu Hen (PS1) text works

Written so that anyone can find the text on the disc and replace it: with this project's English, a better
translation, or another language. Everything here was worked out from the retail disc and its EXE.

Contents: 1 Disc, 2 SCE.PAC, 3 Script format, 4 Compression, 5 Matching the SFC English, 6 Rebuilding the disc,
7 What's next, 8 Verification log.

## 1. Disc
Reference dump: `Sound Novel Evolution 2 - Kamaitachi no Yoru Tokubetsu Hen (Japan).bin`, CRC32 `0ca59b07`,
548,839,200 bytes (233,350 sectors, MODE2/2352, one track).

| file | LBA | size | contents |
|---|---|---|---|
| `SLPS_017.94` | 38 | 434,176 | main EXE, loads at 0x80010000 (holds the decompressor at 0x800356C8) |
| **`SCE.PAC`** | 250 | 677,888 | **the scenario: all story text** |
| `VCE.PAC` | 581 | 10.3 MB | voice |
| `BGD.PAC` | 5600 | 32.1 MB | backgrounds (compressed TIM images) |
| `SDW.PAC` | 21279 | 16.0 MB | silhouettes |
| `BIN.PAC` | 29098 | 1.8 MB | code overlays and data |
| `MUS.PAC`, `ANM.PAC`, `VCP.PAC`, `SYS.PAC` | | | music, animation, other |
| `PINK.XA`, `SN*_*.STR` | | | audio and movies (FMV) |

The EXE opens files by name (`\SCE.PAC` etc.), so a file can be moved on the disc by editing its directory record.

A Shift-JIS scan of every file: `SCE.PAC` 5,052 text runs (before decompression), the EXE 149 (system messages and
menus), everything else ~0.

## 2. SCE.PAC
All little-endian.
- **Sector 0: index.** u16 pairs `(part id, start sector)`, ids 0..41 in order. The entry with id `0xFFFF` ends the
  list, and its sector is the total number of sectors in the file.
- **Parts** start on sector boundaries and are zero padded. There are 42 (ids 0–41; part 31 holds no text).
- A part is either **plain** or **compressed** (starts with `9D 89 69 6B 65`, see section 4). Compressed: parts
  1, 2, 7, 9, 10, 23, 24, 27, 28, 29, 30. Decompressed, they have the same layout as a plain part.
- **Part layout:** a table of u16 record offsets (the first offset = the table's size, so the record count is
  `offset[0] / 2`), then the records. A record is a block of script bytecode, roughly a scene step.

What the parts contain (from reading the extracted text):

| parts | contents |
|---|---|
| 0–11, 13–21, 23–30, 33, 37, 38 | the main game and its scenarios, matching the SFC script (89–100%) |
| 14, 16 | main-game parts with some PS1-only lines (~70% match) |
| 22 | music mode: track names and notes |
| **34, 35, 36** | **PS1-only bonus scenario** (a detective story: 楠木警部補, case files). Not in the SFC version, so it needs a new translation. |
| 12, 25, 32, 39, 40, 41 | small: menus, lists, credits-like text |

## 3. Script format
Text sits in the bytecode as **Shift-JIS between two `00` bytes** (the first `00` is the text command). Inline control
codes are single ASCII letters or pairs inside the text:

| code | meaning (observed) |
|---|---|
| `rp` | wait for a button press, then new line |
| `pg` | wait for a button press, then new page |
| `rP`, `Pg`, `kP` | variants of the above (exact differences not confirmed yet) |
| `n1` / `n2` | player-entered names: n1 = the protagonist (Tooru), n2 = his girlfriend (Mari) |
| `@` | line break without waiting |
| `o`, `L` | timing / pause (appear before 。 and before quote marks) |

Non-text bytes between the strings are commands (images, sound, choices, jumps). Their meanings are not mapped yet.
The extractor (`tools/sce.py`) treats a `00`-delimited span as text if it decodes as Shift-JIS, contains at least two
double-byte characters, and has no control bytes or half-width katakana. On this disc that finds **14,050 lines, 230,343
Japanese characters**. A scan for Japanese outside those spans finds only binary data that happens to decode as kanji,
plus 4 lines that cross a record boundary (the next record starts partway through the line: parts 23/109, 24/98,
27/94, 29/43). The tools leave those 4 alone, so they stay Japanese for now.

Choices are text too: a choice line is `17 00 <text> 00` (the `A`/`B` label is drawn by the game).

Each line has an ID: **part, record, index** (the index-th text span in that record). These are the first three
columns of `translation/script.tsv`, and the test disc (`build.py test`) shows each line as its ID, e.g.
`Ｐ０１Ｒ００２Ｓ３`, so a line seen on screen can be found in the file.

## 4. Compression ("ike")
Header: `9D 89 69 6B 65` (magic), 1 byte mode (`00` in SCE.PAC, `02` in BIN.PAC), 4 bytes not yet identified,
3 bytes big-endian decompressed size. Then a bit stream: 16-bit little-endian flag words read LSB first; a `1` bit is
a literal byte; a `0` bit is followed by more bits selecting a back-reference form (one-byte distances with -0x100 /
-0x200 / -0x400 extensions, and variable-length counts). The same compression is used for images in BGD/SDW/ANM.PAC.

The decompressor is the leaf function at **0x800356C8** in `SLPS_017.94` (`a0` = source, `a1` = destination). Rather
than re-implement it, `tools/ike.py` runs that exact routine in the Unicorn CPU emulator. **No compressor is needed:**
the game accepts plain parts (the original disc already mixes plain and compressed parts), so the build stores every
part uncompressed.

## 5. Matching the SFC English
ButThouMust's `script/script dump.txt` holds every Japanese SFC line as a `//` comment followed by its English. The
PS1 Japanese is the same text with different control codes. `tools/sfc_pairs.py` reads that file into Japanese/English
segments (SFC `<TOORU 1B>` / `<MARI 1C>` become `{n1}` / `{n2}`); `tools/match.py` reduces both sides to kana and kanji
and locates each PS1 line in the SFC script, searching just after the previous match first (so short and repeated lines
land correctly), then anywhere.

Result: **89.1% of the PS1 Japanese (by character) has SFC English.** In `translation/script.tsv` the `src` column says
`sfc` (English from the SFC script), `sfc-cont` (`-`: the line above already carries this text; only the end codes
are kept) or `none` (no English yet: 2,124 lines, mostly parts 34–36 and 22).

A PS1 line and an SFC English block don't always split at the same place, so one PS1 line may get the English of two
SFC blocks, or a few consecutive PS1 lines may share one. That's fine for a first pass but needs a read-through.

## 6. Rebuilding the disc
`tools/build.py` rebuilds `SCE.PAC` (every part uncompressed, new record tables, new index), **appends it after the last
sector of the image**, and updates its root directory record (extent and size) and the PVD's volume size. Every written
sector gets new EDC/ECC (`psx_sector.py`). No other file moves.

Gate: `build.py ... same` (no text changes) gives an image whose SCE.PAC re-extracts to the same records as the
original, with plain parts byte-identical.

## 7. What's next
1. **Play deeper into the ID test disc** to check a part that was compressed on the original disc (only the attract
   demo, part 33, has been seen so far).
2. **One byte per letter.** In this script a single ASCII byte is a control code, so English can only be stored
   today as full-width letters (2 bytes each). That roughly doubles parts and pushes five of them past 64 KiB, the limit
   of their u16 record offsets. With 1-byte English, parts grow 10–15%, but parts 2, 9 and 30 are still right at the
   limit. Needed: find the text routine in the EXE, give English letters their own byte range (or move the control codes
   behind an escape byte), draw them from a narrow font (variable width if possible), and handle line wrapping. Then trim
   the three largest parts or split a record.
3. Translate the PS1-only text: parts 34–36 (bonus scenario, ~12.5k Japanese chars), part 22 (music mode), and the
   unmatched lines in parts 14 and 16.
4. Menus and graphics: system text in the EXE (149 runs), and title/menu images.
5. Play-test.

## 8. Verification log
- 2026-12-20: dump CRC checked; disc extracted; SCE.PAC index and part layout decoded; all 11 compressed parts
  decompressed with the game's routine (sizes match their headers); 11,499 lines extracted; matching gives 89.0%;
  `same` build verified as above; ID test disc built.
- 2026-12-21: ID test disc booted in DuckStation: intro movies, title screen, then the attract demo shows our IDs
  (`P33R000S0`, `P33R007S0`), so the relocated, uncompressed SCE.PAC loads and its text is what the game draws. The same
  run showed a choice still in Japanese, which exposed an extractor bug (lines containing … were skipped); fixed, giving
  14,050 lines instead of 11,499. Not yet tested: starting a new game (automated pad input was blocked because the
  terminal app lacks macOS Accessibility permission).
