# Original Scout Patrol encounter and dialog locations

Two independent GOG Alien Crossfire 2.0 runs under Wine 11.20 agree on 12
checkpoints during the same MY 2101 Scout encounter. The recorder opens the
seeded 40×80 flat-arid map at Citizen difficulty with the Gaians and enables
the original Confirm Odds Before Attacking option. The Gaian Scout starts on
tile (19, 67). The declared fixture moves the Hive Scout to (20, 68), updates
occupancy on its old and new tiles, sets bilateral contact and vendetta bits,
and initializes the original RNG to seed 1 before the encounter. The first
southeast command spots the Hive Scout. The next opens the Security Chief's
confirmation with 12-to-7 odds and Call Off the Attack selected.

The original temporarily spends three native movement points at each quote.
Canceling restores those points and leaves both units unharmed. The player
closes the incoming Hive call, attempts the attack again and confirms it.
The promotion notice appears with Gaian damage 1 and morale rising from 1 to
2. The Hive Scout still has a native unit row with damage 10 at the notice. By
the First Planetary Battle screen, that row is absent. The Gaian Scout stays
at (19, 67) through the gallery dismissal and return to the map. The
recorded fields of all other factions, bases, and third-party units stay fixed.

The trace measures 42 painted element rectangles across the encounter.
Bounds use top-left viewport pixels with exclusive right and bottom edges.
The original viewport is 1024 × 768. Choice highlights change selection
across the same row bounds. Recorded labels include OCR text, so assertions
use stable identifying words and separately validate the parsed odds.

| Element | Bounds |
| --- | --- |
| Spotting notification glyphs | `[426,528,595,539]` |
| Attack illustration frame | `[178,287,378,407]` |
| First and second attack text rows | `[390,293,816,308]` and `[390,313,718,328]` |
| Cancel and Proceed rows | `[183,420,838,440]` and `[183,442,838,462]` |
| Chairman Yang portrait frame | `[178,244,309,401]` |
| Close the Channel row | `[183,436,838,456]` |
| Promotion message glyphs | `[389,307,567,325]` |
| Milestone Back and gallery Close | `[824,748,1024,767]` |

This case covers conventional ground combat with one attacker, one defender,
and a fixed seed. Other seeds and combatants, defeat, base capture, individual
combat rounds, combat animation and sounds, and the gallery illustration
extent remain unmeasured. Raw screenshots stay private.

[Cases](cases/live-scout-combat.json) ·
[Original observations](observations/smacx-gog-2.0-live-scout-combat.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data,
and Windows Python helper from the [opening profile](../state_trace/reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/live-scout-combat.json \
  --command 'python3 tools/behavior-tests/ui/live_combat_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-live-combat-raw' \
  --output /tmp/smac-live-scout-combat.json --timeout 235 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_live_scout_combat_reference.py
```
