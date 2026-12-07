"""Generate controlled battlefield contrasts for the tactical strength contract."""

from itertools import product
import json
from pathlib import Path

from combat_tactical.strength_original import ALGORITHM, MODES, validate_case

HERE = Path(__file__).resolve().parent


def unit(chassis="infantry", **fields):
    return {"chassis": chassis, "weapon": "conventional", "armor": "conventional", "reactor": 1,
            "abilities": [], "altitude": 2 if chassis == "foil" else 3, "planet": 0,
            "morale": 2, "social_morale": 0, "faction_psi": 0, **fields}


def suite():
    cases = []
    seen = set()

    def add(group, atk=None, defn=None, **fields):
        values = {"attacker": atk or unit(), "defender": defn or unit(), "mode": "direct",
                  "terrain": "clear", "bunker": False, "sensor": False, "base_population": 0,
                  "facilities": [], "project": "none", "fanatic": False, "elevation_rule": 0,
                  "turn": 100, "difficulty": 3, "wild": "none", **fields}
        encoded = json.dumps(values, sort_keys=True)
        if encoded in seen:
            return
        seen.add(encoded)
        case = {"id": f"{group}-{len(cases):04d}", "algorithm": ALGORITHM, "input": values}
        validate_case(case)
        cases.append(case)

    for atk, defn, terrain, jammer, sensor in product(
            ("infantry", "rover", "foil", "jet"), ("infantry", "rover", "foil", "jet"),
            ("clear", "fungus", "forest", "rocky"), (False, True), (False, True)):
        if defn == "foil" and terrain in ("forest", "rocky"):
            continue
        add("terrain", unit(atk), unit(defn, abilities=["jammer"] if jammer else []),
            terrain=terrain, sensor=sensor)
    for atk, defense, blink, pop in product(("infantry", "rover", "foil", "jet"),
            ([], ["hq"], ["creche"], ["perimeter"], ["tachyon"], ["perimeter", "tachyon"],
             ["aerospace"], ["naval"], ["hq", "creche", "tachyon", "perimeter", "aerospace", "naval"]),
            ([], ["blink"], ["amphibious"]), (1, 16)):
        add("base", unit(atk, abilities=blink), unit(social_morale=-2), base_population=pop,
            facilities=defense)
    for a, d, mode, sam, aaa in product(("infantry", "jet"), ("infantry", "jet"), MODES,
                                        (False, True), (False, True)):
        add("air", unit(a, abilities=["sam"] if sam else []), unit(d, abilities=["aaa"] if aaa else []),
            mode=mode)
    for w, armor, empath, trance, planet in product(
            ("psi", "conventional", "resonance_laser", "resonance_bolt"),
            ("psi", "conventional", "resonance_3", "resonance_8"),
            (False, True), (False, True), (-3, 0, 3)):
        add("psi", unit(weapon=w, planet=planet, abilities=["empath"] if empath else []),
            unit(armor=armor, planet=-planet, abilities=["trance"] if trance else []))
    for role, turn, difficulty, terrain in product(("attacker", "defender"), (0, 44, 45, 89, 90,
            169, 170, 249, 250, 329, 330), (0, 3, 5), ("clear", "fungus")):
        worm = unit(weapon="psi", armor="psi")
        atk, defn = (worm, unit()) if role == "attacker" else (unit(), worm)
        add("wild", atk, defn, turn=turn, difficulty=difficulty, wild=role, terrain=terrain)
    for morale, reactor, social, fanatic in product(range(7), range(1, 5), (-3, 0, 3), (False, True)):
        add("training", unit(morale=morale, reactor=reactor, social_morale=social),
            unit(morale=6-morale, reactor=5-reactor, social_morale=-social), fanatic=fanatic)
    for atk_alt, def_alt, rule, bunker in product((3, 4, 7), (3, 4, 7), (0, 25), (False, True)):
        add("elevation", unit("rover", altitude=atk_alt), unit(altitude=def_alt), elevation_rule=rule,
            bunker=bunker)
    for project, terrain, psi in product(("none", "pholus_mutagen", "dream_twister", "neural_amplifier",
                                         "defense_force"), ("clear", "fungus"), (-50, 0, 50)):
        add("projects", unit(weapon="psi", faction_psi=psi), unit(armor="psi", faction_psi=-psi),
            project=project, terrain=terrain, base_population=4)
    for gas, amphib in product((False, True), (False, True)):
        abilities = (["amphibious"] if amphib else []) + (["nerve_gas"] if gas else [])
        add("assault", unit(abilities=abilities, altitude=2), unit(), base_population=8,
            facilities=["perimeter"])
    # Independently toggle attacker and defender PLANET (including neutral controls).
    for pa, pd, other in product((-4, -1, 0, 1, 4), (-4, -1, 0, 1, 4), ("infantry", "foil", "jet")):
        add("planet", unit(weapon="psi", planet=pa), unit(other, planet=pd, armor="psi"))
    # Progressively fill and exceed the four native display slots on both sides.
    for atk_psi, def_psi, project, wave, fan, sensor in product(
            (0, 25), (0, 25), ("dream_twister", "neural_amplifier"),
            (False, True), (False, True), (False, True)):
        atk = unit(weapon="resonance_laser", planet=3, faction_psi=atk_psi,
                   abilities=["empath", "soporific_gas"])
        defn = unit(armor="psi", faction_psi=def_psi,
                    abilities=["trance", "dissociative_wave"] if wave else ["trance"])
        add("order", atk, defn, project=project, base_population=8, facilities=["perimeter"],
            fanatic=fan, sensor=sensor)
    for facilities, a, d, terrain, sense in product(([], ["perimeter"], ["tachyon"], ["perimeter", "tachyon"]),
            ([], ["blink"]), ([], ["jammer"]), ("clear", "forest"), (False, True)):
        add("stacked", unit("rover", abilities=a), unit(abilities=d), facilities=facilities,
            base_population=2, terrain=terrain, sensor=sense, fanatic=True)
    for level in range(6):
        add("landed_ship", unit("jet"), unit("foil", altitude=3), base_population=1,
            facilities=["naval"], difficulty=level)
    return {"version": 1, "name": "Direct tactical battle strengths and ordered display modifiers", "cases": cases}


if __name__ == "__main__":
    path = HERE / "cases/combat-tactical-strength.json"
    path.write_text(json.dumps(suite(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
