# Original Datalinks category navigation

This probe selects all sixteen categories in the original Alien
Crossfire Datalinks. It clicks each actual lower-HUD button from the
[measured original registry](datalinks-widget-tree.md), reads the
article and list heading, and exits the panel. Every checkpoint keeps
the original seven-player world.

The observer records native category and article IDs, list position,
visible row slots, and item count. It reads the original list,
article, quote, and scroll controls through their native registrations
and measures the separate painted rectangles, list rows, glyph
locations, scrollbars, category controls, and footer. Short lists
retain the full row capacity while the original scrollbar is hidden.
The measured words are the original headings and control labels.

The original list has 26 visible row slots throughout this route.
Reactor Types has four entries and the library scrollbar is hidden.
Terraforming has 25 entries and also hides it. Special Abilities has
27 entries and shows it. All Categories reports 389 items. Explicitly
selecting it opens AAA Tracking after the original opening article
had been Zone of Control. The left controls map to category IDs 0–7
from top to bottom. The right controls map to 15–8.

Use `compare.py record --repeat 2` with
`python3 -m ui.datalinks_category_sweep_original` and the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Screenshots and tool logs stay private.

[Declared input](cases/datalinks-category-sweep.json) ·
[Original observations](observations/smacx-gog-2.0-datalinks-category-sweep.json)
