# Original Hive Battle Plans map exchange and next round

The original GOG SMACX 2.0 game replays the verified Centauri Ecology agreement with the Hive. The fixture retains its original seeded contact and four declared third-party relationship words. It adds no writes. The live prefix must match through the original Further Business menu. [Original agreement and third-party Vendetta](ai-hive-joint-attack-contract.md)

The original Coordinate Battle Plans control opens a map exchange request while Gaia and Hive remain Treaty partners. Highlighting Yes leaves both factions at 21 known tiles. Confirming the original Yes shares 21 tiles in each direction, brings both factions to 42 known tiles, and records each ally's capital visibility and raw trade-map fields. The same checkpoint shows Yang defer the briefing without offering a target. Acknowledging the reply and leaving the conversation retain shared map knowledge.

The trace clicks the measured Turn Complete control and selects the affirmative row in the original unspent-moves warning. At the first settled MY2102 map both the Hive and University Scouts remain at their respective capitals, [1, 3] and [12, 8]. Both have order code 2 and spent-movement counter 3, with unchanged damage. The observed Hive-to-University counter changes from 50 to 49. The other four AI Scouts move from their starting cities. The capture retains every faction, actor, base, research record, known native relationship, and visibility mask before and after the ordinary turn. Both allies' known tile masks persist. The two directed Vendetta words persist after the usual round-state bits change.

The original unscaled 1024 × 768 viewport uses top-left half-open pixel bounds. The portrait dialog captures native list selection, measured highlight, title, message strokes and main controls. The separate end-turn warning is measured from paint and raises the native modal flag while the diplomacy session stays closed. Map points record calendar, Turn Complete and Commlink. The original briefing never supplies a target or unit order on this route. Internal reasons for the deferral, the meaning of the raw counter, scoring, combat timing, and later rounds remain outside the trace.

## Re-record

Run from tools/behavior-tests with a licensed GOG SMACX 2.0 installation. [Original capture dependencies](ai-opening-contract.md#capture)

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-battle-plans.json \
  --output /tmp/ai-hive-battle-plans.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_battle_plans_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-battle-plans-private"
python -m unittest test_ai_hive_battle_plans_reference
```

Original binaries and raw screenshots stay private.
