# Alien Crossfire diplomacy and technology traces

Five original-only suites contain 10,524 distinct fixtures covering diplomatic state changes, negotiation terms, probe actions, research and Council decisions. Each case starts from synthetic inputs and executes the fingerprinted GOG Alien Crossfire 2.0 `terranx.exe`. The catalog pairs each input file with its independent repeat-2 recording. [Reference catalog](reference-catalog.json)

Running each suite twice more in reverse case order reproduced all 10,524 outputs by case ID.

| Suite | Cases | Observed behavior |
| --- | ---: | --- |
| [Treaties and communication](treaty.md) | 2,626 | Directed treaty and agenda changes, truce negotiation, surrender evaluation, speaking invitations, refused-demand escalation and third-party pact intervention |
| [Trade, loans and energy gifts](trade.md) | 2,252 | Ranked technology offers, negotiation gates, posted prices, loan decisions and ledgers, energy transfers and per-faction map knowledge |
| [Probe missions](probe.md) | 1,409 | Field-unit subversion quotes and immunities, ordered base action menus and preliminary tech-theft candidates |
| [Technology acquisition](acquisition.md) | 1,413 | Recursive Datalinks and faction-share grants, first-discovery bonuses, research overflow and deferral, blind choices and Progenitor setup grants |
| [Planetary Council](council.md) | 2,824 | Proposal lists, post-selection cooldowns, AI preferences and ballots for all seven factions, and energy or technology terms for buying votes |

The GOG executable has SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. The reference environment used Python 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26, on harness base `1a753a6d57e504586bd0053f03217d5327bafa81`. The adapters use the existing PE loader, which checks the fingerprint before importing either optional dependency. Each record includes adapter, runner and runtime hashes. Contracts identify the exact function or observation boundary and which interface services the fixture supplies.

## Verify the checked-in evidence

Run from the repository root with system Python. Neither step requires the executable, Unicorn or pefile.

```sh
b=tools/behavior-tests
PYTHONPATH="$b" python3 -m unittest discover -s "$b" -p 'test_diplomacy_deep_*_original.py' -v
python3 "$b/audit.py" --catalog "$b/diplomacy_deep/reference-catalog.json" --validate-only
```

## Reproduce a recording

Set `topic` to `treaty`, `trade`, `probe`, `acquisition` or `council`. Supply the pinned executable locally. This example writes a new record in a fresh temporary directory and then compares another original execution to the checked-in record.

```sh
topic=trade
exe=/path/to/terranx.exe
export PYTHONPATH=tools/behavior-tests
python="$PYTHONPATH/.venv/bin/python"
cases="$PYTHONPATH/cases/diplomacy-deep-$topic.json"
record="$PYTHONPATH/observations/smacx-gog-2.0-diplomacy-deep-$topic.json"
runner="$python -m diplomacy_deep.${topic}_original --exe \"$exe\""
scratch=$(mktemp -d)
"$python" "$PYTHONPATH/compare.py" record --repeat 2 --timeout 400 \
  --cases "$cases" --command "$runner" --output "$scratch/$topic.json"
"$python" "$PYTHONPATH/compare.py" compare --timeout 400 \
  --cases "$cases" --reference "$record" --command "$runner"
```

The neighboring diplomacy suite covers base mind-control prices, election weights, friction, morale and atrocities. Its evidence remains available separately. [Earlier diplomacy and probe contracts](../diplomacy_probe/README.md)

Native and WASM replay currently report these contracts as unsupported. The repository-wide registration test enumerates catalogs explicitly and fails until its integration list includes this standalone catalog.
