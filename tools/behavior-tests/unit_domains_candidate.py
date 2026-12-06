"""Replay bound Workshop recipes and field encounters against the shipped WASM policies."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from fast import ROOT, create_snapshot
from protocol import fingerprint, probe_request

DIRECTORY = Path(__file__).resolve().parent
SCRIPT = "GLSMAC_data/tests/unit_domain_reference_replay.gls.js"
STOCK = {2: (0, 0), 3: (3, 19), 1: (0, 18)}
ENCOUNTERS = {"aaa-tracking", "air-superiority", "blink-displacer", "comm-jammer",
              "dissociative-wave", "high-morale", "marine-detachment", "nerve-gas", "soporific-gas"}


def literal(value):
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int):
        return str(value) if value >= 0 else f"(0 - {-value})"
    if isinstance(value, str):
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if isinstance(value, list):
        return "[" + ",".join(map(literal, value)) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(k + ":" + literal(v) for k, v in value.items()) + "}"
    raise TypeError(value)


def checks(name, case, out):
    rows = out.get("designs", [])
    rows = [*rows, *[out[k] for k in ("committed_design", "committed") if k in out]]
    designs = {r["slot"]: r for r in rows}
    for r in rows:
        mask = r["ability_flags"]
        if not mask or r["weapon_id"] not in (0, 1, 17, 18, 19) or r["armor_id"] not in (0, 1):
            continue
        slots = [b for b in range(32) if mask & (1 << b)] + [-1, -1]
        recipe = dict(chassis=r["chassis_id"], weapon=r["weapon_id"], armor=r["armor_id"],
                      reactor=r["reactor_id"], ability1=slots[0], ability2=slots[1])
        stats = f"#js_call('game/workshop-components','statistics',{literal(recipe)})"
        yield f"design {r['slot']} cost", stats + ".rows", r["stored_cost"]
        yield f"design {r['slot']} flags", stats + ".abilities", mask

    def recipe(slot):
        if slot in designs:
            row = designs[slot]
            return row["chassis_id"], row["weapon_id"], row["ability_flags"]
        return (*STOCK[slot], 0)

    if name == "heavy-transport" and out["rules"]["prerequisite"] == "Disable":
        for step in out["workshop"]:
            if step["phase"] not in ("open-picker", "reopen-picker"):
                continue
            draft = dict(chassis=3, weapon=19, armor=0, reactor=1, ability1=-1, ability2=-1)
            query = dict(draft=draft, field="ability1", technologies=["Ecology", "DocFlex", "Metal"])
            expr = f"option_names(#js_call('game/workshop-components','options',{literal(query)}))"
            expected = [e["label"].split(":")[0] for e in step["locations"]["elements"] if e["role"] == "option"]
            yield step["phase"] + " eligible abilities", expr, expected

    if name in ENCOUNTERS:
        for step in out["trace"]:
            labels = {e["id"]: e.get("label", "") for e in step.get("locations", {}).get("elements", [])}
            if "odds" not in step or "attacker-strength" not in labels:
                continue
            units = {u["runtime_id"]: u for u in step["world"]["units"]}
            actor_id = step["selection"][1]
            attacker, defender = units[actor_id], units[1]
            ranks = step["morale"]
            if isinstance(ranks[0], dict):
                ranks = {e["slot"]: e["value"] for e in ranks}
            chassis, _, ability = recipe(attacker["prototype_id"])
            other_chassis, target_weapon, target_flags = recipe(defender["prototype_id"])
            context = dict(weapon=1, armor=1, attack=ability, defense=target_flags, psi=False,
                           airAttack=chassis == 5, airTarget=other_chassis == 5, fastLand=chassis == 1,
                           perimeter=name == "blink-displacer", nerveGas=case.get("pods_choice") == "arm",
                           nativeTarget=False, neuralAmplifier=False, defenderMorale=ranks[1],
                           attackerMorale=ranks[actor_id], moraleAdjustment=-1, citizenAttack=True,
                           mobileInOpen=chassis == 1, infantryAtBase=name == "blink-displacer",
                           transportTarget=target_weapon == 19, attackerPower=10-attacker["damage"], defenderPower=10-defender["damage"])
            expr = f"#js_call('game/unit-abilities','fieldStrength',{literal(context)})"
            yield "odds", expr + ".odds", " TO ".join(map(str, step["odds"]))
            for side, field in (("attacker", "attackLabel"), ("defender", "defenseLabel")):
                yield side + " forecast", expr + "." + field, labels[side + "-strength"].split()[-1]
            for label in labels.values():
                if label in ("TRACKING +100%", "AIR-TO-AIR +100%", "JAMMER +50%", "MOBILE IN OPEN +25%", "NERVE GAS +50%"):
                    yield label, f"contains({expr}.modifiers,{literal(label)})", True
            break

    if name in ("super-former", "fungicide-tanks"):
        flags = recipe(case["prototype"])[2]
        action, points, field = ("farm", 8, "farm_menu_duration") if name == "super-former" else (
            "remove_fungus", 12, "quoted_duration")
        expr = f"{points} / rate({{get_def:() => {{ return {{abilities:{flags}}}; }} }},'{action}')"
        yield "work turns", expr, out[field]
    if name == "clean-support":
        ordinary = sum(not recipe(slot)[2] & 65536 for slot in case["placed_prototypes"])
        expr = f"#js_call('game/unit-abilities','supportCost',{{ordinary:{ordinary},population:1,rating:0}})"
        yield "minerals consumed", expr, out["city"][0]["painted_minerals"]["consumption"]
    if name == "fuel-nanocells":
        flags = recipe(case["aircraft_prototype"])[2]
        expr = f"#js_call('game/cargo-domains','airSpeed',{{speed:10,reactor:1,abilities:{flags}}})"
        for step in out["trace"]:
            labels = {e["id"]: e.get("label") for e in step["locations"]["elements"]}
            if step["phase"] == "at-home":
                yield "full fuel", "2 * " + expr, int(labels["visible-fuel"].split("/")[0])
                yield "flight movement", expr, int(labels["unit-moves"].split()[-1])
    if name == "heavy-transport" and case["ship_prototype"] is not None:
        chassis, _, flags = recipe(case["ship_prototype"])
        label = next(e["label"] for e in out["trace"][0]["locations"]["elements"] if e["id"] == "cargo-capacity")
        yield "passenger berths", f"#js_call('game/cargo-domains','cargoCapacity',{{chassis:{chassis},reactor:1,abilities:{flags}}})", int(label.split("/")[-1])
    if name in ("empath-psi", "trance-psi"):
        is_attack = name == "empath-psi"
        flags = recipe(case["attacker_prototype" if is_attack else "defender_prototype"])[2]
        context = dict(attack=flags if is_attack else 0, defense=0 if is_attack else flags,
                       psi=True, neuralAmplifier=False)
        expr = f"#js_call('game/unit-abilities','combat',{literal(context)})"
        result = next(e for e in out["events"] if e["kind"] == "battle-compute-return")
        # Paired reference controls supply baseline strengths. Compare the
        # incremental ability effect independently of the absolute psi model.
        for side in ("offense", "defense"):
            baseline = (633 if is_attack else 672) if side == "offense" else 448
            yield side + " psi modifier", f"#round({baseline}.0 * {expr}.{side})", result[side]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/wasm/bin/GLSMAC.js")
    parser.add_argument("--case", help="Run a single named replay packet")
    args = parser.parse_args()
    script = ["const rate = #include('../default/game/unit_abilities').work_rate;",
              "const contains = (list,item) => { for (entry of list) { if (entry == item) { return true; } } return false; };",
              "const option_names = (list) => { const names = []; for (option of list) { names :+ #uppercase(option.name); } return names; };"]
    names = []
    for path in sorted((DIRECTORY / "state_trace/cases").glob("design-workshop-*.json")):
        name = path.stem.removeprefix("design-workshop-")
        source = probe_request(json.loads(path.read_text()))
        record = json.loads((DIRECTORY / "state_trace/observations" / ("smacx-gog-2.0-" + path.name)).read_text())
        if record["suite_sha256"] != fingerprint(source):
            raise ValueError(f"{name}: mismatched suite")
        for case, observed in zip(source["cases"], record["observations"], strict=True):
            if observed["case_sha256"] != fingerprint(case) or observed["id"] != case["id"]:
                raise ValueError(f"{name}: mismatched case")
            for title, expr, expected in checks(name, case["input"], observed["output"]):
                description = case["id"] + "/" + title
                names.append(description)
                script.append(f"test.assert(({expr}) == {literal(expected)},{literal(description)});")
    packets = [("workshop", script)]
    for suite in ("design-workshop-clean-support", "design-workshop-transport-cargo", "design-workshop-deep-pressure-hull", "design-workshop-carrier-deck", "design-workshop-needlejet-refuel", "ai-pirate-naval", "cargo-slot-reuse", "design-workshop-repair-bay", "design-workshop-amphibious-assault", "design-workshop-cloaking-device", "design-workshop-antigrav-struts", "design-workshop-deep-radar", "design-workshop-drop-pods-range", "design-workshop-polymorphic-encryption", "ai-hive-chopper", "ai-hive-needlejet", "cargo-sea-fall", "cargo-post-sea-fall",
                  "ai-pirate-transport", "ai-pirate-boarded", "ai-pirate-sea-founding", "ai-pirate-kelp"):
        folder = DIRECTORY / ("ui" if suite in ("design-workshop-transport-cargo", "design-workshop-needlejet-refuel") else "state_trace")
        case_path = folder / "cases" / (suite + ".json")
        source = probe_request(json.loads(case_path.read_text()))
        record = json.loads((folder / "observations" / ("smacx-gog-2.0-" + case_path.name)).read_text())
        if record["suite_sha256"] != fingerprint(source):
            raise ValueError(f"{suite}: mismatched suite")
        for idx, (case, observed) in enumerate(zip(source["cases"], record["observations"], strict=True)):
            if observed["case_sha256"] != fingerprint(case) or case["id"] != observed["id"]:
                raise ValueError(f"{suite}: mismatched case")
            out = observed["output"]
            inputs = case["input"]
            frames = out.get("checkpoints", [])
            state = frames[-1]["state"] if frames else None
            if suite == "design-workshop-clean-support":
                setup = dict(clean=inputs["placed_prototypes"][-1] >= 64)
                result = dict(roster=sum(e["id"].startswith("supported-") for e in out["city"][-1]["locations"]["elements"]),
                              cost=out["city"][0]["painted_minerals"]["consumption"])
                method = "support"
            elif suite == "design-workshop-transport-cargo":
                setup = {}
                states = []
                for step in out["trace"]:
                    if step["action"] in ("docked", "board-scout", "launch-loaded", "activate-unload", "disembark"):
                        scout, ship = step["world"]["units"][0], step["world"]["units"][-1]
                        states.append([scout["x"], scout["y"], ship["x"], ship["y"], ship["movement_spent"],
                                       scout["movement_spent"], scout["order_code"] == 1, step["scout_boarding_word"] == ship["runtime_id"]])
                result = dict(states=states)
                method = "disembark"
            elif suite == "design-workshop-deep-pressure-hull":
                fixture = inputs["fixture"]
                setup = {key: fixture[key] for key in ("home", "water", "approach", "target")}
                setup["ability"] = 6 if inputs["target_prototype"] >= 64 else -1
                result = dict(masks=[[v["mask"] for v in step["visibility_at_vehicles"] if v["slot"] < 2]
                                     for step in out["trace"] if step["phase"] in ("launch", "approach")])
                method = "spotting"
            elif suite == "design-workshop-carrier-deck":
                setup = dict(ship=True, deck=inputs["ship_prototype"] >= 64)
                stages = [step for step in out["trace"] if step["phase"] in ("select-aircraft", "aircraft-over-ship", "aircraft-preview")]
                sentry = next(step for step in out["trace"] if step["phase"] == "sentry-attempt")
                plane = next(u for u in sentry["world"]["units"] if "Needlejet" in u["prototype_name"])
                result = dict(fuel=[next(e["label"] for e in step["locations"]["elements"] if e["id"] == "fuel") for step in stages],
                              sentry=plane["order_code"] == 1)
                method = "flight"
            elif suite == "design-workshop-needlejet-refuel":
                stages = [step for step in out["trace"] if step["action"] in ("replay-first-flight", "fly-east-again", "confirm-end-turn")]
                setup = dict(ship=False, away=any(step["action"] == "fly-east-again" for step in stages))
                result = dict(fuel=[next(e["label"] for e in step["locations"]["elements"] if e["id"] == "visible-fuel") for step in stages],
                              away=stages[-1]["world"]["units"][-1]["work"] == 1)
                method = "flight"
            elif suite == "ai-pirate-naval":
                fixture = inputs["fixture"]["transport_mineral_input"]
                method = "production"
                capital = next(b for b in state["bases"] if [b["x"], b["y"]] == fixture["capital"])
                ship = next(u for u in state["units"] if u["prototype_id"] == 3)
                setup = dict(mode="pirate", city=fixture["capital"], before=fixture["before"], stock=fixture["after"])
                result = dict(choice=f"WORKSHOP_{fixture['project_id']}", minerals=capital["resources"]["minerals"],
                              next=f"WORKSHOP_{capital['project']['id']}", tile=[ship["x"], ship["y"]],
                              home=ship["home_native_slot"] == capital["native_slot"], spent=ship["movement_spent_thirds"])
            elif suite == "cargo-slot-reuse":
                fixture = inputs["fixture"]
                method = "production"
                setup = dict(mode="replacement", city=fixture["city"], stock=fixture["declared_minerals"])
                settled = next(frame["state"] for frame in frames if frame["id"] == "new-round")
                capital = next(b for b in settled["bases"] if [b["x"], b["y"]] == fixture["city"])
                actors = state["cargo_native"]["actors"]
                scout = actors[0]
                ship = next((a for a in actors if a["prototype"] == fixture["project_id"]), None)
                result = dict(ship=bool(ship), minerals=capital["resources"]["minerals"], empty=True, previouslyBoarded=False,
                              boarded=scout["order"] == 1, retained=scout["transport_link"] == 7,
                              reused=bool(ship and ship["slot"] == scout["transport_link"]))
            elif suite in ("design-workshop-repair-bay", "design-workshop-amphibious-assault", "design-workshop-antigrav-struts", "design-workshop-cloaking-device"):
                fixture = inputs["fixture"]
                phases = {step["phase"]: step for step in out["trace"]}
                method = "movement"
                if suite.endswith("amphibious-assault"):
                    enhanced = inputs["cargo_prototype"] >= 64
                    setup = dict(mode="assault", ability=3 if enhanced else -1, bay=False,
                                 route=[fixture["home"], fixture["water"]], enemy=fixture["defender_tile"])
                    result = dict(accepted="resolved" in phases)
                elif suite.endswith("repair-bay"):
                    setup = dict(mode="repair", bay=inputs["ship_prototype"] >= 64, ability=-1, route=fixture["route"])
                    states = []
                    for phase in ("water-1", "water-2", "water-3"):
                        ship, passenger = phases[phase]["world"]["units"][-2:]
                        states.append([passenger["x"], passenger["y"], ship["movement_spent"]])
                    frame = phases["next-mission-year"]
                    ship, passenger = frame["world"]["units"][-2:]
                    result = dict(states=states, damage=passenger["damage"], boarded=passenger["order_code"] == 1,
                                  link=frame["boarding_words"][str(passenger["runtime_id"])] == ship["runtime_id"])
                else:
                    enhanced = inputs["scout_prototype"] >= 64
                    cloak = suite.endswith("cloaking-device")
                    ability = (2 if cloak else 10) if enhanced else -1
                    route = fixture["tiles"][2:4] if cloak else fixture["route"]
                    setup = dict(mode="cloak" if cloak else "antigrav", ability=ability, route=route, enemy=fixture["tiles"][-1] if cloak else [])
                    frames = [phases["settled-map"]] if cloak else [phases["move-first"], phases["move-second"]]
                    result = dict(states=[[u[k] for k in ("x", "y", "movement_spent")]
                                          for frame in frames for u in frame["world"]["units"] if u["runtime_id"] == 0])
            elif suite == "design-workshop-deep-radar":
                setup = dict(mode="radar", ability=1 if inputs["actor_prototype"] >= 64 else -1, destination=inputs["fixture"]["destination"])
                result = dict(before=out["ready"]["known_tiles"]["1"], after=out["moved"]["known_tiles"]["1"])
                method = "field"
            elif suite == "design-workshop-drop-pods-range":
                setup = dict(mode="drop", ability=4, targets=[inputs[k]["tile"] for k in ("over_range", "at_range", "repeat")], ground=inputs["ground"]["tile"])
                states = [phase["world"]["units"][-1] for phase in out["trace"] if phase["phase"] in ("over-range-refusal", "at_range-landed", "repeat-landed", "ground-moved")]
                result = dict(states=[[u[k] for k in ("x", "y", "damage", "movement_spent")] for u in states])
                method = "field"
            elif suite == "design-workshop-polymorphic-encryption":
                setup = dict(mode="probe", ability=12 if inputs["target_prototype"] >= 64 else -1)
                cost = next(t["cost"] for t in out["trace"] if t["phase"] == "field-offer")
                settled = out["trace"][-1]
                target = next(u for u in settled["world"]["units"] if u["runtime_id"] == 2)
                probe = next(u for u in settled["world"]["units"] if u["runtime_id"] == 1)
                result = dict(cost=cost, credits=inputs["fixture"]["gaian_probe_treasury"] - cost,
                              owner=target["owner"], home=target["home_base_id"] == 0,
                              stack=(target["x"], target["y"]) == (probe["x"], probe["y"]))
                method = "field"
            elif suite.startswith("ai-hive"):
                prepared = next(s["state"] for s in frames if s["id"] == "prepared")
                jet = suite == "ai-hive-needlejet"
                route = state["needlejet_route" if jet else "chopper_route"]
                aircraft = route["aircraft_slot"]
                owner = lambda e: int(e["owner"].split(":")[-1]) - 1
                setup = dict(jet=jet, bases=[[owner(c), c["x"], c["y"]] for c in prepared["bases"]],
                             units=[[u["native_slot"] == aircraft, owner(u), u["x"], u["y"], u["damage"]] for u in prepared["units"]])
                paths = [e["tile"] for e in route["flight"]] if jet else [route["final_aircraft_tile"]]
                targets = [e["tile"] for e in route["evaluated_targets"]] if jet else [route["target_tile"]]
                result = dict(path=paths, targets=targets, spent=next(u["movement_spent_thirds"] for u in state["units"] if u["native_slot"] == aircraft))
                method = "air"
            elif suite.startswith("ai-pirate"):
                fixture = case["input"]["fixture"]
                method = "naval"
                if suite.endswith(("boarded", "transport")):
                    setup = dict(mode="transport", turns=1, start=fixture.get("initial_foil_placement") or [2, 76],
                                 boarded="initial_cargo" in fixture)
                    actors = state["transport_pair"]["actors"]
                    scout = next(a for a in actors if a["design"] == 2)
                    foil = next(a for a in actors if a["design"] == 3)
                    result = dict(ship=foil["tile"], scout=scout["tile"], boarded=scout["order"] == 1, count=0)
                elif suite.endswith("kelp"):
                    setup = dict(mode="former", turns=4)
                    workers = [next(u for u in frame["state"]["units"] if u["prototype_id"] == 4) for frame in frames[1:]]
                    result = dict(path=[[workers[0]["x"], workers[0]["y"]]], work=[u["work_counter"] for u in workers], kelp=True)
                else:
                    setup = dict(mode="found", turns=1)
                    result = dict(path=[[1,75],[39,75],fixture["watch"]["settlement"]],
                                  consumed=all(u["prototype_id"] != 21 for u in state["units"]),
                                  founded=any([b["x"], b["y"]] == fixture["watch"]["settlement"] for b in state["bases"]))
            else:
                setup = dict(west=suite == "cargo-post-sea-fall", progress=case["input"]["fixture"]["initial_progress"])
                actors = state["cargo_native"]["actors"]
                scout = next(a for a in actors if a["prototype"] == 2)
                result = dict(tile=scout["tile"], boarded=scout["order"] == 1, ship=len(actors) == 2,
                              link=scout["transport_link"] == 7, sea=state["sea_level"]["sea_level"], water=state["sea_level"]["sea_level"] == 0)
                method = "climate"
            script = ["const replay = #include('./_unit_domain_replay');"]
            packets.append((case["id"], script))
            var = f"result_{suite.replace('-', '_')}_{idx}"
            script.append(f"const {var} = replay.{method}({literal(setup)});")
            for key, expected in result.items():
                title = case["id"] + "/" + key
                names.append(title)
                script.append(f"test.assert({var}.{key} == {literal(expected)},{literal(title)} + ' ' + #to_string({var}.{key}));")
    with tempfile.TemporaryDirectory(prefix="unit-domains-") as work:
        snapshot = create_snapshot()
        for name, commands in packets:
            if args.case and args.case != name:
                continue
            snapshot[SCRIPT] = "\n".join(commands)
            frozen = Path(work) / "scripts.json"
            frozen.write_text(json.dumps(snapshot))
            request = dict(runtime=str(args.runtime.resolve()), script=SCRIPT, snapshot=str(frozen), prefix=work + "/game")
            output = subprocess.run(["node", str(DIRECTORY / "gse-worker.cjs")], input=json.dumps(request),
                                    capture_output=True, text=True, timeout=120, cwd=ROOT, check=True)
            if "All tests passed." not in output.stdout:
                raise RuntimeError(name + "\n" + output.stdout + output.stderr)
            print(f"PASS {name}", flush=True)
    if args.case:
        if not any(n == args.case for n, _ in packets):
            raise ValueError(f"Unknown packet {args.case}")
        return
    print(f"{len(names)} matched fields across {len({s.split('/')[0] for s in names})} recorded cases")


if __name__ == "__main__":
    main()
