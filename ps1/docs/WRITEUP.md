# How the Kamaitachi no Yoru Tokubetsu Hen (PS1) text works

Written so that anyone can find the text on the disc and replace it: with this project's English, a better
translation, or another language. Everything here was worked out from the retail disc and its EXE.

Contents: 1 Disc, 2 SCE.PAC, 3 Script format, 4 Compression, 5 Matching the SFC English, 6 Rebuilding the disc,
7 English in the game, 8 Tools for testing.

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
| 13 | naming the killer and what follows |
| 27, 31 | a new game starts in 27; 31 = title screen |
| 22 | music mode: track names and notes |
| **34, 35, 36** | **PS1-only bonus scenario** (a detective story: 楠木警部補, case files). Not in the SFC version; translated for this project. |
| 12, 25, 32, 39, 40, 41 | small: menus, lists, credits-like text |

## 3. Script format
Text sits in the bytecode as **Shift-JIS between two `00` bytes** (the first `00` is the text command). Codes inside a text are
single ASCII letters:

| code | what the game does (from the disassembly of the text routine, 0x80039288) |
|---|---|
| `r` | new line |
| `p` / `P` | wait for a button |
| `g` | new page |
| `n1` / `n2` | the player's names: n1 = the protagonist (Tooru), n2 = his girlfriend (Mari). `n3`-`n5`: the named killer |
| `@` | line break without waiting |
| `o` | the next `r` and `p`/`P` do nothing (with `g`: the page wait stays) |
| `L`, `k`, others | timing, small effects |

Inside 「」 and 『』, `r` and `P` do nothing at all, so authors wrote `。rP` everywhere and typed separate `@` texts for real line
breaks. English has no such state: `tools/layout.py` works out which codes really act and puts those in the English line.

The disc has **16,169 lines**. Each has an ID: **part, record, index** (the index-th text in the record), the first three
columns of `translation/script.tsv`. In that file `-` means "the line above already carries this text", `~` "drop the line".
Very short texts (one kana, only dots, only a name) have no ID; the build clears them in translated records.

**Choices**: `vN cN A 00 14 10 [4 bytes] 02 ID ID 14`, ID = part x 1000 + record (little-endian; it may be in another part). The
option's text is the start of that record, up to `00 15`.

**Byte offsets.** Most jumps use record IDs. Three opcodes hold an offset from the start of the part instead, which must be
recalculated when a text changes its length (`sce.pointers`, `build.rebuild_part`; 2,041 on this disc):

| opcode | meaning |
|---|---|
| `45 PIC PIC OFF OFF` | if this picture is on screen already, go to OFF (right after the `4D 01` that ends the loading) |
| `1E OFF OFF` | back to a choice (its opcode `16`) from the naming screen and the scene map |
| `39 N OFF OFF X 00 Y 00` | animation N: data at OFF, drawn at X, Y |

`01 ID ID` goes to a scene, `02 ID ID` calls one, `03` returns (call stack at 0x8008DA38, depth at 0x8007913C).

The opcode handler table is at 0x8006A3EC (202 entries).

**Limits**: a part may have at most 0xB000 bytes (the game copies exactly that much around choices); 9 rows on the screen.

**After a choice** the page is cleared and the option's text runs again as story text, from the top.

**The voice that calls her name**: the effects `1C 5A` and `1C 5B` use clip 84 of `VCE.PAC` if the girlfriend still has her default name, clip
153 if not (3/72, 20/2). The game compares with the string at 0x80079324; `build.py` points it at the English default name.

**Height of the text**: `19 Y 00` puts the next text at this y (below a picture), until the next page. The screen shows 224 lines and a letter
has 19. The build raises y 168 to 158, so that three rows fit instead of two, and sets the height again when it has to turn the page there.

**Links between scenes** (`sce.links`): `01 ID ID` and `56 ID ID` go to a scene; `0E`, `0F`, `24`, `25` followed by a flag number and an ID do so
if the flag is (not) set. A record that doesn't end in one of these runs on into the next one. The build follows them to know how full the
page can be when a scene starts.

