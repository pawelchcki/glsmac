# Classic Workshop Upgrade for two Scout Patrols

Two fresh GOG classic `terran.exe` runs match the stable state of the
[Laser Squad production route](classic-workshop-laser-production.md).
The inherited Applied Physics fixture and observed two-mineral starting
city give one completed Laser Squad and the original Scout. The recorder
adds a reverse-verified 200-credit bonus only to its private Gaian faction
source and verifies a starting balance of at least 200 in the original HUD.
Every subsequent purchase, production change, turn, and upgrade uses the
original controls.

| Input | Observed response |
| --- | --- |
| Select the basic Scout design and choose Upgrade | The Operations Director quotes 30 credits for the single Scout. The default decline preserves the selected design and the balance. |
| Select Scout Patrol in city production, then Hurry | The original offers full payment of 44 credits. Selecting it and pressing OK deducts 44, and the city estimate changes from five turns to zero. |
| End the turn normally | In Mission Year 2104, the build notice names Scout Patrol. Gaia's Landing has two Scout cards beside the completed Laser Squad. The basic Scout design displays 2 active and 1 in production. |
| Request the bulk upgrade, then decline | The quote names all obsolete Scout Patrols and asks for 60 credits. Decline preserves both Scouts. Reopening gives the same default focus and quote. |
| Choose the affirmative reply and press OK | The original deducts 60 credits. The two 1-1-1 cards become 2-1-1 Laser Squad cards alongside the existing 2-1-1 Laser. The selected unit keeps the Independent and one-move captions. |
| Close the Workshop and inspect the city | The city shows Laser Squad and nine turns remaining with all eight waiting rows empty. Laser Squad is focused in the production picker. The basic Scout Patrol offer stays available. |
| Reopen the Workshop and select Laser Squad | The Workshop still displays 3 active and 0 in production. The preceding city and picker report Laser Squad as the current project. |

The recorder measures the Workshop controls and usage fields, both upgrade
quotes, the Hurry payment, the turn warning, build notice, stack cards, active
unit and city controls, and the production picker. Bounds are half-open
1024 × 768 viewport pixels from the top-left. It verifies the actual numeric
treasury before and after each purchase within a run. Generated starting
balances and city income vary across runs. The public projection retains the
exact observed charges and the measured reserve glyph rows. Animated
miniatures are observed within their measured card and HUD containers.

The trace observes rendered original state. Native unit IDs, absolute generated
map positions, additional cities, nonempty queues, and later production
remain outside the case. Original screenshots stay private.

[Declared input](cases/classic-workshop-bulk-upgrade.json) ·
[Original observations](observations/smac-gog-classic-workshop-bulk-upgrade.json)
