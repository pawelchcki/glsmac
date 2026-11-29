# Alien Crossfire research and automatic Workshop designs

Two isolated runs use the pinned GOG Alien Crossfire 2.0 `terranx.exe`.
The fixture starts with the seven original factions on a synthetic flat arid
40 × 80 map, Gaians on Citizen and starting Ecology. The existing original RNG
fixture sets seed 1 before leader confirmation. The only private faction-file
change appends `RESEARCH, 12` to the Gaian bonus record. The recorder keeps both
source hashes, checks technology ownership in the running game and sets
directed research through the original Customize Rules control. The game
performs all research, design generation, obsolescence, and quote calculations
during ordinary original turns.

| Checkpoint | Observed response |
| --- | --- |
| Basic Preferences | Design units automatically and Auto-prune obsolete units start checked. Turning off Design units automatically in the form and pressing Cancel restores the checked value on reopen. The actual research run retains both stock checks. |
| MY2101, Applied Physics selected | Gaian ownership contains Ecology. Weapon offers show Hand Weapons, Colony Module and Terraforming Unit. Gaia's Landing has Formers selected and an empty waiting queue. |
| MY2105, Applied Physics breakthrough | The discovery names Laser (2), and the original first-research monument offers Back and Close. The Weapon picker adds Laser at the same previously unavailable position. The empty slot's draft switches from Scout Infantry at 8 minerals to Laser Squad at 16, while the active prototype table and city production offers stay as before. |
| MY2106, Doctrine: Mobility breakthrough | The discovery names Speeder (2). At this modal the native table already includes prototyped Recon Rover and Scout Rover in Gaian slots 64 and 65, and marks Unity Mining Laser slot 20 obsolete for the Gaians. |
| Operations Director proposal | The original asks whether to show the new designs and focuses No. The trace focuses Yes, returns focus to No and confirms it. Both proposed designs remain in the committed roster. |
| MY2106, inspect the new designs and open city production | The Workshop displays both newly committed rows and quotes each at 16 minerals. Gaia's Landing offers Recon Rover and Scout Rover for two turns, and adds the Command Center facility, with Formers still selected. Cancel preserves current Formers and the empty waiting queue. |

Locations use half-open rectangles in the 1024 × 768 viewport, with the origin
at the top left. The trace measures the Preferences controls, research cards,
two breakthroughs, proposal choices, monument navigation, Workshop cards and controls, Weapon
picker, and city production offers and focus. It captures the original
all-player faction, technology, base and unit tables at each checkpoint. The
prototype table includes the obsolete bit for the Gaian side. Scope ends on
MY2106 with both automatic options enabled and Formers still in production.
The affirmative proposal response and later Rover production remain open
coverage. Live screenshots and modified original files remain private.

Run the asset-free checks with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_research_auto_design.py`.
The original recorder takes `--assets`, `--wine` and a private `--artifacts`
directory. Use `compare.py record --repeat 2 --jobs 2` with the declared case
and `SMAC_UI_WINDOWS_PYTHON_ROOT` for the original Windows reader.

[Declared case](cases/design-workshop-research-auto-design.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-research-auto-design.json)
