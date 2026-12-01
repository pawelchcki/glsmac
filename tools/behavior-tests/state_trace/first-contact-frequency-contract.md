# Original Hive sale of the University commlink frequency

The original SMACX GOG 2.0.2 game opens this AI offer during the incoming Hive call in MY2101. The seeded 40×80 arid opening and private Hive Scout placement match the existing first-contact trace. Before the Gaian Scout moves from (19, 67) to (19, 69), the fixture changes only the two Hive–University directed contact words from 0 to 8. The Gaians start without the University frequency and with their original 11 energy credits.

After the greeting, Yang offers to share Zakharov’s frequency for 10 credits. Refusal is the default. Moving focus to purchase leaves all observed faction, research, actor, map and diplomacy records unchanged. Confirming purchase transfers 10 credits from the Gaians to the Hive (11 → 1 and 10 → 20) and changes the two Gaian–University contact words from 0 to 8. The two Gaian–Hive words become `0x01000000` and the Hive's observed friction toward the Gaians changes from 7 to 6 at the same checkpoint. Confirming refusal leaves all measured faction and diplomacy fields unchanged across the reply. Both responses reach the separate Centauri Ecology–Doctrine: Loyalty barter offer with ownership of those technologies unchanged. Declining the later offers and ending the call returns to the same-year map and clears the recorded encounter coordinate. Reopening Commlink shows Yang in both routes and a second entry for Zakharov only after purchase.

The capture reads all seven factions, base and unit slots and coordinates, directed relationships, research and the terrain and visibility census across 1,600 map records. It measures the portrait frame, body text, both frequency choices, their visible highlight, the acknowledgment control, registered widget geometry, and focus in unscaled 1024×768 viewport pixels. Native encounter events identify both actors and the trigger tile and watch the Gaian–Hive words. The treasury and University contact transitions are independently read at settled checkpoints. The AI’s scoring and the order of individual commerce writes remain unobserved.

Run from `tools/behavior-tests` with the original data and the isolated Wine/Python runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/first-contact-frequency.json \
  --output /tmp/first-contact-frequency.json --repeat 2 --jobs 1 --timeout 600 \
  --command "python -m state_trace.first_contact_frequency_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/first-contact-frequency-private"
python -m unittest test_first_contact_frequency_reference
```

Original binaries, game data, and raw capture artifacts stay private.
