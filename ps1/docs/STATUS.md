# Kamaitachi no Yoru Tokubetsu Hen (PS1, SLPS-01794): status

Updated 28 Dec 2026. How everything works: [WRITEUP.md](WRITEUP.md).

## Where we are
**All text and all pictures of the game are in English**: story, choices, bonus scenario, music mode, menus, profiles, guide, memory card
messages, name entry, scene map, list of endings, controller, suspects, end marks, book covers, title logos, staff credits, opening film.
Final build: MD5 `960938ee6538d0fbf67f1d047af60e53`, the same from a Mac and from Windows. Released as [ps1-v1.0](https://github.com/Lukabratzee/kamaitachi-ps1-english/releases/tag/ps1-v1.0).

Still Japanese, on purpose: the voices (also the scenario "The Slightly Naughty Kamaitachi no Yoru", which is sound only), and the trailers of
this game, Otogirisou and Machi in the Trailer menu (adverts of 1998). `tools/movie.py` could do the trailers too.

**Builds from before 28 Dec freeze on the main route** (curtain animations, for example after 29/119: 13 positions in parts 7, 26, 27, 29, 30). Don't use them.

| test (28 Dec, headless SwanStation core) | result |
|---|---|
| **the real DuckStation** 0.1-9384 on a Windows PC (`../common/psx/duckstation_win.py`): opening film, title, guide, new game to the arrival at the lodge, body, naming the killer, scene map, ending with credits, bonus case, saving, loading | all in English, nothing cut off |
| final build, sweep STEP 16, OFFSET 9 | 170 scenes, no freeze, nothing past the edge |
| every accepted killer's name typed at all three stages (`tools/test_names.py`) | 126 / 126 right |
| save after an ending, restart the console, load the book, change names (`tools/test_save.py`) | works |
| random play from scenes across all story parts (`tools/sweep.py`, STEP 8, OFFSET 3) | 362 scenes, 2,672 of 3,222 records reached: no freeze, nothing past the edge. One harmless report, 27/19, comes from starting mid-scene; reached normally the page fits |
| reading like a player (`tools/play.py`): six routes from the start to the body, one to the Osaka ending, the bonus case to its end, stretches of parts 3, 9, 13, 19, 26, 28, 29 | no freeze; what was found is fixed |
| end marks and book covers, seen in the game | right, on all three books |
| the ghost calls "Mari" (3/72, 20/2) | the clip with her name loads for the default name only, like the Japanese game |
| scene map: names, Move, Options, Save; list of endings (unlocked by hand) | English, nothing cut off |
| `same` build against the original script | identical |
| Japanese left in the story | none (developers' test menus in 27/164 and 32 stay) |

## Left to do
Nothing for v1.0. For a new version: rebuild, run the tests above, make the patch with `python3 ../common/psx/make_patch.py disc/<dump>.bin build/kmt_en.bin
build/<name>.xdelta`, update [RELEASE-NOTES.md](RELEASE-NOTES.md) with the checksums it prints.

## What to check by hand
- Stop in the middle of a story, load it again, and use the scene map (triangle) to go back and choose differently.
- Name the killer yourself. Six letters is all the field holds: type "Kobaya" for Kobayashi.
- The hidden page: read down the first letters, press SELECT.
- The bonus scenario, reached as a player.
- Taste: does the condensed font read well on your screen?

## Build
```
python3 -m venv .venv && .venv/bin/pip install unicorn capstone pillow
mkdir -p disc work build                                  # put the dump (CRC32 0ca59b07) in disc/
.venv/bin/python tools/iso_extract.py disc/<dump>.bin extract
.venv/bin/python tools/build.py disc/<dump>.bin build/kmt_en.bin en translation/script.tsv
```
and `build/kmt_en.cue`:
```
FILE "kmt_en.bin" BINARY
  TRACK 01 MODE2/2352
    INDEX 01 00:00:00
```
On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\python`. Dump: your own, CRC32 `0ca59b07`.

## Known issues
- Staff names that are not in ButThouMust's credits are the usual reading of the kanji (list in `tools/titles.py`); corrections are welcome.
- 4 lines cross a record boundary (23/109, 24/98, 27/94, 29/43).
- The guide's "How to play" pages have tight line spacing (fixed rows): tails of g and y touch the next line.
- Saves from the Japanese game are not expected to work (positions in the script differ).