**Letters placed one by one** (`18 x 00`) in part 0, records 2, 70, 98, 101 make vertical hidden messages. The riddle (0/70) hides
"a c u c k o o", the last page (0/101) S-E-L-E-C-T: press SELECT there, as in the original.

## 4. Compression ("ike")
Header, 13 bytes: `9D 89 69 6B 65` (magic), 1 byte mode (`00` in SCE.PAC, `02` in BIN.PAC), packed size without the header
(u16), 2 + 1 bytes the decompressor doesn't read, unpacked size (u16, **low half only**: pictures are bigger than 64 KB). Then
flag bits in 16-bit little-endian words, lowest bit first, mixed with bytes: a `1` is a literal byte, a `0` a copy of 2 to 272
bytes from earlier output. The exact codes are in the docstring of `tools/pack.py`. The same compression is used for images in BGD/SDW/ANM.PAC.

The decompressor is the leaf function at **0x800356C8** in `SLPS_017.94` (`a0` = source, `a1` = destination). Rather
than re-implement it, `tools/ike.py` runs that exact routine in the Unicorn CPU emulator. **The script needs no
compressor:** the game accepts plain parts (the original disc already mixes plain and compressed parts), so the build stores every
part uncompressed.

Pictures have to fit in the room of the original, so they do need one: `tools/pack.py` (picks the cheapest path, comes out a
little smaller than the original). The controller picture (Guide > Controls) is a 320x240, 256-colour TIM of 77,344 bytes in
`BGD.PAC` at 0x1C70000, 0x5861 bytes packed with room for 0x6000; `tools/pictures.py` redraws its labels. The same tool puts
English names on the four suspects of the bonus scenario (picture 154 and its darker copies 1154, 2154, 3154). `BGD.PAC` starts with
pairs (picture number, sector); numbers + 1000, 2000, 3000 are the same picture for the fade steps.

**End marks**: effect `1C 4B` shows 終 (most endings), `1C 5D` 完 (bonus case, staff credits). The code at 0x8003FE70 takes 64 x 64 dots at (230, 160)
of picture 9205 or 9209 and lets them appear in random order, so the English has to fit that square: "The End" and "Fin". 9205 is the one
picture that is not compressed. **Book covers**: 9201 has the three dim books, 9202 (256 x 256) the bright one that is drawn over the selected book.

**Logos** (`tools/titles.py`): the title screen is picture 9203; 191 is the pink logo of the sound-only scenario, 75 the Otogirisou title on
the TV, 103 and 125 the old logo and copyright, 9210 a scribbled "now loading"; 75, 103, 125 and 191 have their fade copies too. The
same lodge without any lettering is picture 2, so what is behind the old letters can be restored from it.

**Staff credits**: opcode `1D 01` (for example 3/87, 0/113, 9/125) scrolls 26 strips upwards over the epilogue. They are `BIN.PAC` part 2:
u32 count, then (u32 offset, u32 size) for each, **big-endian**; each strip is a packed 256 x 128, 256-colour TIM.

**Opening film**: `SN2_OP.STR` (LBA 38360), 1,284 frames of 320 x 240 at 15 a second, MDEC bitstream version 2, up to 9 sectors of 2,016
bytes per frame and one sound sector in eight. The text is in frames 92-145 (copyright), 503-510 ("Tonight, at midnight, someone will die.") and 518-527
("die"). `tools/movie.py` draws these anew and encodes them into the same sectors. Its docstring has the sector layout.

## 5. Matching the SFC English
ButThouMust's `script/script dump.txt` holds every Japanese SFC line as a `//` comment followed by its English. The
PS1 Japanese is the same text with different control codes. `tools/sfc_pairs.py` reads that file into Japanese/English
segments (SFC `<TOORU 1B>` / `<MARI 1C>` become `{n1}` / `{n2}`); `tools/match.py` reduces both sides to kana and kanji
and locates each PS1 line in the SFC script, searching just after the previous match first (so short and repeated lines
land correctly), then anywhere.

