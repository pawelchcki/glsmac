# Original Hive Chopper evaluates a land target and returns to its capital

The original SMACX arid opening uses the stock seven factions. A private Hive starting bonus adds stock Unity Scout Chopper design 12. The original native design reports Copter chassis 6 and air domain 2. The human Scout is held through the original controls. The declared fixture places the Chopper at (1, 5) and the Scout at (2, 6), sets damage 9 on the Scout, and enables Vendetta in both directions. Both placement tiles already have Hive visibility and land climate. The fixture adds Hive visibility to the Scout actor’s native marker, which is read back separately from terrain visibility.

The ordinary MY2101 Hive turn enters the Chopper’s AI vehicle action, invokes the original battle routine against (2, 6) with evaluation option 0, and returns the aircraft to the Hive capital (1, 3). The valid coordinate write on arrival shows three movement thirds spent. A later coordinate sequence restores the same tile with 24 spent. The action returns with 24 spent and order code 0. The watched battle routine receives no commitment option 1. At settled MY2102 the same Chopper and Gaian Scout survive, and the Scout’s damage field is 8.

The trace records all seven factions, cities, unit positions, the declared anchors in the 1,600-tile terrain census, and stable map camera/HUD state. The visible checkpoints locate the year, turn button and capital caption. The original action’s coordinate progression is native evidence. Combat scoring, flight animation and a committed air attack remain unobserved.

Run from `tools/behavior-tests` with the original data and isolated Wine/Python runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-chopper.json \
  --output /tmp/ai-hive-chopper.json --repeat 2 --jobs 1 --timeout 600 \
  --command "python -m state_trace.ai_hive_chopper_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-chopper-private"
python -m unittest test_ai_hive_chopper_reference
```

Original binaries, game assets and raw captures stay private.
