# Planetary events and game rules in Alien Crossfire

Five suites contain **16,267 distinct fixtures** for the unmodified GOG Alien Crossfire 2.0 executable. Each observation was recorded by executing original x86 instructions twice in independent adapter processes. Fresh original replay matched every recorded output. The [standalone reference catalog](reference-catalog.json) pairs the inputs and observations.

| Contract | Cases | What the original supplied |
| --- | ---: | --- |
| [Native capture](native.md) | 1,720 | Eligibility, seeded random draws, agitation and capture failure, and ownership, morale, movement and home base for transferred stacks |
| [Ecology and climate](climate.md) | 3,144 | Bloom search and native spawn requests, vehicle-slot reservation, warming escalation, Council ice-cap and shade schedules, shoreline mutations, seven faction visibility masks and husk credits |
| [Unity pods, monoliths and artifacts](pods.md) | 2,954 | Monolith upgrade interest, land/sea pod artifact fallback, Network Node and Universal Translator linkage, project mineral credits, technology-leap validity and seeded artifact award selection |
| [Rules, victory and events](rules.md) | 4,793 | Mission and retirement years, Iron Man scoring, whole-market quotes, Supreme Leader votes, economic victory, transcendence predicates, and all 22 random-event selection indices |
| [Stacks, designs and tile interactions](stacks.md) | 3,656 | Reciprocal stack links and tile flags across lift/drop, unit and component counts, sensor sources, coastal design availability, Former action availability and AI site selection |

Some endpoints matter when using these records. The spawning checkpoint reaches the original vehicle-slot reservation. The artifact technology checkpoint captures the chosen award before the acquisition call. The event index precedes its effects. The contracts give the entry, stop, supplied state, units and exclusions for each operation. Earlier steps already have evidence for [base eco-damage production](../economy/economy-ecology-contract.md), [native lifecycle and artillery](../smax_expansion/native.md), [monolith tile yields](../world_rules/world-yields-contract.md) and [pod placement](../ai_mapgen/map.md).

## Provenance and verification

The executable has size 3,084,288 bytes and SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. The adapters fingerprint it before loading optional PE or Unicorn dependencies. The recorder ran under Python 3.13.12 with Unicorn 2.1.4 and pefile 2024.8.26, using the harness at base revision `3fe77c017ecf1fa6bf679f03bfc84f0a67c880d5`. Each suite records a fingerprint for its request, individual inputs, and adapter sources. The public tests verify the complete observation arrays and specific decision boundaries with standard-library Python.

From the repository root, run the asset-free tests and the catalog integrity check with system Python.

```sh
h=tools/behavior-tests
PYTHONPATH="$h" python3 -m unittest discover -s "$h" -p 'test_planet_events_*_original.py' -v
python3 "$h/audit.py" --catalog "$h/planet_events/reference-catalog.json" \
  --validate-only --report /tmp/planet-events-audit.json
```

The native and WASM candidate dispatchers each reported all 16,267 cases as unsupported. The repository-wide registration test enumerates catalogs explicitly and omits this standalone catalog. It flags the five new evidence pairs. The standalone catalog passes integrity validation.

## Reproduce an original recording

Set `topic` to `native`, `climate`, `pods`, `rules` or `stacks`. Each top-level generator writes its complete suite. The example writes a new capture to an unused path and compares a fresh execution against the checked-in record.

```sh
topic=rules
exe=/path/to/terranx.exe
h=tools/behavior-tests
export PYTHONPATH="$h"
python="$h/.venv/bin/python"
cases="$h/cases/planet-events-$topic.json"
record="$h/observations/smacx-gog-2.0-planet-events-$topic.json"
command="$python -m planet_events.${topic}_original --exe \"$exe\""
python3 "$h/generate_planet_events_$topic.py"
"$python" "$h/compare.py" record --repeat 2 --timeout 600 \
  --command "$command" --cases "$cases" --output "/tmp/planet-events-$topic-repeat2.json"
"$python" "$h/compare.py" compare --timeout 600 \
  --command "$command" --cases "$cases" --reference "$record"
```
