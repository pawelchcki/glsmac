# Original first-city Governor modes

Two independent original Alien Crossfire sessions use the stock seeded
Gaian city. The route opens the city, clicks Governor twice, and selects
Explore, Discover, Build, and Conquer in order. The final click on
Governor clears the visible mode highlight. Escape closes the city.
The game remains in MY2101 throughout.

| Original city action | Raw Governor byte | Bright mode | Active project | Displayed turns |
| --- | ---: | --- | --- | ---: |
| Open city | `0xC0` | None | Formers | 7 |
| Click Governor | `0x40` | None | Formers | 7 |
| Click Governor again | `0x80` | None | Formers | 7 |
| Explore | `0x81` | Explore | Colony Pod | 15 |
| Discover | `0x82` | Discover | Formers | 7 |
| Build | `0x84` | Build | Formers | 7 |
| Conquer | `0x88` | Conquer | Scout Patrol | 0 |
| Click Governor after Conquer | `0x08` | None | Scout Patrol | 0 |

The observer reads the raw byte and project ID from the original city and
checks the painted mode, project headline and estimate independently.
The seven Governor control rectangles agree with the separately recorded
native city tree. A selected mode's face paints brightly inside the same
bounds. The observed mineral stock remains nine, the waiting queue stays
empty, and the other observed world fields stay fixed. Closing the city
retains Scout Patrol and `0x08`.

Bounds use half-open 1024 × 768 viewport pixels from the top-left. This is
one sequential stock route. Other cities, switching order, later production,
choice scoring and effects on future rounds remain separate observations.
Raw screenshots and process data stay private.

[Declared input](cases/first-city-governor-modes.json) ·
[Original observations](observations/smacx-gog-2.0-first-city-governor-modes.json) ·
[City widget tree](base-window-widget-tree.md)
