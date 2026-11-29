# Original Hive joint attack proposal and Vendetta for research

The original GOG SMACX 2.0 session uses the measured seeded Citizen Gaian opening and original Hive Treaty acceptance. The additional declared input sets four directed relationship words after the Treaty dialog. Gaia and University begin the request with bilateral Vendetta words 0x18. Hive and University begin with bilateral Commlink words 0x08. The recorder checks the prior values, direct readback, and all seven faction relationships. It uses the original stock treasuries. [Original Hive Treaty acceptance](../ui/hive-treaty-acceptance.md)

The original Proposal menu displays a seventh choice for a joint attack. Its original listbox shows one target, Provost Zakharov of the University, with selected row zero and separately painted OK and Cancel. Confirming that target opens the original counteroffer slate. Name Your Price reaches an explicit Centauri Ecology exchange. The player highlights the research transmission reply, then confirms through the original UI.

| First observed checkpoint | Original result |
| --- | --- |
| Technology exchange offered and highlighted | Centauri Ecology still belongs to Gaia only. Both Hive–University words retain the declared contact values. |
| Hive accepts the request | The original technology ownership mask moves from 2 to 6 and the Hive acquires technology ID 6. Hive→University and University→Hive words become 0x80000158 and 0x80000118. The native Hive-to-University counter reads 50. |
| Further business | The original list adds Coordinate Battle Plans, while the world units and shared-knowledge projection remain stationary. |
| Returned map | Both directed University relationships persist. Gaia→Hive and Hive→Gaia close at 0x8900020E and 0x8900028E. |

All seven factions, bases, unit locations, known map and capital data, directed relationship fields, research and treasuries are retained. The confirmed Vendetta is a diplomatic result. Unit movement, the meaning or duration of the raw counter, internal AI valuation, any actual subsequent combat, other targets and the unchosen Cancel controls remain outside the recorded route.

Measured original positions use half-open pixel bounds in the unscaled 1024 × 768 top-left viewport. Target buttons are checked independently against the native registry. The rest of the route retains portrait frames, choice positions, glyph rectangles, native selection, painted highlight, and the settled Commlink control. Two independently fresh original games must agree.

## Re-record

Run from tools/behavior-tests with a licensed GOG SMACX 2.0 installation. [Original capture dependencies](ai-opening-contract.md#capture)

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-joint-attack.json \
  --output /tmp/ai-hive-joint-attack.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_joint_attack_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-joint-attack-private"
python -m unittest test_ai_hive_joint_attack_reference
```

Original binaries and raw screenshots stay private.
