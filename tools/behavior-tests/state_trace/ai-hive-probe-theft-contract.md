# Original Hive Probe Team technology theft

An original SMACX Hive Probe Team downloads Centauri Ecology during its ordinary MY2101 turn. The route starts on the seeded 40×80 arid map with the stock Gaian player and all seven factions. A private Hive source bonus adds starting unit ID 6. The Gaian Scout moves east through the original map controls, leaving Gaia's Landing at (19, 67) empty. The declared fixture shifts only that Probe Team from (1, 3) to (19, 69), sets both directed Vendetta words to 24, and adds Hive visibility to the two adjacent map cells and the Gaian city record. The recorder checks the input readback before clicking the original Turn Complete control.

The observed Probe routine receives Hive actor slot 2 with Gaian Scout slot 0 as its first target, then receives the same Hive actor with Gaia's Landing, base slot 0. The original Operations Director notice reports the download. Its painted OK occupies `[182, 422, 840, 442]` in the 1024×768 viewport. Centauri Ecology still belongs only to the Gaians while the notice is visible. After the actual OK, an original ownership-byte write adds the Hive. The original team survives and returns to (1, 3), where its observed native morale byte is 2, up from 1. The map settles at MY2102.

The trace includes all seven factions' research and diplomacy, units and cities, 1,600 terrain records through the visibility census, and the measured city, year and action controls. The coordinate observer distinguishes valid tile anchors from the intermediate values it reads during the game's coordinate writes. The AI's scoring and the purpose of the earlier Scout-target call remain unobserved. This scenario covers an empty target base with the Scout nearby.

Run from `tools/behavior-tests` with the original assets and isolated Wine/Python runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-probe-theft.json \
  --output /tmp/ai-hive-probe-theft.json --repeat 2 --jobs 1 --timeout 600 \
  --command "python -m state_trace.ai_hive_probe_theft_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-probe-theft-private"
python -m unittest test_ai_hive_probe_theft_reference
```

Original binaries, game data and full private capture frames stay outside the repository.
