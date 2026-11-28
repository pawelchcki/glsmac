# Original first-city production tooltips

Two independent Alien Crossfire runs open the stock seeded Gaia's Landing
city screen. Moving the pointer onto Hurry displays a white-bordered tooltip
above the button. Moving out of both buttons restores the original pixels in
the measured area. The same two actions on Change show and clear its own
longer tooltip. The trace checks all seven original factions, the city
project and stock, credit balances, and modal state throughout.

Hurry's tooltip fills `[104,722,271,736]`. It covers the lower 12 pixels of the
visible Change button at the same time. Change's tooltip fills
`[80,700,295,714]`, directly above its own face. The record keeps both tooltip
shells, their glyph rectangles and the observable tooltip text used to
identify the hovered action. The prefix identifies Hurry because its final
small glyph is ambiguous to this OCR model.

The baseline and restored painted controls agree. The case ends on the map
in MY2101. Bounds use unscaled 1024 × 768 viewport pixels from top-left, with
exclusive right and bottom edges. Delay and lifetime in milliseconds, other
tooltips, and alternate resolutions remain outside this capture. Raw frames
stay private.

[Declared input](cases/first-city-tooltips.json) ·
[Original observations](observations/smacx-gog-2.0-first-city-tooltips.json) ·
[Stock city and production controls](first-city-locations.md)
