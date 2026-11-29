# Original visible fungal bloom at Gaia's Landing

A settled GOG Alien Crossfire 2.0 Gaians/Citizen campaign uses the seeded
40×80 flat-arid first-city map. After the original Hold and Turn Complete
controls, original AI factions take their first ordinary turns. Gaian base
upkeep begins in MY2102 with zero native ecological damage. The pinned original
routine is observed at its loaded call entry and matching return.

## Declared ecological response input

Both branches pause at the same native entry and reveal the same initially
unseen, clear Gaian land tile `(20,62)` to the Gaians by setting the native
visibility byte. The control keeps the original zero damage. The stress
branch supplies the declared signed integer ecological damage input 200 to
Gaia's Landing at `(19,67)`. The recorder verifies both native field writes
and checks the complete observed world before the original instructions
resume. The two prepared worlds differ only in the damage input. This
fixtures the native response after the game has calculated its initial input.
The computation of natural damage from minerals and facilities remains open.

The original control applies no fungus. The stress branch adds the fungus
bit to `(20,62)`. The 1,600-tile census finds exactly one changed record from
routine entry in each branch. The shared change is visibility and the
positive route also adds the original fungus bit. The original produces no
new unit in either observed route. The Gaian clean minerals modifier changes
from 0 to 1, and the independently sampled native ecology accumulator changes
from 0 to 266 across the stress call. The record carries the native integers
and their timing. It leaves the general accumulation formula open.

Every checkpoint reads all seven factions, cities and units, research,
credits, installed facility IDs and each city's ecological damage. The
target city has Headquarters installed throughout. The recorder includes a
full native map census checksum and the changed tile records, and verifies
the other observed world fields agree across the matched cases.

## Visible original route

At high damage the original shows a MY2102 Book of Planet interlude cover,
a full-screen story and an Operations Director notice that fungus grows near
Gaia's Landing. Real user controls acknowledge each screen. The trace measures
the cover title, book, date and OK button, the visible story text extent and
opening words, and the notice caption, single line, illustration frame and OK
button. The map warning line remains visible at the actual native return. At
the settled map, the tile HUD independently identifies `XENOFUNGUS` and
`(20,62)`. The measured locations are original viewport pixels with top-left
origin and exclusive right and bottom edges. World positions are tile indices.

A private diagnostic using the same stress input without the declared
visibility change produced the same fungus tile and went straight to the map.
That pilot remains outside the paired reference. Wildlife spawn, ecological
damage calculation, other facility effects, elapsed fade timings, sound,
other terrain and later years remain open.

## Re-record

From `tools/behavior-tests`, supply the original installation, Wine 11.20,
Windows Python 3.11.9, private Xvfb and OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ecology-bloom.json \
  --output /tmp/ecology-bloom.json --repeat 2 --jobs 2 --timeout 540 \
  --command "python -m state_trace.ecology_bloom_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ecology-bloom-private"
python -m unittest test_ecology_bloom_reference
```

The asset-free tests verify the repeat-backed response and location evidence.
The original program and raw frames stay private.
