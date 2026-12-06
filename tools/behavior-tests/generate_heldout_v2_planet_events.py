"""Cross independently varied planetary controls, preserving linked fixture fields."""

from collections import defaultdict
import json
from pathlib import Path

from heldout_stress_v2.common import Builder, write_suite
from protocol import canonical


TOPIC = "planet-events"
CASES = Path(__file__).with_name("cases")
# Quotas apply *after* overlap rejection. Placement has two distinct schemas.
QUOTAS = {
    "native": {"capture": 256},
    "climate": dict.fromkeys(("schedule", "council", "warming", "bloom_gate", "spawn", "shoreline", "pearls"), 56),
    "pods": dict.fromkeys(("monolith", "artifact_pod", "artifact_base", "artifact_leap", "artifact_study"), 64),
    "rules": dict.fromkeys(("calendar", "rating", "score", "market", "ballot", "victory", "transcending",
                           "event_clock"), 48) | {"event_draw": 512},
    "stacks": dict.fromkeys(("transfer", "sensor", "design", "availability", "site"), 80),
}

# Choose these fields from a single prototype. In particular, never synthesize
# dangling vehicle links, an economic victory check for an absent player or an invalid tile.
LINKED = {
    "capture": (("stack", "target_slot"), ("faction", "target_owner")),
    "spawn": (("x", "y"),),
    "artifact_study": (("base", "linked"),),
    "transcending": (("voice_site", "bases"),),
    "victory": (("living", "player"),),
    "transfer": (("source", "destination", "units", "move"),),
    "sensor": (("x", "y"),),
    "design": (("base_x", "base_y"),),
}


def controls(inputs, operation):
    """Deduplicate axis values so large source matrices do not dominate sampling."""
    linked = LINKED.get(operation, ())
    coupled_keys = {key for group in linked for key in group}
    groups = [*linked, *((key,) for key in sorted(inputs[0]) if key not in coupled_keys)]
    pools = []
    for group in groups:
        options = {}
        for data in inputs:
            values = {key: data[key] for key in group}
            options[canonical(values)] = values
        pools.append(list(options.values()))
    return pools


def stress(operation, data, rng, index):
    # Explicit neighborhoods complement the recombined axes, including conditions
    # whose complete original factor matrix would otherwise admit no new rows.
    if operation == "capture":
        data["seed"] = rng.getrandbits(32)
        if index % 4:
            data.update(target_owner=0, planet=rng.choice((1, 2, 4)), attack_flags=2)
            data["active"] = rng.choice((0, 1, 9, 10, 11))
    elif operation == "schedule":
        data["progress"] = max(0, data["threshold"] - data["step"] + rng.choice((-1, 0, 1)))
        data["sea_level"] = rng.choice((-199, -2, 0, 2, 199))
    elif operation == "council":
        data["pending"] = rng.choice((-1, 1)) * data["magnitude"] + rng.choice((-1, 0, 1))
        data["progress"] = rng.choice((0, 1, 22, 23, 24))
    elif operation == "shoreline":
        data["sea_level"] = rng.randint(-7, 7)
        data["contour"] = rng.choice((15, 32, 45, 60, 75, 80)) + data["sea_level"] + rng.choice((-1, 0, 1))
    elif operation == "artifact_pod":
        owner = data["owner"]
        data["bases"] = [[rng.choice((owner, owner % 7 + 1)), bool(rng.getrandbits(1))]
                         for _ in range(rng.randint(1, 8))]
        unlinked = sum(slot == owner and not linked for slot, linked in data["bases"])
        data["active_artifacts"] = max(0, unlinked + rng.choice((-1, 0, 1)))
    elif operation == "artifact_base":
        if index % 3 == 0:
            data["translator_base"] = data["base"]
        data["minerals"] = rng.choice((0, 1, 99, 100, 101, 32766, 32767))
    elif operation == "calendar":
        data["start"] = rng.choice((2000, 2099, 2101, 2198))
        data["early_end"] = data["start"] + rng.choice((299, 300, 399, 400))
        data["late_end"] = data["start"] + rng.choice((99, 100, 199, 200))
        data["turn"] = rng.choice((data["late_end"], data["early_end"])) - data["start"] + rng.choice((-1, 0, 1))
    elif operation in ("rating", "score"):
        data["points"] = rng.choice((4, 160, 320, 1600, 16000, 99999)) + rng.choice((-1, 0, 1))
    elif operation == "victory":
        # Place two factions on opposite sides of the same maturity boundary.
        turn = data["turn"]
        slots = rng.sample(range(7), 2)
        data["market_turns"] = list(data["market_turns"])
        data["investments"] = list(data["investments"])
        for slot, delta in zip(slots, (0, rng.choice((-1, 1)))):
            data["market_turns"][slot] = turn + delta
            data["investments"][slot] = rng.choice((1, 999, 1000))
    elif operation == "transcending":
        data["bases"] = [{"owner": rng.randint(1, 7), "production": rng.choice((-102, -101, 0, 101, 102, 103))}
                         for _ in range(rng.choice((1, 2, 3, 7, 8)))]
        data["voice_site"] = rng.randrange(-1, len(data["bases"]))
    elif operation == "event_draw":
        data["seed"] = rng.getrandbits(32)
        if index % 2:
            data.update(turn=101, base_count=101, population=4, flags=0, owners=1,
                        bell_curve=False, upkeep=False)
    elif operation == "transfer":
        # Vary individual morale and design within a legal pair of linked stacks.
        data["units"] = [dict(unit, morale=rng.randrange(7), design=rng.randrange(6)) for unit in data["units"]]
    elif operation == "sensor":
        coords = [(x, y) for y in range(8) for x in range(y % 2, 16, 2)]
        data["bases"] = [{"x": x, "y": y, "survey": bool(rng.getrandbits(1))}
                         for x, y in rng.sample(coords, rng.choice((1, 2, 3, 8)))]


def build():
    builder = Builder(TOPIC, 0x50724C32)
    for family, quotas in QUOTAS.items():
        path = CASES / f"planet-events-{family}.json"
        source = json.loads(path.read_text(encoding="utf-8"))["cases"]
        algorithm, = {row["algorithm"] for row in source}
        by_operation = defaultdict(list)
        for row in source:
            data = row["input"]
            operation = data.get("mode", data.get("operation", data.get("query", "capture")))
            by_operation[operation].append(data)
        for operation, quota in quotas.items():
            axes = controls(by_operation[operation], operation)
            accepted = 0
            for _ in range(quota * 100):
                data = {}
                for values in axes:
                    data.update(builder.rng.choice(values))
                stress(operation, data, builder.rng, accepted)
                if builder.add(algorithm, data):
                    accepted += 1
                    if accepted == quota:
                        break
            else:
                raise ValueError(f"exhausted held-out sampling for {operation}: {accepted}/{quota}")
    return builder.suite()


if __name__ == "__main__":
    write_suite(TOPIC, build())
