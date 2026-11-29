# Original Alien Crossfire title and multiplayer setup at 800×600

Two fresh runs of the pinned GOG Alien Crossfire original produced ten
identical checkpoints. Each used a private Xvfb screen with both the current
and maximum resolution at 800×600, and the private game's INI set Video
Mode to 800. Measurements come from actual unscaled 800×600 root screenshots.
The recorder checks the physical display before startup and after the last
action. [Case](cases/crossfire-menu-viewport.json) ·
[Original record](observations/smacx-gog-2.0-crossfire-menu-viewport.json)

The route opens Multiplayer from the original title, leaves the TCP/IP row
highlighted after End, opens Host or Join with Host selected, moves the
highlight to Join and cancels. It then reopens Multiplayer, selects Hotseat,
opens the Hotseat/Email submenu and returns to the title with Escape. All ten
states match the earlier original 1024×768 recording, including the first
highlight in the Hotseat submenu and the restored Multiplayer focus. Neither
network role was confirmed. [Original 1024×768 setup](multiplayer-locations.md)

## Measured layout

- All 25 title and Hotseat glyph boxes, including the Hotseat caption,
  retain their dimensions and move 224 pixels left and 168 pixels up.
- The original Multiplayer Setup frame is `[229,203,571,396]` at 800×600.
  Its width is 342 pixels against 502 at 1024×768. Its caption, prompt, five
  transport rows and two buttons are measured individually.
- The Host or Join frame is `[230,219,569,381]`. Its width decreases from
  499 to 339 pixels, while its height grows from 152 to 162 pixels. The
  question wraps before “one?” in the small viewport. Both painted lines
  have separate locations. The two choices and both buttons are measured
  with their glyphs.
- The location index contains 119 rectangles in this record. They use the
  unscaled viewport's top-left origin and exclusive right and bottom edges.
  Text bounds measure glyph pixels. Modal controls also have painted fill
  bounds and the selected rows carry the original highlight. For the
  existing OCR reader, the sliding menu pixels are translated without
  resampling and the reported coordinates refer back to the small viewport.

The trace covers these settled original menu surfaces. Title artwork, native
hitboxes, animation timing, live resolution switching, and gameplay at
800×600 remain outside it. Raw original captures remain private.

## Re-record

Use the pinned original executable and Wine 11.20 with Xvfb, xrandr,
ImageMagick, xdotool, Pillow and English Tesseract data.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-menu-viewport.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_menu_viewport_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-crossfire-800' \
  --output /tmp/smac-crossfire-800.json --timeout 330 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_menu_viewport.py'
```
