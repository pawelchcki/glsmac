# Original Hive Probe Team and the Gaian Scout at the capital

The paired original SMACX trace holds the ordinary Gaian Scout Patrol at Gaia’s Landing (19, 67). In the frozen comparison, the human player moved it east to (21, 67). Both scenarios use the same private Hive starting Probe Team, adjacent placement (19, 69), local Hive visibility, bilateral Vendetta words and seeded map.

In the Scout-held run, the hardware observer sees the same base-target Probe call and no separate Probe entry targeting Scout slot 0. The Operations Director paints the same Centauri Ecology download notice and OK bounds as the moved-Scout run. Clicking OK changes the Centauri Ecology ownership mask from 2 to 6 during the Hive’s ordinary MY2101 turn. The Hive Probe Team survives, returns to (1, 3) and reaches native morale 2. The Gaian Scout remains on its city tile through MY2102.

All seven factions’ research, diplomacy and cities agree with the unguarded record at the corresponding checkpoints. In addition to the held Gaian Scout, the Hive Scout’s order at the paused notice differs, with code 0 in this scenario and 24 in the moved-Scout scenario. The rest of the settled unit projection agrees. The paired grid check accounts for the original Scout occupancy change at the capital and the east tile, the additional native tile item bit `0x100000` on the east tile, and the moved Scout’s extra visibility at (23, 67). All other observed tile fields agree. The result covers one ordinary Scout garrison. Probe countermeasures, the purpose of the original vehicle-target call, and AI scoring remain unobserved.

Run from `tools/behavior-tests` with the original assets and the isolated Wine/Python runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-probe-guard.json \
  --output /tmp/ai-hive-probe-guard.json --repeat 2 --jobs 1 --timeout 600 \
  --command "python -m state_trace.ai_hive_probe_guard_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-probe-guard-private"
python -m unittest test_ai_hive_probe_guard_reference
```

The frozen original moved-Scout artifact binds the comparison. Original binaries, assets and screenshots stay private.
