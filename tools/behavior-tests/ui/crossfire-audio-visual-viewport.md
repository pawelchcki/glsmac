# Original Alien Crossfire Audio/Visual Preferences at 800×600

The pinned Alien Crossfire original opens Audio/Visual Preferences with
Ctrl+I on a physically small private display. Both the current and maximum
Xvfb dimensions are 800×600. Two independent runs agree at twelve
checkpoints. All seven players, bases and units stay fixed in the seeded
MY2101 opening. Any game sound goes to a private null sink. The record
contains control geometry and state.
[800×600 startup](crossfire-menu-viewport.md) ·
[Declared case](cases/crossfire-audio-visual-viewport.json) ·
[Original record](observations/smacx-gog-2.0-crossfire-audio-visual-viewport.json)

## Original preference route

The first branch selects **Whole Unit Blinks**, clicks **Cancel**, and
reopens Audio/Visual Preferences with the option unchecked. This matches
the original 1024×768 route. The small-display trace then selects the same
checkbox, clicks **OK**, and reopens with the option checked. Clearing the
checkbox and clicking OK restores the unchecked state, verified by another
reopen. Escape closes the restored dialog. The checkmark paint is sampled
independently from the live native Whole Unit Blinks bit. The bit stays clear
while the first two edits are pending and through Cancel. The first OK sets
it. Clearing the checkbox leaves that bit set until the second OK restores
the original value.
[1024×768 locations and Cancel route](audio-visual-locations.md)

## Geometry

| Element | 800×600 | 1024×768 |
| --- | --- | --- |
| Native logical window | `[50,0,828,390]` | `[162,150,940,540]` |
| Audio/Visual selected tab face | `[83,98,297,118]` | `[195,248,409,268]` |
| Checkbox-list logical bounds | `[306,10,763,211]` | `[418,160,875,441]` |
| Cancel button face | `[83,310,297,330]` | `[195,510,409,530]` |
| Music slider logical bounds | `[432,304,760,324]` | `[544,504,872,524]` |
| Music thumb paint | `[586,305,604,323]` | `[698,505,716,523]` |

The native window retains its logical dimensions. Its right coordinate
extends beyond the physical viewport. The captured top frame edge and
volume-panel outline use measured visible pixels. Six tab faces and Gamma
Correction move left 112 and up 150 pixels. The footer and volume controls
move left 112 and up 200 pixels. The checkbox list loses 80 pixels in
logical height and still shows all eight options. The Whole Unit Blinks
label retains its text with a smaller glyph extent.

The open panels include 14 measured button faces and label locations,
eight checkbox labels and checkmarks, and four sliders with native values,
visible thumbs, tracks and eight arrow locations. Audio/Visual selection,
slider values and checkbox paint agree with the equivalent 1024×768
checkpoints. The original scrollbar arrow registrations provide separate
native bounds. [1024×768 native Preferences registry](preferences-widget-tree.md)

Coordinates use half-open rectangles in the original client. Visible
measurements describe 800×600 viewport pixels. Native logical geometry is
recorded separately. The index contains 444 viewport rectangles and 224
native logical rectangles across this route. The trace covers the sampled
Audio/Visual tab and the
Whole Unit Blinks preference lifecycle. The other tabs, volume changes,
physical audio, animation, and cold restart persistence remain open.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
which include `SMAC_UI_WINDOWS_PYTHON_ROOT`. The private audio sink also needs
PipeWire, WirePlumber, pactl, and pacat.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-audio-visual-viewport.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_audio_visual_viewport_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-audio-800' \
  --output /tmp/smac-audio-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_audio_visual_viewport.py'
```
