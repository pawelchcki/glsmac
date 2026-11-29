# Original Datalinks widget locations

The probe repeats the original [Datalinks navigation route](datalinks-locations.md)
from the seeded Gaian opening. It observes the separate content window
and lower-HUD child registries through opening, category navigation,
changes of article, Back, and Exit. The all-player world and independently
measured painted controls match the prior original trace.

All sixteen category controls are original lower-HUD children. Their
native viewport rectangles and selected state agree with the paint.
In the content window, native Back, Exit, and the three displayed
technology links match their painted rectangles. The native scrollbar
and text children retain their original local geometry and visibility.
The library arrows are also measured independently from their pixels.
The content tree reports its native parent-relative projection in
`original-datalinks-registry-projection`, since the library's painted
position uses additional offsets.

The original modal field tracks the content window's open and closed
phases. The observed native control-reference field can name a lower-HUD
category different from the selected one. Selection comes from the
original category's native bit and independent painted highlight.
The capture covers this native registry and visible paint in the
unscaled 1024×768 viewport. Original screenshots stay private.

Use `compare.py record --repeat 2` with
`python3 -m ui.datalinks_widget_tree_original` and the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

[Declared input](cases/datalinks-widget-tree.json) ·
[Original observations](observations/smacx-gog-2.0-datalinks-widget-tree.json)
