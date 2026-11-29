# Original Hive research gift, Pact and map sharing

This seeded Citizen Gaian game follows the measured [original Treaty acceptance](../ui/hive-treaty-acceptance.md) on the 40 × 80 arid world. Its only declared state writes are the existing startup seed and controlled Commlink contact from that fixture. The title and controls are measured in the original dialog throughout. The Gaians offer all of their research and later request a Pact of Brotherhood with the offer of goodwill, all in the same original conversation.

| First observed checkpoint | Native and painted results |
| --- | --- |
| Research gift receipt | Centauri Ecology ownership mask 2 → 6, Hive technology IDs [43] → [6, 43], and unchanged Gaian ID [6]. The Hive-to-Gaia friction field moves 7 → 2 and the original disposition reads Solicitous. |
| Pact-Sister acknowledgment | Both relationship words 0x0100020E → 0x0100020F, with the original Magnanimous response and painted Pact status. Each faction still has 21 visible tiles. |
| Map-upload notice | Each ally gains 21 tiles and has 42 total. The other five factions remain at 21. Both starting capitals acquire visibility from the other ally, and the two directed trade-map words read 4 and 6. |
| Pact summary and further business | The original paints a separate acknowledgment summarizing territory access and commerce. The native portrait dialog is hidden during that acknowledgment. Further business adds a Cancel Pact choice and the Hive-to-Gaia patience field first reads 1. |
| Returned map | Both directed Pact words settle at 0x8900020F. Shared tile and capital knowledge persists and the Commlink control is measured. |

From the Treaty checkpoint onward the trace retains every nonzero native tile-visibility mask grouped by tile index. Unlisted indices are zero. A 40 × 80 staggered grid has 1,600 original records of 44 bytes each, with 20 columns of valid positions per row. Exact coordinates are reconstructed using the native row and column. The observer checks that other projected tile fields and the five uninvolved factions remain stationary. All seven faction treasuries and directed relationships, units, bases, and technologies remain in the state projection. The map observer also captures the original base visibility and reported-population fields.

The original 1024 × 768 unscaled RGB viewport uses a top-left origin and half-open pixel rectangles. Registered portrait, choice and focus state are distinct from measured text, controls, and highlight. The Pact summary acknowledgment is measured from paint. Its native ownership and timing are outside this scope, as are internal AI scoring, audio, animation, and subsequent Pact movement, commerce, and cancellation behavior. The first known-contact checkpoint uses the verified prior dialog route. Detailed tile masks and the direct technology mask begin at the live Treaty checkpoint.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation and the [original capture dependencies](ai-opening-contract.md#capture).

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-gift-pact.json \
  --output /tmp/ai-hive-gift-pact.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_gift_pact_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-gift-pact-private"
python -m unittest test_ai_hive_gift_pact_reference
```

Original binaries and raw screenshots stay private.
