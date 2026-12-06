"""Build native lifecycle, Fungal Tower neighborhood and Spore Launcher matrices."""

from itertools import product
import json
from pathlib import Path

from smax_expansion.native_original import ALGORITHM, MASK_MAX


def generate():
    cases = []

    def add(case_id, query, values):
        cases.append({"id": case_id, "algorithm": ALGORITHM, "input": {"query": query, **values}})

    life = dict(turn=90, opponent=0, major_atrocities=0, tectonic_detonations=0,
                vehicle_flags=0, vehicle_state=0)
    # Include the two neighbors at every encountered turn boundary, with independent
    # vehicle history bits and a special Locusts slot alongside other native units.
    turns = [0, 1, 44, 45, 46, 89, 90, 91, 169, 170, 171, 249, 250, 251, 329, 330, 331, 1000]
    for unit, turn, flags, state in product((8, 10, 14, 15), turns, (0, 8, 16, 24), (0, 256)):
        add(f"life-unit{unit}-turn{turn}-flags{flags}-state{state}", "lifecycle",
            life | dict(prototype=unit, turn=turn, vehicle_flags=flags, vehicle_state=state))
    for opponent, (major, tectonic), unit in product(range(8), product((0, 1, 7), (0, 1, 5)), (9, 14)):
        add(f"history-unit{unit}-op{opponent}-major{major}-tect{tectonic}", "lifecycle",
            life | dict(turn=70, prototype=unit, opponent=opponent, major_atrocities=major,
                        tectonic_detonations=tectonic, vehicle_state=1, vehicle_flags=1))

    tower = life | dict(x=4, y=4, flat=True, fungus_tiles=0, upper_tiles=MASK_MAX,
                        lower_altitude=1, upper_altitude=2)
    # Physical map tiles inside the central ring, in row-major order.
    center_neighbors = [(4, 2), (3, 3), (5, 3), (2, 4), (6, 4), (3, 5), (5, 5), (4, 6)]
    for mask in range(256):
        tiles = sum(1 << (4 * y + x // 2) for bit, (x, y) in enumerate(center_neighbors)
                    if mask & (1 << bit))
        add(f"tower-fungus-{mask:02x}", "tower", tower | dict(fungus_tiles=tiles))
        add(f"tower-altitude-{mask:02x}", "tower", tower | dict(fungus_tiles=MASK_MAX,
                                                                upper_tiles=tiles))
    # Every square of the map is queried with and without east/west wrap.
    # The center tile itself and squares outside the ring may have fungus.
    for y, column, flat, terrain in product(range(8), range(4), (False, True),
                                             (0xFFFFFFFF, 0xF5A7C939, 0x84218421)):
        x = column * 2 + y % 2
        upper_tiles = 0xE76AF54B if terrain == 0x84218421 else MASK_MAX
        add(f"tower-map-{x}-{y}-flat{int(flat)}-{terrain:08x}", "tower",
            tower | dict(x=x, y=y, flat=flat, fungus_tiles=terrain, upper_tiles=upper_tiles,
                         upper_altitude=3, turn=331,
                         vehicle_flags=24, vehicle_state=256, opponent=7,
                         major_atrocities=5, tectonic_detonations=2))
    for altitude in range(8):
        add(f"tower-uniform-altitude-{altitude}", "tower",
            tower | dict(fungus_tiles=MASK_MAX, upper_altitude=altitude))

    for unit, triad, attack, armor, abilities in product(
            (2, 8, 9, 10, 14, 15, 16, 17, 18, 19), range(3), (-1, 0, 1, 6),
            (-1, 0, 3), (0, 0x8000)):
        add(f"arty-unit{unit}-triad{triad}-w{attack}-a{armor}-bits{abilities}", "artillery",
            dict(prototype=unit, triad=triad, weapon_rating=attack, armor_rating=armor,
                 ability_bits=abilities))
    for unit, rating, abilities in product((14, 15, 16, 63), (-128, 127),
                                            (0x4000, 0x10000, 0x80008000, 0xFFFFFFFF)):
        add(f"arty-extreme-unit{unit}-rating{rating}-bits{abilities:08x}", "artillery",
            dict(prototype=unit, triad=0, weapon_rating=rating, armor_rating=rating,
                 ability_bits=abilities))
    return {"version": 1, "name": "SMAX native lifecycle and artillery eligibility", "cases": cases}


if __name__ == "__main__":
    path = Path(__file__).with_name("cases") / "smax-expansion-native.json"
    path.write_text(json.dumps(generate(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
