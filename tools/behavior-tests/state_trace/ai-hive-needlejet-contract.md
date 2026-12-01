# Original Hive Gun Penetrator flight

The original SMACX 2.0 game evaluates the visible Gaian Scout through its battle routine with option 0, then flies the Hive Gun Penetrator west through ten tiles before the University turn. Gaia’s Landing at (19, 67) stays Gaian and empty of units through MY2102. It does not appear in the six observed evaluations or ten flight destinations. The Scout at (21, 67) stays healthy.

The declared opening uses Citizen, seven factions, RNG seed 1 and the existing 40×80 flat arid map. The private original Hive faction source adds Doctrine: Air Power and an extra stock Scout Patrol. The original creates the Hive’s own Gun Penetrator design in slot 128. The recorder reads chassis 5, weapon 0, armor 0, reactor 1 and zero ability bits from the original design, along with air domain 2 and chassis speed 8. It verifies that the Hive has technologies 39 and 43. The human Scout moves east through the original map and is held at (21, 67). The fixture moves and converts the extra Hive Scout slot to the engine-generated aircraft at (19, 69), grants local tile and city visibility plus the Gaian Scout visibility marker to the Hive, and sets the two directed relationship words to 24. It verifies the exact fixture delta, including the untouched original Hive Scout and all remaining factions. The original end-turn control starts the turn.

The pinned Windows recorder observes the aircraft’s action entry and return, battle entry option and target, coordinate writes, and faction turn entry. The 113 events include six battle evaluations during the first action, ten complete destinations, 70 intermediate coordinate writes with at least one negative component, ten action entries, ten returns and seven faction turn entries. It sees zero committing battle entries. Each complete tile advances movement spent by 3 thirds, ending at (8, 60) with 30 thirds spent, damage 0 and order code 24. The other five evaluations match the recorded rival actor positions. Their visibility to the Hive is unknown.

Three checkpoints record all seven factions’ treasuries, cities, researchers, actors and directed diplomacy, with local tile records and a digest for the other tiles. The original camera remains centered on (19, 67). Captured 1024×768 viewport glyphs locate Gaia’s Landing, Turn Complete and the mission year. Native coordinates identify the aircraft path. The recorder does not observe intermediate flight paint, hidden targeting preferences, the reason for the spent movement value, or later flight and landing behavior.

Run two independent originals with the pinned game and Windows Python helper. Place recorder artifacts in a private directory.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-hive-needlejet.json \
  --command "python tools/behavior-tests/state_trace/ai_hive_needlejet_original.py --assets $SMAC_ORIGINAL_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output tools/behavior-tests/state_trace/observations/smacx-gog-2.0-ai-hive-needlejet.json \
  --repeat 2 --jobs 1 --timeout 600
```