Result: **89.9% of the PS1 Japanese (by character) has SFC English.** In `translation/script.tsv` the `src` column says
`sfc` (English from the SFC script), `sfc-cont` (`-`: the line above already carries this text; only the end codes
are kept) or `ps1` (translated for this project).

A PS1 line and an SFC English block don't always split at the same place, so one PS1 line may get the English of two
SFC blocks, or a few consecutive PS1 lines may share one. Matches in the bonus scenario (parts 34-36) were all false and were retranslated.

## 6. Rebuilding the disc
`tools/build.py` rebuilds `SCE.PAC` (every part uncompressed, new record tables, offsets and index), **appends it after the last
sector of the image**, and updates its root directory record (extent and size) and the PVD's volume size. Every written
sector gets new EDC/ECC (`psx_sector.py`). No other file moves. `SLPS_017.94`, `BIN.PAC`, `BGD.PAC` and `SN2_OP.STR` are patched in place.

Gate: `build.py ... same` (no text changes) gives an image whose SCE.PAC re-extracts to the same records as the original.

## 7. English in the game (patches to the EXE)
| what | where | file |
|---|---|---|
| story letters: unused byte values below 0x80 are letters and letter pairs; word wrap | hook at 0x8003A29C, code and tables at 0x80030828 (an unreferenced function) | `tools/hook.py` |
| glyphs (Roboto Condensed) | font = `BIN.PAC` at 0x800; glyph lookup table 0x8006B754 (Shift-JIS code, glyph number) | `tools/engfont.py` |
| menu text drawer | 0x80038658 (x, y, string, fixed step or 0), written anew; codes c0-c7, n1/n2, s8, ss, rr | `tools/system.py` |
| check of the killer's name | 0x800432EC, written anew with a table of accepted names | `tools/system.py` |
| character grid of the name screens | 0x8006FBA4 | `tools/system.py` |
| default names Tooru / Mari | pointer table 0x8006B030 (name slots of 16 bytes, also in the save file) | `tools/build.py` |

Menu strings are in the EXE at 0x80010000-0x800124A0; `translation/system.tsv` has the last four digits of the address and the
English. A text that doesn't fit in its place moves to the space of the old Japanese answers.

**Scene map** (triangle) and **list of endings** (in the Guide and Options menus once the game unlocks it, flag 0x801F74E4): `tools/scenemap.py`, whose docstring has both formats. The 263
names on the map sit in the EXE at 0x800680B8, packed with plain LZSS, so no search for Japanese finds them; the packed size is in the instruction at
0x80019D04. The 46 endings are plain text at 0x80067914. `BIN.PAC` parts 3 and 4 are copies that the game never reads.

**Naming the killer.** The game asks three times (opcodes `1D 04`, then `1D 20`, `21` or `22`; part 13, records 33, 0, 44). The field
holds six letters, so "Kobaya" is right for Kobayashi. Accepted: surname, first name (Jirou and Jiro, Kyouko and Kyoko), some
descriptions (owner, boss, beard, girls). Edit `SUSPECTS` in `tools/system.py` to add more.

## 8. Tools for testing
All need a libretro core, a BIOS folder and the built image.
- `tools/jump.py CORE CUE BIOS OUT PART/RECORD[:PRESSES]...` photographs any scene.
- `tools/jump.py image CUE OUT PART/RECORD...` makes discs that start in that scene, for any emulator.
- `../common/psx/duckstation_win.py` plays such a disc in the real DuckStation on Windows and takes its screenshots.
- `tools/test_names.py CORE CUE BIOS OUT` types every accepted name of the killer on the real screen.
- `tools/play.py CORE CUE BIOS OUT SEED [PAGES [PART/RECORD]]` reads like a player and puts every page on contact sheets.
- `tools/soak.py CORE CUE BIOS OUT SEED [FRAMES]` plays at random and reports text that runs off the screen.
- `tools/leftovers.py BUILT.bin extract/SCE.PAC extract/SLPS_017.94` lists Japanese still on the disc.
- `tools/pairs_view.py PART[/REC]` shows Japanese and English side by side; `tools/recdump.py PART REC` the raw bytes;
  `tools/disasm.py FROM-TO` the game's code.
