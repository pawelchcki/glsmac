# Incoming Hive demand for technology in exchange for Blood Truce

The original GOG *Sid Meier’s Alien Crossfire* 2.0 executable reaches this exchange in MY2101 on the verified Gaian first-contact map. The Gaian Scout takes the original step from [19, 67] to [19, 69] beside the declared hidden Hive Scout at [19, 71]. The ordinary encounter opens Channel 10 from Yang. Both alternatives first reproduce the three accepted incoming-contact checkpoints. After the incoming prompt has opened and before its acceptance, the fixture declares reciprocal Gaian–Hive Vendetta by setting the two directed words from zero to 0x10. The recorder reobserves the same incoming prompt and verifies the exact native readback across all players. Technology, energy, faction disposition, actors and map remain as observed at original contact.

The Gaian opens the channel, dismisses the greeting and declines Yang’s first proposal to barter Doctrine: Loyalty for Centauri Ecology. Yang then asks for Centauri Ecology to end the Vendetta and threatens destruction. The original shows three choices at this stage. The two recordings differ in the response to this demand.

| Original checkpoint | Transmit Centauri Ecology | Reject Yang’s demand |
| --- | --- | --- |
| Blood Truce still pending | Hive [43] becomes [6,43]. Both directed words are 0x05000010. | Hive keeps [43]. Yang instead offers to make amends with Blood Truce, with both words still 0x10. |
| Accept the original Blood Truce | 0x05000204 in both directions. The HUD paints TRUCE. | 0x00000204 in both directions. The HUD paints TRUCE. |
| Decline the subsequent Treaty and close the original call | 0xCD01020C in both directions. Yang’s Commlink row paints TRUCE. | 0xC801020C in both directions. Yang’s Commlink row paints TRUCE. |

The Centauri Ecology ownership byte changes from 0x02 to 0x06 on the transmit branch before the separate Blood Truce response. The Gaian owns technology 6 throughout and both treasuries stay 11 and 10. Every checkpoint compares the seven factions’ units, bases, research, treasuries and directed relationship data. The map census retains its seven visible tile counts [22,22,21,21,21,21,21], exact nonzero visibility groups, base intelligence and digest of the other tile fields. The original year stays MY2101.

Measured 1024×768 desktop coordinates distinguish native registry rectangles and visibility from rendered frames, text and highlight. The portrait root is [178,105,878,555] and its native active choice list is [211,304,811,489] in half-open viewport pixels. The first two painted demand rows are [211,305,808,325] and [211,327,808,347]. The painted V'DTTA abbreviation is aligned with the live Vendetta words. Both branches capture the distinct truce choices, ensuing truce announcement, Treaty refusal and final painted Commlink status against their registered native controls.

The read-only hardware observer records the original encounter, original communication entry and both directed status-word writes. The declared host-side writes have independent immediate readback. The watched native chronology includes intermediate status words between settled screens. Their additional bits, why Yang offers a free Blood Truce after being refused, the declined Blood Truce responses, later turn behavior, other technologies and other opponents remain outside this observation.

## Repeat the original recording

Use the original assets and pinned 32-bit Windows helper runtime required by the first-contact recorder. Run from the repository root. Set the asset, Wine, helper and private artifact paths for the local environment.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/first-contact-tech-for-truce.json \
  --command "python tools/behavior-tests/state_trace/first_contact_tech_for_truce_original.py --assets $SMAC_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output "$SMAC_PRIVATE_ARTIFACTS/first-contact-tech-for-truce.json" \
  --timeout 600 --repeat 2 --jobs 2
```
