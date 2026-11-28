# Original Social Engineering energy allocation

This [route](cases/social-energy-allocation.json) uses the funded Doctrine:
Loyalty profile, seed 1 and the original seven-player opening at MY2101.

| Original action | Economy | Psych | Labs | Labs lock |
| --- | ---: | ---: | ---: | --- |
| Open Social Engineering | 50% | 0% | 50% | Off |
| Lock Labs | 50% | 0% | 50% | On |
| Increase Psych | 40% | 10% | 50% | On |
| Reset | 50% | 0% | 50% | On |
| Increase Psych again | 30% | 20% | 50% | On |
| Cancel, then reopen | 50% | 0% | 50% | On |
| Increase Psych, click OK, then reopen | 40% | 10% | 50% | On |
| Unlock Labs and decrease Labs | 50% | 10% | 40% | Off |

The original writes the human allocation fields while the controls are open.
Reset and Cancel both restore the 50/0/50 native values. One Psych click after
Reset reaches 20% in both fresh runs. Reopening after Cancel restores the
one-click 10% result. The cause of the larger step after Reset is unobserved.
Cancel closes the allocation controls and keeps the Labs lock. OK keeps the
edited allocation when reopening.

The [record](observations/smacx-gog-2.0-social-energy-allocation.json) contains
13 checkpoints from each of two fresh matching runs. It measures all six arrows,
three locks, tracks, fills, percentage glyphs, arrow highlights and all 18
registered policy and footer buttons. The original painted extents agree with
the native control rectangles. On the closed map the three registered locks
are hidden and the six arrows leave the lower HUD registry. Native amounts
and rendered percentages agree. All six opponents' rates, all seven treasuries
and policies, the year, bases and units stay fixed. Coordinates are half-open
1024×768 viewport pixels.

This recording covers one starting player, one lock and two allocation arrows.
Other lock combinations, bounds, income and research consequences on later
turns, and disk persistence are outstanding.

From the repository root with the [original capture environment](../README.md#capture-or-compare-with-the-original), run the recording command below.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/social-energy-allocation.json \
  --command 'python3 tools/behavior-tests/ui/social_energy_allocation_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-allocation' \
  --output /tmp/smacx-gog-2.0-social-energy-allocation.json \
  --timeout 350 --repeat 2 --jobs 2
```

Asset-free checks use `python3 -m unittest test_social_energy_allocation` from
`tools/behavior-tests`.
