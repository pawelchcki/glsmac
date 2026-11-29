# Original Hive Pact cancellation and retention

Each original GOG SMACX 2.0 game repeats the seeded Gaian route through the live Pact and the full allied map sharing. All 18 prior checkpoints through Pact further business must match the existing record. The original reference fixture supplies the seed and known contact. Every later input is an original keyboard selection. [Original Hive Pact and map sharing](ai-hive-gift-pact-contract.md)

Both branches highlight Cancel Pact, then open the same two-choice confirmation. The default answer rescinds the declaration with a droids reply. The other branch highlights and confirms dissolution. That highlight leaves both native Pact words at 0x0100020F.

| Original checkpoint | Retain Pact | Dissolve Pact |
| --- | --- | --- |
| Native relationship at the reply | 0x0100020F in both directions | 0x0000020E in both directions with the original Treaty label |
| Original subsequent dialog | Hive reply and four further-business choices | Hive reply, Operations Director notice, then three further-business choices |
| Returned status words | 0x8900020F in both directions | 0x8800020E in both directions |
| Hive-to-Gaia patience field at return | 1 | 2 |

Both traces retain the exact shared tile and capital visibility, including all 1,600 tile masks and the raw per-faction trade-map words. The all-player projection preserves the seven factions, treasury and research fields, the technology gift, units, base locations, and every other observed relationship field. The Operations Director paints a notice about the removal of Hive units from Gaian territory. This starting scenario's observed unit roster and positions remain identical throughout the notice and closure. An actual removal or relocation requires a separate case with units in opposing territory.

The original unscaled 1024 × 768 viewport uses a top-left origin and half-open pixel bounds. The capture measures the original confirmation lines, registered list, both rows and highlight, continuation frames, acknowledgment controls, and restored Commlink control. The Operations Director notice uses a full-width painted message frame. Internal dialogue decisions, painting and audio timing, and later Treaty contact behavior remain outside scope.

## Re-record

Run from tools/behavior-tests with a licensed GOG SMACX 2.0 installation. [Original capture dependencies](ai-opening-contract.md#capture)

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-cancel-pact.json \
  --output /tmp/ai-hive-cancel-pact.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_cancel_pact_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-cancel-pact-private"
python -m unittest test_ai_hive_cancel_pact_reference
```

Original binaries and raw screenshots stay private.
