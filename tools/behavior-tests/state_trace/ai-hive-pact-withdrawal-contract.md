# Original Hive Scout withdrawal at Pact dissolution

The original GOG SMACX 2.0 game follows the verified seeded Pact and map-sharing route through live further business. It compares the later original dissolution controls, dialogs and directed diplomacy fields with the accepted unexposed case. [Original Pact cancellation and retention](ai-hive-cancel-pact-contract.md)

The additional declared input places the existing Hive Scout in native slot 1 at unoccupied land tile [18, 66]. The game observation verifies that the target is in Gaian territory and belongs to both factions' known map. The Scout starts at the Hive capital [1, 3]. The fixture changes the Scout position, clears the source vehicle-present flag, and sets the target vehicle-present flag and faction occupancy nibble. The recorder checks every write directly and records the resulting state before any new input. Territorial owners and visibility remain as observed in the original.

| First observed checkpoint | Scout position | Original change |
| --- | --- | --- |
| Exposure readback | [18, 66] | Declared placement inside Gaian territory |
| Original Hive dissolution reply | [18, 66] | Both relationship words become Treaty 0x0000020E |
| Operations Director notice | [1, 3] | Same original slot returns to Hive capital, the Gaian vehicle-present flag clears, and native occupant nibble 2 remains |
| Returned map | [1, 3] | Scout, shared knowledge, and vacated tile fields persist |

The original Scout survives in the same slot. The original trajectory between the settled reply and notice is outside the observation granularity. At the vacated tile the occupant nibble is a retained native field. The checked vehicle-present flag has cleared and the tracked unit is absent at that position. Both affected tiles retain visibility mask 6, the unit's independent native visibility byte stays 0, and the complete tile and capital knowledge remains shared. All seven players, seven units, seven bases, their projected states, and the other 1,598 tile rows are checked. The operations notice and its native acknowledgment are measured in the same unscaled 1024 × 768 top-left viewport. Measurements use half-open bounds. World tile coordinates are separate.

This trace covers the declared single Scout and its original withdrawal into one Hive capital. A natural approach across the border, cases with multiple possible destinations or units, intermediate native instructions, per-frame sprite visibility, and audio remain outside the capture.

## Re-record

Run from tools/behavior-tests with a licensed GOG SMACX 2.0 installation. [Original capture dependencies](ai-opening-contract.md#capture)

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-pact-withdrawal.json \
  --output /tmp/ai-hive-pact-withdrawal.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_pact_withdrawal_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-pact-withdrawal-private"
python -m unittest test_ai_hive_pact_withdrawal_reference
```

Original binaries and raw screenshots stay private.
