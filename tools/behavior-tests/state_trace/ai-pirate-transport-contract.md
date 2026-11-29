# Original Pirates Transport Foil deployment

The original Pirates keep their Transport Foil at Safe Haven (2, 76) through MY2105 when it starts there beside their Scout. With only the Foil’s starting tile changed to ocean shelf (1, 75), the original sails it west across the map seam through (39, 75) to Port Svensgaard (37, 75). The Scout stays at Safe Haven in both runs. The trace records no boarding of this Foil by that Scout.

Both cases use the original [Transport Foil construction route](ai-pirate-naval-contract.md) with Citizen, human Gaians, RNG seed 1, the 40×80 coastal ridge map and the original Nautilus Pirates in slot 7. The Pirates select the stock Foil project themselves. The existing declared mineral input raises that queued project from 1 to 29 minerals at MY2103, and the original turn produces the Foil. Before MY2104 ends, the recorder verifies Scout slot 7 and Foil slot 8 at Safe Haven with home slot 6. The original design has cargo capacity 2 and water domain 1. The offshore input relocates the Foil alone to a verified empty ocean shelf tile and updates its destination occupancy marker. The Scout retains the port’s vehicle occupancy, and the Foil’s two observed native order words remain (2, 76) before the AI turn. The recorder checks the entire native tile projection before and after this placement, with the original process stopped.

The native watch follows all rival turn entries, paired vehicle action entries and returns for both Pirates actors, Foil coordinate writes and writes to the Scout’s first order word. A prior original human cargo trace verifies that this word stores the vehicle link during boarded order code 1. In these two cases the Scout retains order code 2, first order word 2 and coordinate (2, 76). Its second word changes from 72 to 71 before its watched action. The watch records no write to the first word, and the observed pair never enters the known boarded state.

At Safe Haven, the Foil starts its first watched action at spent movement 0, returns 1 with spent movement 9 and order code 0, and remains on the same tile. The Scout’s action returns 1 in place with 3 spent movement thirds. The Foil’s next action returns 1 and leaves order code 24 at the same tile. The port case records 13 events and zero Foil coordinate writes.

In the offshore case, the Foil enters at (1, 75) with spent movement 0 and order words (2, 76). By the first coordinate write its order words are (37, 75). The path’s two changes of tile reach (39, 75) at 3 movement thirds and then (37, 75) at 6. The original also writes each starting tile back during those moves. The second moving action returns 0 at Port Svensgaard with spent movement 9 and order code 0. The Scout then acts in place and the Foil’s final action returns 1 with order code 24. The offshore case records 47 events including 32 Foil coordinate write events.

Three checkpoints per case capture all seven factions, research, directed diplomacy and treasury, nine actors, eight cities and the named original tile records. The original contour byte varies on some tiles outside those sites across independent boots. The out-of-scope digest covers all other columns of the existing native tile projection. Private diagnostics retain the complete projection, including contours, and the route’s named tile records retain their exact measured contours. Both visible map sequences hold the camera at Gaia’s Landing (13, 53). Measured viewport glyphs locate the city, its governor text, the Turn Complete control and the mission year. Native tile coordinates establish the offscreen Foil path. These captures observe no ship animation or painted cargo widget, and do not establish later boarding, unloading or internal route scoring.

Run the two cases twice using isolated original worlds and the pinned Windows Python helper. Keep the original runtime and artifacts in private directories.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-pirate-transport.json \
  --command "python tools/behavior-tests/state_trace/ai_pirate_transport_original.py --assets $SMAC_ORIGINAL_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output tools/behavior-tests/state_trace/observations/smacx-gog-2.0-ai-pirate-transport.json \
  --repeat 2 --jobs 1 --timeout 600
```
