# かまいたちの夜 特別篇 (Kamaitachi no Yoru Tokubetsu Hen) — PS1 English port

PlayStation, Chunsoft, 1998 (Sound Novel Evolution 2), serial **SLPS-01794** (NTSC-J).

This puts **ButThouMust's English translation of the Super Famicom version** into the PlayStation version.
The translation is theirs; this project only does the PS1 hacking, plus the parts that exist only on PS1.

> **Status: finished. [Download the patch](https://github.com/Lukabratzee/kamaitachi-ps1-english/releases/tag/ps1-v1.0).** All text and pictures of the game are in English, including the title, the credits
> and the opening film. Still Japanese: all voices (one bonus scenario is voices only) and the three trailers in the Trailer menu.
> Details: [docs/STATUS.md](docs/STATUS.md).

## Credits
- **Translation of the main game: ButThouMust**, from the SFC fan translation
  [kamaitachi-sfc-english](https://github.com/ButThouMust/kamaitachi-sfc-english) (GPL-3.0). Every English line that came
  from it is marked `sfc` in `translation/script.tsv`. Their project credits: translation and hacking ButThouMust,
  opening credits graphics FCC, end credits graphics FredArtz. Please read and support their project.
- PS1 hacking, tools, and the English of the PS1-only parts (bonus detective scenario, music mode, menus, reworded lines): this project.
- Fonts: Roboto Condensed, and Caveat Brush for the logos (both SIL Open Font License). Released under GPL-3.0, like the translation it carries.

## Controls
Also in the game, in English: Guide > Controls.

| button | what it does |
|---|---|
| ○ (also L2) | read on, OK |
| × (also L1) | cancel |
| △ | scene map |
| □ (also Select) | move between choices |
| Start | read back |
| R1 / R2 | darken the screen / hide the text |
| D-pad | cursor |

Naming the killer: the field holds six letters, so type the first six ("Kobaya" for Kobayashi). Capitals don't matter.

## Where the text is (short version)
All story text is in one file on the disc, **`SCE.PAC`**: 42 parts, 11 of them compressed. The text inside is ordinary
Shift-JIS with short ASCII control codes. [docs/WRITEUP.md](docs/WRITEUP.md) has the full layout, so anyone can redo or
improve the translation.

## Layout
| path | what |
|---|---|
| `translation/script.tsv` | **the translation**: one row per line of the PS1 script (part, record, index, English, source). English only. |
| `translation/system.tsv` | menus and messages (address in the EXE, English) |
| `translation/map.tsv`, `endings.tsv` | names on the scene map and in the list of endings |
| `tools/hook.py`, `system.py`, `engfont.py`, `layout.py` | English in the game: story text, menus and name check, font, line layout |
| `tools/play.py`, `jump.py`, `test_names.py`, `soak.py`, `leftovers.py` | tests, see the write-up |
| `tools/sce.py` | read `SCE.PAC`: parts, records, text lines |
| `tools/scenemap.py` | scene map and list of endings |
| `tools/pack.py` | compress into that format |
| `tools/pictures.py` | English on pictures: controller, suspects, end marks, book covers |
| `tools/titles.py` | the title logos and the staff credits, with the list of names |
| `tools/movie.py` | English in the opening film; a small decoder and encoder for PS1 movies |
| `tools/ike.py` | decompress the game's compressed blocks by running the game's own routine (needs `unicorn`) |
| `tools/sfc_pairs.py` | read the SFC English script into Japanese/English segments |
| `tools/match.py` | match PS1 lines to the SFC English |
| `tools/build.py` | build a disc image (`test` = every line shows its ID, `same` = no change, `en` = English) |
| `tools/iso_extract.py`, `discio.py`, `psx_sector.py` | disc extraction and sector EDC/ECC (shared with our other projects) |
| `docs/WRITEUP.md` | how everything works and where everything is |

Not in the repository (you make them from your own disc): `disc/` (your dump), `extract/` (files from it),
`work/` (Japanese script and other generated files), `build/` (built images).

## Rebuilding from your own disc
Dump: `Sound Novel Evolution 2 - Kamaitachi no Yoru Tokubetsu Hen (Japan).bin`, MODE2/2352, CRC32 **`0ca59b07`**.
```
python3 -m venv .venv && .venv/bin/pip install unicorn capstone pillow
.venv/bin/python tools/iso_extract.py disc/<dump>.bin extract
.venv/bin/python tools/sce.py extract/SCE.PAC extract/SLPS_017.94 work/sce_ja.tsv     # Japanese script, one line per row
python3 tools/sfc_pairs.py "../script/script dump.txt" work/sfc_pairs.tsv
python3 tools/match.py work/sce_ja.tsv work/sfc_pairs.tsv translation/script.tsv     # only to redo the matching
.venv/bin/python tools/build.py disc/<dump>.bin build/kmt_en.bin en translation/script.tsv
```
