# Classic original Alpha Centauri menu locations

The recorder launches the classic GOG `terran.exe` from the supported asset
pack in a private Wine 11.20 prefix and Xvfb display. It pins the classic
3,190,840-byte executable separately from `terranx.exe` so the capture is
attributed to the correct edition. The launcher skips the opening movie and
uses an unscaled 1024 × 768 viewport. It reads each stable frame twice and
requires two independent runs to agree on all five checkpoints.

The route opens the main menu, focuses Quick Start using Down, restores Start
Game using Up, opens the map-type menu using Enter, and returns using Escape.
The recorder measures all seven visible main menu buttons and all five
visible map-type buttons. Each button has a painted plate and a glyph
rectangle under the top-left, half-open viewport convention. The observer
uses the palette fill at the right edge to identify the contiguous plate
rows and isolates active and inactive glyphs by color. Labels come from
OCR of the glyphs with consensus across multiple input scales.

| Checkpoint | Highlighted control | Painted plate | Glyph bounds |
| --- | --- | --- | --- |
| Main | Start Game | `[684,269,971,303]` | `[777,282,894,294]` |
| Down | Quick Start | `[684,344,971,378]` | `[775,357,897,372]` |
| Up | Start Game | `[684,269,971,303]` | `[777,282,894,294]` |
| Enter | Make Random Map | `[684,419,971,453]` | `[744,432,926,444]` |
| Escape | Start Game | `[684,269,971,303]` | `[777,282,894,294]` |

The five checkpoints have 33 button measurements, each with two rectangles.
Keyboard focus changes glyph color at stable geometry. The map-type menu
reuses the bottom five painted plate locations and replaces the glyphs.
Escape restores the main menu's labels, locations and focus exactly.
The measurements cover the control fill and glyphs. Menu ornament and logo
geometry, clickable extents, sliding animation, audio, and the deeper classic
game behaviors remain open. Raw frames stay private.

[Cases](cases/classic-menu-locations.json) ·
[Original observations](observations/smac-gog-classic-menu-locations.json)

## Re-record

Use the original GOG installation with the pinned classic and expansion
executables, Wine, Xvfb, Pillow and English Tesseract data.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-menu-locations.json \
  --command 'python3 tools/behavior-tests/ui/classic_menu_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-menu-raw' \
  --output /tmp/smac-classic-menu-locations.json --timeout 165 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_menu_locations.py
```
