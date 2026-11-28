# Original Workshop Obsolete and return to service

This case replays the [first Laser Squad production](design-workshop-first-production.md)
through closing the prototype milestone gallery. It uses the seeded
Applied Physics Gaian fixture on the original GOG Alien Crossfire 2.0
executable. In MY2104, Laser Squad is prototyped in slot 64, the first
Laser Squad is runtime unit 7 at Gaia's Landing, and slot 64 remains
the city's current project. The waiting queue is empty.

| Original controls | Observed result |
| --- | --- |
| Base Change before marking | Laser Squad is the first and focused offer, followed by Scout Patrol, Colony Pod and Stockpile Energy. |
| Select the built design in the Workshop, then Obsolete | The Gaian obsolete bit sets immediately on active slot 64. The Workshop moves the design to the visible Obsolete (1) card. The committed equipment, prototyped flag and built unit retain their values. |
| Done, base Change, then Escape | The base shows Laser Squad and 16 turns. The picker shows only Scout Patrol, Colony Pod and Stockpile Energy, with native selection index `-1` and no painted focus. Canceling with Escape leaves slot 64 current and marked. |
| Leave the base and reopen the Workshop | In this fixture the flag clears during reopening, and the normal Laser card appears again. |
| Mark again, then select Obsolete (1) | The selected design displays red **Obsolete** and a status panel reading **1 active** and **1 in production**. |
| Apply, then press Obsolete on the same selected design | Apply preserves the flag and recenters the selected card. Obsolete clears the flag, and the normal Laser card returns. |
| Done, base Change, then Cancel | The first Laser Squad offer and native focus index 0 return, with the same order of offers as the baseline. The visible Cancel button returns to the base with project 64 still active. |

The [recording](observations/smacx-gog-2.0-design-workshop-obsolete.json)
contains 24 checkpoints and 223 viewport measurements in each of two
fresh matching original runs. Every checkpoint captures all seven
factions and checks the built Laser Squad, city, current project and
empty queue. The measurement compares native production list contents
and selection to actual card labels, occupancy and the white focus
outline. It measures the Workshop's Obsolete, Apply and Done controls
in the original 1024 × 768 viewport, including independent native
rectangles and painted bounds. Pixel bounds use an upper-left origin and
exclusive right and bottom edges. Raw screenshots stay private.

The trace ends within MY2104. It covers the current project and one
already-built unit. Completing a build while marked, obsoleting a
waiting queue entry, and reopening when the design is neither used by
a unit nor the active city project remain untested.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-obsolete.json \
  --command 'python3 -m ui.workshop_obsolete_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-obsolete-raw' \
  --output /tmp/smac-workshop-obsolete-observations.json --timeout 475 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_obsolete.py'
```
