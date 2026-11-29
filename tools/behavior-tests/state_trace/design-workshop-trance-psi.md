# Original Hypnotic Trance psi defense

Both branches use the pinned original Alien Crossfire executable and a
seed-1 arid opening. Copied faction inputs give the Gaians Secrets of the
Human Brain and the Hive a starting Mind Worm. The original Workshop's
ability picker is opened, canceled, reopened and used to apply Hypnotic
Trance. The resulting infantry design is in slot 64, has ability bit
262144 and shows an eight-mineral cost.

The declared encounter preparation places the Gaian defender and Hive
Mind Worm on the previously verified tiles, sets the defender's damage
to 9 and applies directed diplomacy flags. The Trance branch changes the
Gaian unit's design pointer to the actual Workshop-authored infantry.
The control keeps the Scout design. The original native readback checks
the pointer and all other prepared world fields. Both sides use the
ordinary Turn Complete control.

| Original result | Plain Scout | Trance Scout Infantry |
| --- | ---: | ---: |
| Hive attack strength | 672 | 672 |
| Gaian defense strength | 448 | 672 |
| Hive commits the attack | Yes | Yes |
| Gaian defender | Removed | Survives at (2, 6), damage 9 |

The Trance route shows the Security Chief promotion to Green. The Hive
Mind Worm still shows damage 10 at (1, 5) while that notice is open.
Original native removal follows the OK input and precedes faction 3.
The First Planetary Battle milestone and its gallery have measured Back
and Close controls. The record captures original map state before and
after combat, all seven factions, 36 native events and 27 checkpoints
across two fresh repeats per branch. The control indexes 381 measured
rectangles and Trance indexes 397, including the Workshop, map HUD and
notices. The intermediate battle HUD and fights with other starting
conditions remain open.

The half-open 1024×768 viewport coordinates include native Workshop
rectangles confirmed against original paint, and separately measured
picker and map pixels. Map actors keep their original tile coordinates.
[Case](cases/design-workshop-trance-psi.json) ·
[Original observations](observations/smacx-gog-2.0-design-workshop-trance-psi.json) ·
[Evidence tests](../test_workshop_trance_psi.py)

## Repeat the capture

Use the licensed original game, Wine and Windows Python helper from the
[original AI capture setup](ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/design-workshop-trance-psi.json \
  --command 'python3 tools/behavior-tests/state_trace/workshop_trance_psi_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-trance-raw' \
  --output /tmp/smacx-gog-2.0-design-workshop-trance-psi.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_workshop_trance_psi.py
```
