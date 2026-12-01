# Original Hive Supply Crawler and receiving base

The original Hive moves a stock Supply Crawler from (1, 3) through (3, 3) to a farm and nutrient bonus at (5, 3). Each of the two tile changes spends three movement thirds. After arriving, the AI puts the Crawler into nutrient convoy order 3 during MY2103. The Crawler stays on the farm through MY2105 in both cases. With a home base, the next upkeep raises the Hive capital’s adjusted nutrient intake from 5 to 8 and its surplus from 3 to 6. The no-home Crawler follows the same route and takes the same order while its faction’s capital still receives adjusted intake 5 and surplus 3.

Both cases use the original seven-faction 40×80 farm/resource opening, Citizen, human Gaians and RNG seed 1. The private Hive faction source grants the original Industrial Automation technology and stock starting unit 5. The original creates the actor in slot 2 at its capital. The recorder verifies Infantry, Supply, Scout armor and reactor components [0, 20, 0, 1], a land domain and chassis speed 1. The map places the original starting cities on farm/mineral resources, with farms and nutrient resources on the route beyond the Hive capital. The home-bound case changes only this Crawler’s native home from -1 to the existing Hive base slot 1, with exact actor and settled world readback before End Turn. The no-home case keeps the original -1 value. Neither case writes the convoy order, path or resource result.

The original Convoy control was calibrated separately on an original player-controlled stock Crawler. The rendered nutrient option offered three nutrients per year. Selecting it through the original dialog set order and adjacent bytes to [3, 0, 0]. The AI turn writes the same values at (5, 3), after returning from its second movement. It retains its last two observed destination words, (5, 3). The main native observer reads the original action entry and return, position and order writes, and faction turn entry. Each case records 56 events across four ordinary turns, including 16 coordinate writes, four order writes, four paired Crawler actions and 28 faction turn entries.

The Hive capital’s ordinary nutrient intake remains 5 and its worked tile mask remains 3. At MY2104 both cases have 9 nutrients and 14 minerals stored. At MY2105 the home-bound case has 15 nutrients and the no-home case has 12. Both have 17 stored minerals. These observations cover one resource posting cycle. The recorder does not establish the internal selection score, the specific upkeep instruction that credits intake, or later convoy management.

Six checkpoints per case retain all seven factions, eight actors, seven cities, research, treasuries and directed relationships. The native camera stays at Gaia’s Landing (19, 67). The rendered city, mission year and Turn Complete glyphs are measured at the original 1024×768 viewport. The Crawler’s route stays outside that viewport and is observed through native coordinates, order and land records.

Run twice per case using fresh isolated original worlds and the pinned Windows Python helper. Keep original runtime files, screenshots and raw diagnostics private.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-supply-crawler.json \
  --command "python tools/behavior-tests/state_trace/ai_supply_crawler_original.py --assets $SMAC_ORIGINAL_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output tools/behavior-tests/state_trace/observations/smacx-gog-2.0-ai-supply-crawler.json \
  --repeat 2 --jobs 1 --timeout 600
```
