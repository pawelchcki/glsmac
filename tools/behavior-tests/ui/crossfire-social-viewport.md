# Original Alien Crossfire Social Engineering at 800×600

Two fresh Alien Crossfire sessions open Social Engineering from the seeded
Gaian map. The first opening presents the original tour. Continue reveals
four policy rows, ten painted Gaian society ratings, effects, three energy
allocations and the OK, Reset and Cancel footer.

| Checkpoint | Economy / Psych / Labs | Labs lock |
| --- | --- | --- |
| First opening | 50 / 0 / 50 | Off |
| Lock Labs and increase Psych | 40 / 10 / 50 | On |
| Cancel and reopen | 50 / 0 / 50 | On |
| Increase Psych, then Reset | 50 / 0 / 50 | On |
| Increase Psych after Reset | 30 / 20 / 50 | On |
| OK and reopen | 30 / 20 / 50 | On |

The 13 checkpoints include 1,097 painted viewport rectangles, 252
registered client rectangles, 252 registered local rectangles and 14
native actor points. The painted Labs lock occupies [366, 571, 390, 585].
The registry records its local and client positions, and the native lock
bit matches the paint at the sampled checkpoints. The original client
rectangle for the Social window extends to x833. The painted frame fits
within the 800-pixel viewport. Rectangles use exclusive right and bottom
edges.

Each checkpoint reads all seven players' allocation values. The adapter
also verifies the full observed opening world and each faction's Social
Engineering models, ratings and treasury throughout the interaction. The
ten painted rows and the eleven native rating slots are recorded in
their respective orders. The trace covers this seeded opening and the
listed controls. Raw screenshots remain private.

[Case](cases/crossfire-social-viewport.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-social-viewport.json)

## Re-record

Use the original assets and Windows Python helper described in the
[original map preferences route](crossfire-game-map-preferences.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-social-viewport.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_social_viewport_original.py --assets /path/to/original --wine /path/to/wine --artifacts /tmp/smac-crossfire-compact-social-raw' \
  --output /tmp/smac-crossfire-compact-social.json --repeat 2 --jobs 1 --timeout 600
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_social_viewport.py'
```
