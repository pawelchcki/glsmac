# Unit design and upgrade cost observations

The GOG Alien Crossfire 2.0 executable supplied 951 ability-adjusted prototype
prices and 761 single-unit upgrade quotes. Each call starts with a fresh x86
machine. The only permitted data reads are the declared fixture and stack.
Original code computes the price. All design and component records are synthetic.

## Prototype prices

`unit.prototype_ability_cost.v1` returns `{"rows": integer}` from `proto_cost`
at `0x005A5A60`. One row is a production cost unit before map or faction
mineral factors. The return is a full integer and can exceed the range of a
stored unit cost byte.

| Input | Meaning and accepted values |
| --- | --- |
| `components.chassis_id`, `weapon_id`, `armor_id` | Synthetic table slots 0–8, 0–25, 0–13 respectively |
| `components.chassis_cost`, `weapon_cost`, `armor_cost` | Each integer 1–32 in component table cost units |
| `components.triad` | 0 land, 1 sea, 2 air |
| `components.missile`, `offense`, `weapon_mode`, `reactor` | Boolean missile flag, signed offense −1–127, weapon mode 0–14, reactor level 1–4 |
| `abilities` | Array of one or two selected ability records in ascending slot order |
| `abilities[].slot` | Distinct ability table slot 0–28, corresponding to its bit in the design ability mask |
| `abilities[].cost_code` | Synthetic signed integer table value −7–8. The seven negative selectors dispatch through the table in the pinned local image. |
| `abilities[].land_surcharge` | Boolean setting of the ability record’s land cost increase flag. Other ability rule flags are clear. |

The suite exercises all 29 single slots and all 406 unordered slot pairs.
Separate matrices vary the cost code, reactor, triad and land surcharge with
the remaining components fixed. Additional cases exercise paired zero and
variable codes, component extremes, sea and air weapon modes, and the 98/99
missile offense boundary. Selecting two slots with synthetic rules permits
controlled comparisons even for designs unavailable in the Workshop.

## Single-unit upgrade quotes

`unit.upgrade_energy_quote.v1` calls `upgrade_cost` at `0x004EFD50`. The raw
return is in tens of energy credits. Output `{"energy_credits": integer}`
expresses the quote for one unit in treasury credits. This unit conversion
uses the credit scale verified at the original upgrade caller.

| Input | Meaning and accepted values |
| --- | --- |
| `faction_id` | Player faction 1–7 requesting the quote |
| `source.design_id`, `target.design_id` | Two distinct design slots 0–511 |
| `source.chassis_speed`, `target.chassis_speed` | Chassis rule speed, integer 1–32 |
| `source.weapon_cost`, `target.weapon_cost`, `source.armor_cost`, `target.armor_cost` | Component table cost units, integer 1–32 |
| `target.stored_rows` | Unsigned byte 0–255 in the target design’s stored cost field |
| `target.prototyped` | Boolean target design prototyped flag |
| `nano_factory` | JSON null for an absent project, or an object with integer `base_id` 0–7 and `owner` 1–7 |

Source components occupy chassis, weapon and armor slot zero. Target
components occupy slots 8, 25 and 13 respectively. The target cost byte is
supplied independently, which permits probing boundary values without assuming
that every cost can be created through the Workshop. Cases cross target slots
63 and 64, prototype state, odd and even cost values, absent, owned and rival
Nano Factories, and increasing, equal and decreasing component attributes.

Both input schemas require every listed field and reject extras. Their
integer fields reject booleans and floating-point values. The scope excludes
shipped component or ability database initialization, design legality, faction
technology, workshop UI, unit selection, mass upgrade counts, affordability,
actual treasury deductions and vehicle changes. The executable evidence is
specific to SMAX. Candidate implementations and classic SMAC need independent
comparison.

## Capture and integrity

From the repository root, supply the unmodified executable and select a fresh
destination for the recording.

```sh
python3 tools/behavior-tests/compare.py record --repeat 2 --timeout 120 \
  --cases tools/behavior-tests/cases/world-design-costs.json \
  --command 'tools/behavior-tests/.venv/bin/python tools/behavior-tests/world_rules/world_design_costs_original.py --exe /path/to/terranx.exe' \
  --output /tmp/world-design-costs-repeat.json
```

The recorded metadata identifies the executable SHA-256, emulator version and
source hashes. The public unit test regenerates the case suite, verifies each
case hash and the complete observation digest, checks bounded witnesses, and
exercises executable rejection without the original assets or emulator.
