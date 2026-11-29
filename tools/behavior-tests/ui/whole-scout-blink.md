# Original selected Scout animation and Whole Unit Blinks

The same original Alien Crossfire Scout stays on Gaia's Landing, tile
(19, 67), while the observer samples actual map frames with Whole Unit
Blinks off, on, and restored to off. Changing the checkbox and clicking
OK use the measured original Preferences controls. Reopening verifies
the applied checked state before restoring it. The camera and all seven
factions' native world state are unchanged.

Each four-second window contains two recurring 1024×510 map frames.
Both settings share one frame. With the stock setting, the alternate
frame changes 379 pixels within [497, 268, 516, 294] and keeps the white
Scout highlight visible. With Whole Unit Blinks enabled, the alternate
frame changes 950 pixels within [487, 268, 538, 314] and the white
highlight disappears. Applying the restored setting reproduces the
two stock frames. The recorded bounds are half-open viewport coordinates.

The observer compares the whole map viewport and verifies that the
differences stay inside the selected Scout region. It stores the
map-frame hashes, changed-pixel count and rectangles, checkbox and
control geometry, and native base and Scout locations. Screenshots and
absolute capture timings stay private. The observation covers the
recurring frames and leaves exact game cadence and other units open.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record --repeat 2` with `python3 -m ui.whole_scout_blink_original`
and a private artifacts directory.

[Declared input](cases/whole-scout-blink.json) ·
[Original observations](observations/smacx-gog-2.0-whole-scout-blink.json) ·
[Audio/Visual coordinates](audio-visual-locations.md)
