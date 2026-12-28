# Kamaitachi no Yoru Tokubetsu Hen (PlayStation), English v1.0

*Kamaitachi no Yoru* (Chunsoft, 1994) is the murder mystery that made the "sound novel" popular: a ski lodge, a snowstorm, a body, and you
decide what happens. This patch puts it into English on the PlayStation, in the 1998 *Tokubetsu Hen* (Special Edition) with its scene map and an extra detective case.

**The translation of the main game is by [ButThouMust](https://github.com/ButThouMust/kamaitachi-sfc-english)**, from their English patch
for the Super Famicom. Without their work this would not exist; please visit their project. New here: the PlayStation hacking, and the English of what only the PlayStation
version has (the detective case, music mode, menus, guide).

## What is in English
- the whole story with all its branches and endings, and the extra detective case
- menus, guide, scene map, list of endings, character profiles, memory card messages, name entry, and typing the killer's name
- title, credits, opening film and the other pictures with text

**Still in Japanese:** the voices, including the one scenario that is only sound ("The Slightly Naughty Kamaitachi no Yoru"), and the three trailers in the Trailer menu.

**Known issues:** in the detective case, the fourth choice slightly overlaps a name on the picture. Random play covered a bit over half of the script's scenes in the
last test, so if you find a mistake, please [open an issue](https://github.com/Lukabratzee/kamaitachi-ps1-english/issues) with a screenshot.

## How to patch
You need your own copy of the Japanese game, SLPS-01794, as one `.bin` file (MODE2/2352):

| | size | CRC32 |
|---|---|---|
| original | 548,839,200 bytes | `0ca59b07` |
| after patching | 549,754,128 bytes | `44899115` |

1. Download `kamaitachi-ps1-en-v1.0.xdelta` below.
2. Windows: open [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher/releases), choose your `.bin`, the patch, and apply.
   Mac or Linux: `xdelta3 -d -s "original.bin" kamaitachi-ps1-en-v1.0.xdelta kamaitachi-en.bin`
3. Next to the new file, make a text file `kamaitachi-en.cue`:
   ```
   FILE "kamaitachi-en.bin" BINARY
     TRACK 01 MODE2/2352
       INDEX 01 00:00:00
   ```
4. Open the `.cue` in your emulator. Tested in DuckStation; not tested on a real console.

If the patch reports a checksum error, your dump is a different one. Start a new game: saves from the Japanese version don't fit.

**Buttons:** ○ reads on and confirms, × cancels, △ opens the scene map. When you name the killer, six letters are enough ("Kobaya" for Kobayashi).

## How it was done
Everything needed to change or improve this is in the repository; no Japanese game data is included. The full description, with every address, is
[docs/WRITEUP.md](WRITEUP.md). In short:

- **The text** is in one file on the disc, `SCE.PAC`: 42 parts of script bytecode with Shift-JIS text, 11 of them compressed. The game also accepts
  uncompressed parts, so the build stores all of them that way, adds the bigger file at the end of the disc and points the directory to it.
- **The jumps**: the script refers to 2,041 places by byte offset. They are all recalculated, because the English has a different length.
- **The letters**: the game knows only wide Japanese characters. A hook in the text routine (0x8003A29C, with its code in an unused function at
  0x80030828) reads one-byte letters and common letter pairs, gives each its own width, and wraps words. The glyphs replace unused kanji in `BIN.PAC`.
- **Menus and the killer's name**: the menu text routine (0x80038658) and the name check (0x800432EC) were written anew. The names on the scene map
  were hidden in a compressed block inside the program (0x800680B8).
- **Pictures, credits and film** are drawn by scripts, packed with a compressor for the game's own format, and, for the film, a small PS1 movie encoder.

### Improve the translation
Every English line of the story is in `translation/script.tsv`, one row per line of the game, with its source; menus and the scene map are in the files next to it. Change a line, put your own dump in `disc/`, run
`tools/build.py`, and you have a new disc; line breaks and page turns are worked out for you. `tools/jump.py` shows any scene right away.
Corrections are welcome, also to the names in the credits: several staff names are our best reading of the kanji.

## Licence
GPL-3.0, like the translation it carries. Fonts: Roboto Condensed and Caveat Brush (SIL Open Font License). This is a fan project, not connected with
Chunsoft or Spike Chunsoft. Please buy the original game.
