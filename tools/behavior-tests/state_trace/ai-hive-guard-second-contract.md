# Original Hive capital and Scout on the second round

Both cases reproduce their full original first-round [Hive capital trace](ai-hive-capital-guard-contract.md)
through MY2102. They retain the original Gaian Scout at Gaia's Landing and
the two directed Gaian–Hive relationship words. Commlink alone reads 8
in each direction. Commlink with Vendetta reads 24. The human takes
one more ordinary End Turn with the established Hold context. No further
fixture fields change. The new record retains both settled endpoints.

With Vendetta, the Hive Scout enters second-round upkeep at (1,3) with the
previous order 2 and three movement thirds spent. It reaches the verified
faction dispatch with order 2 and the spent counter reset to zero. The
original Scout call runs and returns at the same tile with order 2 and
all three movement thirds spent again. Production keeps Scout Patrol
queued and takes the capital from six to seven minerals.

With Commlink only, the second-round production call starts with Colony
Pod and six minerals. The first selector and commit are nested within
that production call. Selection and commit entry see seven minerals and
Colony Pod. Commit receives Scout Patrol and returns with six minerals
and Scout Patrol queued. The enclosing production call returns with that
same project and stock. A second selector and commit follow outside
production and retain both. At faction dispatch and original Scout
entry, the same Scout at (3,3) now has raw order 24 and zero spent
movement. It returns at (4,2) with order 0 and three thirds spent.
The sources of order 24 and the mineral change within the commit remain
outside this capture.

The original call scope binds the Hive and its capital through the
known caller and matching return stacks. The settled all-player pair
also retains the Hive reserve of 10 versus 11 credits, University
research target 32 versus 3 with the previously observed technology
ownership difference, and Peacekeeper target 6 versus 4. This route
does not identify the causes of those additional treasury and research
differences.

Every original player, unit, city, treasury, research projection and
directed status field is retained. The terrain record observes 1,600
tiles with differences both from the original map and across the second
round. The Hive Scout has no Gaian visibility in either endpoint. Its
position is native. The original viewport independently supplies the
Gaia's Landing, Turn Complete and Mission Year glyph locations in
1024×768 top-left pixels with half-open bounds. Native coordinates
and movement thirds retain the original units.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-guard-second.json \
  --output /tmp/ai-hive-guard-second.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_guard_second_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-guard-second-private"
python -m unittest test_ai_hive_guard_second_reference
```

Original binaries, raw events and screenshots stay private.
