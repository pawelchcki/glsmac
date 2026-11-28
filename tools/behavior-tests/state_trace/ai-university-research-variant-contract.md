# Original University alternate research choices

Both original games use the seeded 40×80 flat-arid Citizen Gaian start.
They reproduce the entire settled all-player projections from the
[Hive first-round pair](ai-hive-capital-guard-contract.md) and
[second-round pair](ai-hive-guard-second-contract.md). The single fixture
difference is the bilateral Gaian–Hive Vendetta bit. Both cases share
Commlink. The two directed words read 8 or 24, respectively, after the
declared input. The fixture writes only those two words.
The player takes the same original two ordinary turns.

A separate technology observer reuses the existing verified
[University grant and selection hooks](ai-technology-contract.md).
Both variants grant Information Networks (2) at setup. In the first
ordinary round, the configured free advance calls its nested selector
with that technology already owned and zero labs. Commlink alone yields
Applied Physics (3). The Vendetta case yields Biogenetics (0). Each
original advance clears its transient target and writes University
ownership of the selected technology before returning. The GOG original
ownership table readback verifies that one corresponding bit changes.

In the second ordinary round, each University enters the actual
ongoing selector with an unset target and two accumulated labs. The
Commlink-only branch returns Planetary Networks (32). The Vendetta
branch returns Applied Physics (3). Each result remains the next target,
with unchanged ownership and lab balance. The four technology names
come from the loaded original definitions. The trace covers where the
paths diverge in the observed calls. Selector scoring, random draws and
any causal chain from the earlier Hive response remain unobserved.

Every checkpoint contains all seven factions, native cities, units,
treasuries and research state. It retains the independent University
city and Scout tile records and Gaian-visibility bits. These actors are
outside Gaian visibility. The Gaian camera and the measured original
Gaia's Landing, Turn Complete and Mission Year glyphs establish the
local viewport at each stable painted endpoint. Bounds are half-open
top-left viewport pixels at 1024×768.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-university-research-variant.json \
  --output /tmp/ai-university-research-variant.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_university_research_variant_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-university-research-variant-private"
python -m unittest test_ai_university_research_variant_reference
```

Original binaries, raw events and screenshots stay private.
