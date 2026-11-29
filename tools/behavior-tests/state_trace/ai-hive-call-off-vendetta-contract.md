# Original Hive Call Off Vendetta

Each original GOG SMACX 2.0 session repeats the verified seeded Citizen Treaty route. Four declared relationship words establish the third-party context. Gaia and University receive reciprocal Treaty words 0x0A. University→Hive starts at 0x18 in both branches. Hive→University starts at 0x18 or 0x58. This is the sole fixture difference. Every write is verified against its original prior value and native readback. [Original Hive Treaty acceptance](../ui/hive-treaty-acceptance.md)

After opening and canceling an original Proposal, the refreshed Further Business slate exposes Call Off Vendetta. The same original action sequence in both branches selects University from the measured one-row target list. Its native OK and Cancel are distinct and matched independently to their painted rectangles. During each reply the former two-button target dialog remains registered and hidden. The reply displays a full-width acknowledgment.

| Original checkpoint | Hive→University begins 0x18 | Hive→University begins 0x58 |
| --- | --- | --- |
| Confirm University | Yang pledges Truce. The directed pair reads [0x04000018, 0x18] while Vendetta is still present. | Yang cites an accepted payment and duty to fulfill a contract. The directed pair stays [0x58, 0x18]. |
| Acknowledge original reply | The directed pair changes to [0x0400000A, 0x0A], clearing Vendetta in both directions and removing the request from Further Business. | The directed pair stays [0x58, 0x18] and the request remains available. |
| Return to the map | The changed relationship persists. | Vendetta persists. |

The portrait reply says Truce. The settled raw words carry 0x2, the previously observed Treaty bit. The separate first-contact trace associates 0x4 with the rendered Truce status. [Treaty bit](../ui/hive-treaty-acceptance.md) · [Truce bit](first-contact.md)

Both calls preserve the all-player world, seven treasuries, actors, bases, research, and every retained map and capital visibility field. They share the same original target and control geometry before the reply. The native Hive-to-Gaia patience field moves from 0 to 1 on the refreshed menu and to 2 after the reply in both. The refusal describes payment. The capture declares a raw starting word and verifies the observed response without assigning a broader meaning to its extra bit or recording a payment transaction.

Rendered and registered geometry use unscaled 1024 × 768 top-left pixel coordinates and half-open bounds. The target list, choices, highlights, replies, portrait controls and map return are measured. Two fresh original games per branch must agree. Other targets, subsequent turns, troop movement outside the recorded conversation, internal AI scoring, timing and audio remain outside scope.

## Re-record

Run from tools/behavior-tests with a licensed GOG SMACX 2.0 installation. [Original capture dependencies](ai-opening-contract.md#capture)

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-call-off-vendetta.json \
  --output /tmp/ai-hive-call-off-vendetta.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_call_off_vendetta_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-call-off-vendetta-private"
python -m unittest test_ai_hive_call_off_vendetta_reference
```

Original binaries and raw screenshots stay private.
