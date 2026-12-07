"""Generate deterministic synthetic inputs for the original tile helper suite."""

from itertools import product
import json
from pathlib import Path

from ai_mapgen.map_original import BONUS, EDIT, ELEVATION


def generate():
    cases = []

    def add(algorithm, name, **values):
        cases.append(dict(id=name, algorithm=algorithm, input=values))

    for band, contour in product(range(8), range(256)):
        add(ELEVATION, f"contour-{band}-{contour}", x=19, y=7,
            climate=band * 32 + contour % 32, contour=contour, sea_level=0)
    for (x, y), sea, detail in product(
        ((0, 0), (1, 31), (63, 31), (62, 0), (16, 16)),
        (-64, -2, -1, 1, 2, 64), (0, 59, 60, 61, 89, 128, 255),
    ):
        add(ELEVATION, f"sea-{x}-{y}-{sea}-{detail}", x=x, y=y, climate=96,
            contour=detail, sea_level=sea)

    flag_patterns = (0, 1, 0x80000000, 0x00400000, 0xFEDCBA98, 0xFFFFFFFF)
    regions = (0, 1, 62, 63, 64, 127, 128, 255)
    for band, rain, target_rain, target_rock in product(range(8), range(4), range(4), range(4)):
        n = len(cases)
        add(EDIT, f"edit-{band}-{rain}-{target_rain}-{target_rock}",
            x=(band * 8 + rain * 2 + (n % 2)), y=n % 32,
            climate=(band << 5) | (rain << 3) | ((target_rain + band) % 8),
            rocky_flags=((rain + band) % 4) * 64 + n % 64,
            region=regions[band], landmarks=flag_patterns[(rain + target_rain) % 6],
            draw_state=flag_patterns[(target_rock + band) % 6],
            rain_to=target_rain, rock_to=target_rock, region_to=regions[(band + target_rock) % 8])

    for x, y, seed, altitude, disabled in product(
        range(8), range(8), (0, 1, 7, 16, 31, 255), (1, 2, 3), (False, True),
    ):
        if (x + y) % 2 == 0:
            add(BONUS, f"grid-{x}-{y}-{seed}-{altitude}-{int(disabled)}", x=x, y=y,
                map_seed=seed, altitude=altitude, items=0, no_scattering=disabled)
    flag_sets = {
        "plain-marker": 0x400, "energy": 0x20010400, "mineral": 0x20020400,
        "nutrient": 0x20000400, "mixed": 0x20030400, "unforced-energy": 0x10400,
        "unmarked-mineral": 0x20000, "pod": 0x10000000, "removed-pod": 0x10100000,
        "monolith-pod": 0x10002000, "special-a": 0x04000000, "special-b": 0x08000000,
        "both-special": 0x0C000000, "special-removed": 0x0C100000, "sensor": 0x80000000,
        "pod-bonus": 0x30010400,
    }
    for (label, items), altitude, (x, y), seed, disabled in product(
        flag_sets.items(), (0, 2, 3, 7), ((1, 31), (62, 0)), (0, 65535), (False, True),
    ):
        add(BONUS, f"markers-{label}-{altitude}-{x}-{y}-{seed}-{int(disabled)}",
            x=x, y=y, map_seed=seed, altitude=altitude, items=items, no_scattering=disabled)
    return dict(version=1, name="Tile climate edits, elevation and seeded map classifiers", cases=cases)


if __name__ == "__main__":
    suite = generate()
    path = Path(__file__).with_name("cases") / "ai-mapgen-map.json"
    path.write_text(json.dumps(suite, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Generated {len(suite['cases'])} map cases")
