# Stock faction social ratings and switching quotes

`economy.stock_social_ratings_and_upheaval.v1` asks what ratings a faction would
have under four proposed policies and how many energy credits the original
upheaval helper quotes for the switch. Each of the fourteen base and expansion
factions has a case for every one of the 256 proposals. Another 120 cases
isolate the switching quote for the Gaians and Caretakers over both controller
types, six difficulty settings and zero through four changes.

## Inputs

* `faction` identifies the stock source profile. Original-roster slots 1–7
  are `gaians, hive, univ, morgan, spartans, believe, peace`; expansion-roster
  slots 1–7 are `cyborg, pirates, drone, angels, fungboy, caretake, usurper`.
* `current` and `proposed` contain four model indices each in the order shown
  below. Each index can range independently from zero through three.
* `human` selects human or computer control of the occupied slot.
* `difficulty` is the faction's integer difficulty setting, from Citizen (0)
  through Transcend (5).

| Category | 0 | 1 | 2 | 3 |
| --- | --- | --- | --- | --- |
| Politics | Frontier | Police State | Democratic | Fundamentalist |
| Economics | Simple | Free Market | Planned | Green |
| Values | Survival | Power | Knowledge | Wealth |
| Future Society | None | Cybernetic | Eudaimonic | Thought Control |

## Original observations

`innate_ratings` contains the eleven signed rating points initialized by the
original faction-modifier helper. `ratings` contains the eleven signed net
rating points written for the proposed models. The keys are `economy`, `effic`,
`support`, `talent`, `morale`, `police`, `growth`, `planet`, `probe`,
`industry`, and `research`. These are faction-scale ratings, including the
TALENT social rating. Base citizen counts are outside this contract.
`upheaval_credits` is the quoted integer energy cost before any treasury,
already-paid or confirmation logic.

Each case calls three complete functions from the pinned GOG SMAX 2.0
`terranx.exe`. The output of `compute_faction_modifiers` initializes the innate
rating block for `social_calc`. Its map dependency `has_temple` traverses an
empty two-by-two map. The four social-rating project locations are unbuilt.
`social_upheaval` receives the proposed vector and reads the current vector
and controller from the fixture. Every call starts in a fresh guarded emulator.
Each writable output is read from the original function's destination. The
adapter records the entry addresses and exclusive ends in the evidence metadata.

The original executable and its neighboring `alphax.txt` and fourteen faction
text files must match the pinned hashes. The adapter loads the stock policy
effects, SOCIAL, IMMUNITY, IMPUNITY and ALIEN inputs from those files at
recording time. The switch is hypothetical, including when a policy is locked,
opposed or unaffordable. The scope excludes policy availability, turn
activation, UI interactions, base-level effects, landmarks, built projects,
custom rule sets, simultaneous actors and classic `terran.exe`.

Regenerate the cases with `python3 tools/behavior-tests/generate_economy_social.py`.
For a new recording, invoke the adapter with `--exe /path/to/terranx.exe` through
`compare.py record --repeat 2 --timeout 600` and select a fresh output path.
