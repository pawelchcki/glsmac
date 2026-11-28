# Original Hive psi battle HUD and map locations

The GOG Alien Crossfire 2.0 original uses its ordinary Hive turn to resolve
an attack by the faction-owned Mind Worms. The [damage-9 encounter](ai-hive-psi-attack-contract.md)
supplies the same seeded map, Hive source bonus, two unit placements, Scout
damage and directed relationship setup. The Gaian player uses the real Hold
and Turn Complete controls. The native outcome and settled checkpoints must
agree with the independently accepted combat record.

The camera is on Gaia's Landing at `(19,67)` when the Hive commits the attack.
At Scout removal entry it has moved to the target `(2,6)` and the combat HUD
shows both unit cards, both faction portraits and `DESTROYED` over the Scout.
The Mind Worms remain visible on the map at this sampled event. At the start
of the University turn, the Scout has left the original unit table and the
map sprite has disappeared while the same lower battle HUD remains painted.
The settled MY2102 view stays on `(2,6)` and displays `UNEXPLORED` and `(2,6)`
in the ordinary map HUD.

## Observation and units

The guest debugger uses the already verified hardware combat observer. On
commitment entry, Scout removal entry and the following University entry it
holds the pending debugger event until the host samples native world and
camera state and grabs the rendered X11 frame. Each marker binds to a specific
index of the validated combat trace. These are samples of the existing painted
frame at those instruction entries. They do not locate individual strikes or
give uninstrumented elapsed times. At the separately settled map checkpoints,
the original game runs normally. All six checkpoints preserve the world for
all seven factions and 56 directed relationship slots.

The viewport is 1024×768. Painted rectangles have a top-left pixel origin and
exclusive right and bottom edges. Glyph, frame and illustration measurements
use the original frame's pixels. Native battle rects are the registered layout
of the selected original HUD subinterface, in its local coordinate system.
Both independent unit panel outlines agree with the local bounds translated by
`(0,511)`. The remaining registered rectangles and painted sub-elements are
recorded separately. The conventional-stat line on the Mind Worms card has
measured glyph bounds. Its punctuation could not be transcribed reliably by
OCR, so the record includes its position only.

The battle cards display `Psi: 3` and `Power: 7` for the Mind Worms and
`Psi: 2` and `Power: 0` for the Scout, alongside their rendered strength and
morale lines. Those labels preserve the HUD's own scale. The native combat
computation and casualty event retain the exact independently observed values.
The battle begins between sampled frames. Audio, animation microsteps,
attachment timing and the exact HUD-close instruction remain open.

## Re-record

Run from `tools/behavior-tests` with the original asset directory, Wine 11.20,
Xvfb, OCR and the Windows Python 3.11.9 directory set via
`SMAC_UI_WINDOWS_PYTHON_ROOT`. The comparator requires both fresh runs to match.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-psi-presentation.json \
  --output /tmp/ai-hive-psi-presentation.json --repeat 2 --jobs 2 --timeout 360 \
  --command "python -m state_trace.ai_hive_psi_presentation_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-psi-presentation-private"
python -m unittest test_ai_hive_psi_presentation_reference
```

The asset-free test checks the matched native and painted geometry, the event
bindings and the world cross-checks. Raw frames stay private.
