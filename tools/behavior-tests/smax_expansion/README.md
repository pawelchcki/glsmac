# Alien Crossfire faction and expansion mechanics

Five suites preserve **8,726 distinct cases** executed against the unmodified GOG Alien Crossfire 2.0 `terranx.exe`. Each checked-in observation was produced by `compare.py record --repeat 2`. A third independent original execution matched every stored output. The [standalone reference catalog](reference-catalog.json) pairs each input file with its recording.

| Contract | Cases | What the original executable supplied |
| --- | ---: | --- |
| [Progenitor rules](alien.md) | 1,923 | Active and undersized Subspace Generators and permission to convene the Council, for all seven playable factions |
| [Expansion faction rules](factions.md) | 2,552 | Effective abilities and Nethack probe enhancements (926), five citizen-mood rows and final base counts (760), [technology sharing (370) and conquest rewards (496)](faction-tech.md) |
| [Native lifeforms](native.md) | 2,184 | Wild lifecycle grades (720), Fungal Tower grades on supplied terrain (712), and artillery eligibility in two sea modes (752) |
| [Manifold Nexus](nexus.md) | 634 | Control, PLANET and RESEARCH for every playable faction, including multiple centers, visibility, landmark codes and all seven-slot ALIEN masks |
| [Projects and facilities](projects.md) | 1,433 | Four base-energy checkpoints and the Energy Bank and Aerospace Complex redundancy predicates across project sites and owners |

At a visible Nexus, the paired records show a human slot gaining one PLANET point and a Progenitor slot gaining one PLANET and one RESEARCH point. The ability records distinguish an installed Marine Detachment from the Pirates' Adaptive Doctrine unlock. The technology-sharing records expose both the owner count and the arguments of a pending acquisition call. The conquest records capture the original research balance on the alternative credit path.

## Recording and scope

The executable SHA-256 is `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` (3,084,288 bytes). Recording used Python 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26, on harness base revision `7bbad617f36cb544bff249528ed7d7b80f79ae82`. The adapters use the shared executable size, digest and PE-layout checks. Optional reference modules are imported after the digest check. Each recording includes its input and case fingerprints, executable digest, emulator version and adapter provenance.

Each case supplies fresh synthetic machine and game state. Callable predicates return through their original code. Energy and technology operations with intermediate checkpoints name their exact entry and stop conditions in the contracts. In particular, a pending technology award records the arguments on the original stack. The actual award, technology choice and player-facing dialogue remain outside that result.

Other boundaries include generator victory adjudication, naval boarding, Battle Ogre repair, resonance combat strength, payload detonation, landmark generation and orbital or drop deployment. Existing [combat](../combat/), [world rules](../world_rules/), [economic](../economy/) and [diplomacy](../diplomacy_probe/) evidence covers related contracts separately. The tower suite supplies detonation history as input.

The native and WASM candidate adapters each reported 8,726 unsupported cases, zero mismatches and zero errors. Their contract dispatchers do not implement these operations. The standalone catalog passes the reference audit. Repository-wide registration still requires adding it to the explicit catalog list in `test_audit.py`.

## Verify with system Python

From the repository root, these checks require only the checkout and Python's standard library.

```sh
PYTHONPATH=tools/behavior-tests python3 -m unittest discover \
  -s tools/behavior-tests -p 'test_smax_expansion_*_original.py' -v
python3 tools/behavior-tests/audit.py \
  --catalog tools/behavior-tests/smax_expansion/reference-catalog.json --validate-only
```

## Reproduce a recording

Set `topic` to `alien`, `factions`, `native`, `nexus` or `projects`. The generator reproduces the checked-in cases. The recorder writes to an unused path and the last command compares a fresh original execution with the checked-in record.

```sh
topic=factions
exe=/path/to/terranx.exe
export PYTHONPATH=tools/behavior-tests
python="$PYTHONPATH/.venv/bin/python"
cases="$PYTHONPATH/cases/smax-expansion-$topic.json"
record="$PYTHONPATH/observations/smacx-gog-2.0-smax-expansion-$topic.json"
command="$python -m smax_expansion.${topic}_original --exe \"$exe\""
python3 "$PYTHONPATH/generate_smax_expansion_$topic.py"
"$python" "$PYTHONPATH/compare.py" record --repeat 2 --timeout 400 \
  --cases "$cases" --command "$command" --output "/tmp/smax-expansion-$topic-repeat2.json"
"$python" "$PYTHONPATH/compare.py" compare --timeout 400 \
  --cases "$cases" --command "$command" --reference "$record"
```
