# Original Empath Song on the psi attack

Both branches use the original GOG Alien Crossfire executable in separate games on the seed-1 arid map. The private Gaian starting source adds Centauri Empathy, and the private Hive starting source adds a Mind Worm. Both branches select Empath Song in the actual original Workshop and apply the infantry design before returning to the map.

The starting Gaian Scout and the original Hive unit stack are verified in native state. The declared adjacent encounter fixture moves the Mind Worm to (20,68), preserves the Hive Scout on its original tile, and sets the two directed relationship flags. The two source unit links are validated as one reciprocal two-unit list and cleared to the verified empty value before moving the Worm. The pinned original unstack routine at 0x005BFFA0 independently uses those paired 16-bit links. A private initial probe with the links intact forecast a Worm battle but then selected a remote Scout, so the accepted probe requires that all original calculations for the attacker use the Worm on the declared adjacent tile. The Empath branch points the original Gaian actor at the Workshop-authored slot 64. The controls use the real original combat odds preference, southeast direction key and Proceed choice. The observer measures native offense and defense on the pinned executable and records original map and dialog phases for that controlled fight.

Locations use exclusive lower-right bounds in the unscaled 1024×768 original viewport. The snapshots preserve all-player world state and identify the original visible controls and selection. The fixture bounds the conclusion to the documented original attacker, Mind Worm, terrain and encounter conditions.


| Original result | Plain Scout | Empath Scout Infantry |
| --- | ---: | ---: |
| Displayed odds | 6 to 2 | 9 to 2 |
| Native psi attack | 633 | 950 |
| Native psi defense | 448 | 448 |
| Mind Worm at (20, 68) | Removed | Removed |
| Attacker after combat | Green, damage 4 | Green, damage 6 |

The original Workshop price goes from eight to sixteen. The design has
ability bit 2048. Two fresh original runs match for each branch, with
28 checkpoints, twelve native events and 590 viewport measurements across
the two branches. The record includes the actual odds dialog, Proceed
selection, promotion, First Planetary Battle milestone and gallery.
[Case](cases/design-workshop-empath-psi.json) ·
[Original observations](observations/smacx-gog-2.0-design-workshop-empath-psi.json) ·
[Evidence tests](../test_workshop_empath_psi.py)

## Repeat the capture

Use the original installation, Wine and Windows Python helper from the
[original AI capture setup](ai-opening-contract.md#capture).
```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/design-workshop-empath-psi.json \
  --command 'python3 tools/behavior-tests/state_trace/workshop_empath_psi_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-empath-raw' \
  --output /tmp/smacx-gog-2.0-design-workshop-empath-psi.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_workshop_empath_psi.py
```
