# Classic Play-by-Email Dogpile turn-file transfer

Two sequential independent runs use the original Classic **Hotseat/Play-by-Email** transport and the shipped Dogpile scenario. Each matches 21 frozen [Dogpile setup checkpoints](classic-hotseat-dogpile.md) and records 18 handoff and file-transfer checkpoints. The original sender writes the file with Save and Exit. The original recipient uses a fresh game copy, Wine prefix and process. The recorder copies the intact save locally between them.

[Declared inputs](cases/classic-pbem-transfer.json) · [Original recorder](classic_pbem_transfer_original.py) · [Repeat-verified observations](observations/smac-gog-classic-pbem-transfer.json) · [Asset-free tests](../test_classic_pbem_transfer.py)

## Original behavior

- The Hive in MY2251 confirms an ordinary end turn through the warning about units with moves remaining. The covered **Next Player Turn** identifies Colonel Santiago of the Spartans. The form displays **Mission Year 0** with the map and campaign values hidden, matching the [original local round](classic-hotseat-dogpile-round.md).
- **Save and Exit** opens the game-root selector with the original `Scenario.SAV` draft. Cancel restores the same covered handoff. Reopening, entering the visible `saves` folder, typing `PBEM.SAV` and confirming writes a nonempty original save and exits the sender process.
- The recipient navigates Multiplayer → Hotseat/Play-by-Email → Load Multiplayer Game. The original selector highlights `PBEM.SAV`. OK opens the Spartan handoff directly. It again displays **Mission Year 0** and conceals the map and campaign values. The original save bytes remain intact through loading.
- Handoff OK opens the Spartan Speeder guide and reveals MY2251 with 486 credits. Close leaves the original movement and actor readouts visible. The selected Trained Chaos Speeder is at (8,48), and its home is Assassin's Redoubt. The pre-activation recipient world matches the saved covered sender world across all seven player slots, 21 cities and 64 units.
- Opening the Spartan turn resets the raw movement counters of three Spartan units from 3 to 0. One of those Formers also changes raw order from 0 to 24. All actor positions and the other measured native fields stay fixed across the observed activation.

| Original element | Measured viewport rectangle |
| --- | --- |
| Covered handoff form | [175, 259, 849, 468] |
| Save and Exit | [181, 474, 508, 494] |
| Handoff OK | [514, 474, 841, 494] |
| Save selector frame | [354, 154, 670, 546] |
| Hotseat/Play-by-Email transport | [271, 424, 751, 440] |
| Load selector selected file | [368, 239, 673, 255] |

Rectangles are half-open at 1024×768. Native positions use original 64×64 staggered map coordinates and 44-byte tile offsets. Raw saves, checksums, process identities and screenshots stay private. The case covers the local file-transfer and recipient turn controls. External delivery, network transport, password authentication, additional turns and cross-version transfer remain open.

## Reproduce

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the pinned original Classic executable, Wine and Tesseract.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-pbem-transfer.json \
  --command 'python3 tools/behavior-tests/ui/classic_pbem_transfer_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-pbem-transfer-raw' \
  --output /tmp/smac-gog-classic-pbem-transfer.json --timeout 550 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_pbem_transfer
```
