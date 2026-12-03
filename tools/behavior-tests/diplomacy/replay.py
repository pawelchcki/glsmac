"""Replay directed diplomatic state against the shipped event handlers in native or WASM."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from editor_replay import editor_cases

HERE = Path(__file__).resolve().parent
TESTS = HERE.parent
ROOT = TESTS.parents[1]
FIELDS = ("status", "agenda", "native_counter", "friction", "patience", "last_spoke")
INCOMING = "STEP open_channel continue"
MAPS = INCOMING + " exchange continue"
TREATY = "open continue decline decline accept continue continue"
PACT = TREATY + " proposal gift gift_research continue proposal pact goodwill continue continue continue"
JOINT = TREATY + " THIRD proposal joint_attack target_2 name_price transmit continue"

# Every command is a player choice or a declared setup input. Pure highlights
# resample the live state without committing the currently highlighted offer.
COMMANDS = {
    "hold-gaian-scout": "HOLD", "stage-bilateral-relationship-words": "BILATERAL", "end-turn": "ROUND",
    "stage-known-hive-contact": "", "snapshot": "", "stage-foreign-placement": "HIDE",
    "move-human-scout": "STEP", "confirm-choice": "close_channel", "toggle-commlink": "",
    "accept-channel": "open_channel", "advance-greeting": "continue",
    "confirm-exchange": "exchange", "acknowledge-acquisition": "continue",
    "replay-first-contact-to-map-offer": MAPS, "confirm-map-reply": "MAP_REPLY",
    "replay-accepted-incoming-map-exchange": MAPS + " share_maps",
    "accept-original-ai-treaty": "accept", "acknowledge-original-treaty-acceptance": "continue",
    "acknowledge-original-commerce": "continue", "refuse-original-ai-treaty": "decline",
    "end-original-conversation": "end_call", "open-original-commlink-status": "",
    "replay-verified-original-incoming-barter": INCOMING,
    "decline-barter-and-observe-original-data-request": "decline",
    "ask-hive-for-original-25-credit-expenses": "expenses",
    "confirm-technology-transfer-without-expenses": "transmit",
    "propose-original-reciprocal-technology-counteroffer": "reciprocal",
    "insist-on-reciprocal-price": "decline", "decline-original-follow-up-treaty": "decline",
    "replay-verified-incoming-call-and-declare-bilateral-vendetta": "STEP WAR",
    "open-original-incoming-channel": "open_channel", "acknowledge-original-greeting": "continue",
    "decline-original-technology-barter": "decline", "transmit-centauri-ecology": "transmit",
    "reject-original-technology-demand": "decline", "accept-original-blood-truce": "accept",
    "acknowledge-original-truce-notice": "continue",
    "declare-verified-third-faction-contacts": "THIRD",
    "switch-to-original-main-viewscreen": "open_channel", "acknowledge-hive-greeting": "continue",
    "confirm-accept-frequency-offer": "buy_frequency", "confirm-decline-frequency-offer": "decline",
    "decline-separate-technology-exchange": "decline", "decline-technology-appeal": "decline",
    "decline-separate-treaty-offer": "decline", "close-hive-channel": "end_call",
    "reopen-original-commlink": "", "open-commlink": "", "hail-yang": "open",
    "acknowledge-greeting": "continue", "decline-barter": "decline", "decline-appeal": "decline",
    "decline-treaty": "decline", "end-conversation": "end_call", "replay-original-treaty-acceptance": TREATY,
    "declare-and-verify-gaian-treasury": "GAIA_CREDITS", "declare-and-verify-hive-treasury": "HIVE_CREDITS",
    "open-proposal-menu": "proposal", "open-original-proposal-slate": "proposal",
    "open-gift-category-menu": "gift", "open-gift-amount-menu": "gift_energy",
    "confirm-energy-gift": "ENERGY_GIFT", "return-to-original-map": "END",
    "ask-for-energy": "loan", "request-loan": "loan_payments", "accept-original-loan": "accept",
    "open-original-gift-types": "gift", "confirm-original-technology-gift": "gift_research",
    "acknowledge-original-gift-receipt": "continue", "open-new-proposal-menu": "proposal",
    "ask-original-hive-for-pact": "pact", "confirm-original-goodwill-offer": "goodwill",
    "acknowledge-original-pact": "continue", "acknowledge-original-map-upload": "continue",
    "acknowledge-original-pact-summary": "continue",
    "request-pact": "pact", "offer-goodwill": "goodwill", "offer-threat": "threat",
    "acknowledge-hive-reply": "continue", "replay-verified-pact-and-map-share": PACT,
    "open-original-pact-cancellation": "cancel_pact", "decline-pact-dissolution": "retain",
    "acknowledge-hive-retention-reply": "continue", "confirm-original-pact-dissolution": "dissolve",
    "acknowledge-hive-pact-dissolution-reply": "continue", "acknowledge-operations-notice": "continue",
    "declare-and-read-back-hive-scout-in-gaian-territory": "PLACE",
    "declare-and-verify-third-faction-relationships": "THIRD",
    "open-original-attack-target-list": "joint_attack", "confirm-university-target": "target_2",
    "request-original-hive-price": "name_price", "confirm-original-technology-payment": "transmit",
    "acknowledge-original-hive-reply": "continue", "replay-original-joint-agreement": JOINT,
    "open-original-battle-plans-map-request": "battle_plans", "confirm-original-map-exchange": "share_maps",
    "acknowledge-original-deferred-briefing": "continue", "click-original-turn-complete": "",
    "confirm-original-turn-and-observe-the-opponents": "ROUND",
    "cancel-proposal-and-refresh-original-further-business": "cancel",
    "open-original-call-off-target-list": "call_off_vendetta",
}

def load(area, kind, name):
    prefix = "smacx-gog-2.0-" if kind == "observations" else ""
    return json.loads((TESTS / area / kind / f"{prefix}{name}.json").read_text())

def verified_cases(inputs, evidence):
    """The operation sequence must match the one used to capture each answer."""
    if evidence.get("repeat", 0) < 2:
        raise ValueError("Diplomacy reference was not repeat verified")
    records = {row["id"]: row for row in evidence["observations"]}
    if len(records) != len(inputs) or len(inputs) != len({c["id"] for c in inputs}):
        raise ValueError("Missing or duplicate reference case")
    for case in inputs:
        record = records[case["id"]]
        canonical = json.dumps(case, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        if hashlib.sha256(canonical).hexdigest() != record["case_sha256"]:
            raise ValueError("Recorded inputs differ for " + case["id"])
        yield case, record["output"]

def cases():
    sources = ["first-contact", "first-contact-active-channel", "first-contact-frequency",
               "first-contact-map-exchange", "first-contact-treaty-reply", "first-contact-tech-expenses",
               "first-contact-tech-for-truce", "hive-commlink-negotiation"]
    sources += ["ai-hive-" + tail for tail in ["energy-gift", "energy-loan", "gift-pact",
                "pact-counteroffer", "cancel-pact", "pact-withdrawal", "joint-attack", "battle-plans",
                "call-off-vendetta", "capital-guard"]]
    for name in sources:
        inputs = load("state_trace", "cases", name)["cases"]
        for case, output in verified_cases(inputs, load("state_trace", "observations", name)):
            yield name, case, output["checkpoints"]
    for name in ["hive-diplomacy-locations", "hive-treaty-acceptance"]:
        (case, output), = verified_cases(load("ui", "cases", name)["cases"], load("ui", "observations", name))
        trace = output["trace"]
        if name == "hive-diplomacy-locations":
            data = load("state_trace", "cases", "hive-commlink-negotiation")["cases"][0]["input"]
            actions = data["actions"]
        else:
            actions = [{"id": row["id"], "command": command} for row, command in zip(
                trace, ["open continue decline decline accept", "continue", "continue", "end_call"], strict=True)]
        yield name, {**case, "input": {"fixture": {}, "actions": actions}}, trace

def flatten(sequence):
    return ",".join(map(str, sequence))

def projection(state):
    relationships = state["diplomacy"]["relationships"]
    rows, economy = [], []
    for slot in range(1, 8):
        player = f"player:{slot}"
        rel = relationships[player]
        for j in range(8):
            rows.extend(rel[field][j] for field in FIELDS)
        economy.extend([rel["energy"], *state["research"][player]["owned_tech_ids"], -1])
    out = {"relationships": flatten(rows), "economy": flatten(economy)}
    if "map_knowledge" in state:
        m = state["map_knowledge"]
        masks = m.get("tile_visibility_masks")
        if masks is None:
            masks = [0] * m["tile_count"]
            for group in m["nonzero_tile_masks"]:
                for index in group["indices"]:
                    masks[index] = group["mask"]
        out["map"] = flatten([*masks, *m["traded_maps_masks_by_player"]])
    return out

def opening(incoming):
    suite = "first-contact" if incoming else "hive-commlink-negotiation"
    state = load("state_trace", "observations", suite)["observations"][0]["output"]["checkpoints"][0]["state"]
    result = []
    for i, base in enumerate(state["bases"], start=1):
        p = f"player:{i}"
        rel = state["diplomacy"]["relationships"][p]
        result.append([[[rel[k][j] for k in FIELDS] for j in range(8)], rel["energy"],
                       state["research"][p]["owned_tech_ids"], base["x"], base["y"]])
    return result

def gse(value):
    if isinstance(value, list):
        return "[" + ",".join(map(gse, value)) + "]"
    return str(value) if value >= 0 else f"(0-{abs(value)})"

def generate(name, case, checkpoints):
    case_id = case["id"]
    capital = name == "ai-hive-capital-guard"
    initial = opening(capital or name.startswith("first-contact"))
    fixture = case["input"]["fixture"]
    script = ["const behavior = #include('./_behavior');", f"behavior.scenario('{case_id}', () => {{",
              f"const f = #include('./_diplomacy_replay')({gse(initial)},{str(capital).lower()}); const game = f.game;"]
    controls = name in ("hive-diplomacy-locations", "hive-treaty-acceptance")
    if controls:
        script.append("const ui = #include('./_diplomacy_editor_replay')(f);")
    observations = []
    steps = {a["id"]: a for a in case["input"]["actions"]}
    for index, row in enumerate(checkpoints):
        action = steps[row.get("after_action", row["id"])]
        kind = action.get("kind", "")
        cmd = action.get("command", COMMANDS.get(kind))
        if cmd is None:
            if not kind.startswith(("focus-", "highlight-", "select-", "move-choice-focus")):
                raise ValueError(f"{case_id}: unmapped input {kind}")
            cmd = ""
        if controls and (kind == "open-commlink" or (index == 0 and name == "hive-treaty-acceptance")):
            script.append("ui.drawer();")
        if controls and kind == "select-treaty-refusal":
            script.append("ui.row(1);")
        for word in cmd.split():
            if controls:
                # The affirmative Treaty and End Call are default selections.
                # A highlight is a separate input, with no action committed.
                script.append("ui.button(game.get_player(1).get_faction().identity[0]);" if word == "open" else "ui.button('OK');")
                continue
            if word == "MAP_REPLY": word = "share_maps" if fixture["reply"] == "accept" else "decline"
            if word == "ENERGY_GIFT": word = f"energy_{fixture['gift_amount']}"
            if word == "END": word = "continue" if case_id.endswith("pact-threat") else "end_call"
            if word == "HOLD": script.append("f.hold();")
            elif word == "BILATERAL":
                for a,b in [(0,1),(1,0)]:
                    v = list(initial[a][0][b+1]); v[0] = fixture["bilateral_flags"]
                    script.append(f"f.declare_relationship({a},{b},{gse(v)});")
            elif word == "HIDE": script.append("f.hide_rival();")
            elif word == "STEP": script.append("f.step();")
            elif word == "PLACE": script.append("f.place();")
            elif word == "ROUND":
                script.append("game.event('complete_turn',{}); f.process_events(); test.assert(game.get_turn() == 2, 'Round advance');")
            elif word in ("GAIA_CREDITS", "HIVE_CREDITS"):
                gaia = word == "GAIA_CREDITS"
                key = "gaian_treasury_fixture" if gaia else "hive_treasury_fixture"
                script.append(f"f.balance({0 if gaia else 1},{fixture[key]['after']});")
            elif word in ("THIRD", "WAR"):
                if word == "WAR":
                    entries = [{"from": a, "to": b, "initial_status": 16} for a,b in [(1,2),(2,1)]]
                else: entries = fixture.get("third_party_relations") or fixture["hive_university_contact"]
                for edit in entries:
                    a, b = edit["from"] - 1, edit["to"] - 1
                    values = list(initial[a][0][b+1]); values[0] = edit["initial_status"]
                    if word == "WAR" and a == 0: values[5] = 1
                    script.append(f"f.declare_relationship({a},{b},{gse(values)});")
            else: script.append(f"f.reply('{word}');")
        if capital:
            state = row["state"]
            scout = next(u for u in state["units"] if u["owner"] == "player:2")
            city = next(b for b in state["bases"] if b["owner"] == "player:2")
            order = {0:"NO_ORDERS",2:"HOLD"}[scout["order_code"]]
            project = city["project"]["name"].upper().replace("-","_")
            values = {"capital": flatten([scout["x"], scout["y"], order, scout["movement_spent_thirds"],
                                          project, city["resources"]["minerals"]])}
        elif "ROUND" in cmd:
            rel = row["state"]["diplomacy"]["relationships"]
            state = row["state"]
            round_map = projection(state)["map"].split(",")
            size = state["map_knowledge"]["tile_count"]
            guards = []
            for slot in (2,3):
                unit = next(u for u in state["units"] if u["owner"] == f"player:{slot}")
                guards.extend([unit["x"],unit["y"],{0:"NO_ORDERS",2:"HOLD"}[unit["order_code"]],unit["movement_spent_thirds"]])
            values = {"counter": flatten(n for i in range(1,8) for n in rel[f"player:{i}"]["native_counter"]),
                      "guards": flatten(guards),
                      "vendettas": flatten([rel["player:2"]["status"][3],rel["player:3"]["status"][2]]),
                      "allies_map": flatten([*(int(v) & 6 for v in round_map[:size]), *round_map[size:size+2]])}
        elif "state" in row:
            state = row["state"]
            values = projection(state)
            values["session"] = str(bool(state["diplomacy"]["session"])).lower()
        else:
            values = {"pair": flatten(row["pair_status"]), "session": str(bool(row["session"])).lower()}
        if "state" in row:
            # The actors and cities were created in recorded owner-slot order.
            # Enumerate native IDs on the candidate so additions and removals
            # are visible even when the expected unit stays in its original slot.
            snap = row["state"]
            round_end = snap["turn"] == 2
            actors_key = "round_actors" if round_end else "actors"
            values[actors_key] = flatten(v for u in snap["units"] for v in
                                         (int(u["owner"].split(":")[1]), u["x"], u["y"]))
            values["cities"] = flatten(v for b in snap["bases"] for v in
                                       (int(b["owner"].split(":")[1]), b["x"], b["y"], b.get("population","?")))
        if name == "ai-hive-pact-withdrawal":
            scout = next(u for u in state["units"] if u["owner"] == "player:2")
            values["scout"] = flatten([scout["x"],scout["y"]])
        if controls:
            geometry = row.get("native_geometry", row)
            values["modal"] = values["session"]
            if geometry.get("native_list"):
                values["control_count"] = str(geometry["native_list"]["count"])
                values["control_selection"] = str(geometry["native_list"]["selected"])
                # Compare the visible labels by semantic role. Captures retain
                # role IDs instead of the original narrative/glyph strings.
                values["rows"] = ",".join(choice["id"] for choice in row["paint"]["choices"])
        for field in values:
            expr = {
                "session": "#to_string(game.diplomacy.view(0).stage != 'closed')",
                "actors": "f.actors()", "round_actors": "f.actors()", "cities": "f.cities()",
                "capital": "f.capital()",
                "guards": "f.guard_read(1) + ',' + f.guard_read(2)",
                "vendettas": "#to_string(game.diplomacy.flags(1,2)) + ',' + #to_string(game.diplomacy.flags(2,1))",
                "allies_map": "f.diplomacy_projection('map')",
                "scout": "#to_string(f.scout().x) + ',' + #to_string(f.scout().y)",
                "pair": "#to_string(game.diplomacy.flags(0,1)) + ',' + #to_string(game.diplomacy.flags(1,0))",
            }.get(field, f"f.diplomacy_projection('{field}')")
            if controls and field in ("control_count", "control_selection", "rows", "modal"):
                expr = f"ui.inspect('{field}')"
            script.append(f"#print('DIP {index} {field} ' + {expr});")
        observations.append((index, row["id"], values))
    script.extend(["f.retire();", "}); behavior.finish();"])
    return "\n".join(script), observations

def flags_cases():
    inputs = json.loads((HERE/"relationship-flags-cases.json").read_text())["cases"]
    references = json.loads((HERE/"smacx-gog-2.0-relationship-flags.json").read_text())
    for case, output in verified_cases(inputs, references):
        cid = case["id"]
        initial = opening(False)
        matrix = [[[0,0,0,0,0,-1] for _ in range(8)] for _ in range(7)]
        for cell in case["input"]["initial"]:
            row = matrix[cell["from"]-1][cell["to"]]
            row[0], row[2] = cell["status"], cell["native_counter"]
        for i, row in enumerate(matrix):
            initial[i][0] = row
        lines = ["const behavior = #include('./_behavior');", f"behavior.scenario('{cid}', () => {{",
                 f"const f = #include('./_diplomacy_replay')({gse(initial)},false);"]
        expected = []
        for act, point in zip(case["input"]["actions"], output["checkpoints"], strict=True):
            i = point["step"]
            args = f"{act['from']-1},{act['to']-1},{act['mask']}"
            values = {}
            if act["kind"] == "set":
                lines.append(f"f.relationship_flags({args},{str(act['enabled']).lower()});")
            else:
                lines.append(f"#print('DIP {i} mask ' + #to_string(f.relationship_flags({args})));")
                values["mask"] = str(point["matched_mask"])
            for edit in point["changed_relationships"]:
                row = matrix[edit["from"]-1][edit["to"]]
                row[0], row[2] = edit["status"], edit["native_counter"]
            values["relationships"] = flatten(v for row in matrix for r in row for v in r)
            lines.append(f"#print('DIP {i} relationships ' + f.diplomacy_projection('relationships'));")
            expected.append((i,f"step-{i}",values))
        lines.append("f.retire(); }); behavior.finish();")
        yield cid,"\n".join(lines),expected

def rendered_roles(labels, stage):
    roles = {"AGREE TO EXCHANGE TECHNOLOGIES": "accept-exchange", "CONSULT DATALINKS": "consult-datalinks",
             "ACCEPT": "accept-treaty", "END CALL": "end-call", "I HAVE A PROPOSAL": "make-proposal",
             "REQUEST WITHDRAWAL OF UNITS FROM OUR TERRITORY": "protest-territory",
             "REQUEST 25 CREDITS FOR EXPENSES": "request-payment"}
    def role(label):
        if label == "DECLINE":
            return {"tech-barter": "decline-exchange", "tech-appeal": "decline-request"}.get(stage, "refuse-treaty")
        if label.startswith("TRANSMIT "):
            return "gift-technology"
        if label.startswith("REQUEST ") and label.endswith(" IN EXCHANGE"):
            return "request-exchange"
        return roles.get(label, label)
    return ",".join(role(label) for label in labels.split(","))


def replay(args):
    with tempfile.TemporaryDirectory(prefix="glsmac-negotiation-") as temp:
        dest = Path(temp)
        selected = [(s,c,r) for s,c,r in cases() if not args.case or args.case in c["id"] or s == args.case]
        compiled = [(c["id"],*generate(s,c,r)) for s,c,r in selected]
        compiled.extend(row for row in flags_cases() if not args.case or args.case == "flags" or args.case in row[0])
        compiled.extend(row for row in editor_cases() if not args.case or args.case == 'editors' or args.case in row[0])
        if not compiled: raise ValueError("No matching cases")
        if args.validate_only:
            print(f"Validated {len(compiled)} case inputs (no candidate execution)")
            return
        runtime = args.runtime.resolve()
        scripts = {str(f.relative_to(ROOT)):f.read_text() for sub in ("tests","default")
                   for f in (ROOT/"GLSMAC_data"/sub).rglob("*.gls.js")}
        package_dir = runtime.parent/"scripts"
        if not (package_dir/"manifest.json").is_file(): package_dir = ROOT/"GLSMAC_data/standard-js"
        manifest_bytes = (package_dir/"manifest.json").read_text()
        manifest = json.loads(manifest_bytes)
        prefix = "GLSMAC_data/standard-js/"
        scripts[prefix+"manifest.json"] = manifest_bytes
        for name, digest in manifest["artifacts"].items():
            key = manifest["root"]+"/"+name
            contents = (package_dir/key).read_bytes()
            if hashlib.sha256(contents).hexdigest() != digest: raise ValueError(f"Damaged packaged script {key}")
            scripts[prefix+key] = contents.decode()
        script_path = "GLSMAC_data/tests/diplomacy_replay.gls.js"
        if runtime.suffix != ".js":
            for key, contents in scripts.items():
                target = dest/key; target.parent.mkdir(parents=True,exist_ok=True); target.write_text(contents)
        checked = 0
        city_records = populations = actor_records = strict_positions = open_positions = divergent_positions = 0
        for cid, source, expected in compiled:
            if runtime.suffix == ".js":
                frozen = dest/"snapshot.json"
                frozen.write_text(json.dumps({**scripts,script_path:source}))
                stdin = json.dumps(dict(runtime=str(runtime),snapshot=str(frozen),script=script_path,prefix=str(dest/"prefix")))
                command = ["node", str(TESTS/"gse-worker.cjs")]
            else:
                (dest/script_path).write_text(source)
                stdin = None
                command = [str(runtime),"--gse-tests","--gse-tests-script",script_path,"--quiet","--prefix",str(dest/"prefix")]
            r = subprocess.run(command, cwd=dest, input=stdin, text=True, capture_output=True, timeout=90)
            actual = {}
            for line in r.stdout.splitlines():
                if "DIP " in line:
                    _, value = line.split("DIP ",1)
                    idx,key,value = value.split(" ",2)
                    if key == "allies_map":
                        masks = value.strip().split(",")
                        if len(masks) != 1607: raise AssertionError("Incomplete turn-two native knowledge census")
                        value = flatten([*(int(v) & 6 for v in masks[:1600]), *masks[1600:1602]])
                    actual[int(idx), key] = value.strip()
            if r.returncode or "All tests passed." not in r.stdout or "TEST FAILED" in r.stdout:
                raise RuntimeError(cid+"\n"+"\n".join(l for l in (r.stdout+r.stderr).splitlines() if "DIP " not in l)[-6000:])
            for idx, point, fields in expected:
                for key, value in fields.items():
                    observed = actual.get((idx,key),"")
                    if key == "rows" and cid in ("original-hive-diplomacy-refusal-locations", "original-hive-treaty-acceptance-locations"):
                        observed = rendered_roles(observed, point)
                    if key == "cities":
                        ref = value.split(","); got = observed.split(",")
                        if len(got) != len(ref) or len(ref) % 4:
                            raise AssertionError(f"{cid}/{point}: city census length {len(got)} != {len(ref)}")
                        city_records += len(got)//4
                        for j in range(0,len(ref),4):
                            if got[j:j+3] != ref[j:j+3]:
                                raise AssertionError(f"{cid}/{point}: city owner/location {got[j:j+3]} != {ref[j:j+3]}")
                            if ref[j+3] != "?":
                                populations += 1
                                if got[j+3] != ref[j+3]:
                                    raise AssertionError(f"{cid}/{point}: player:{ref[j]} population {got[j+3]} != {ref[j+3]}")
                        continue
                    elif key in ("actors","round_actors"):
                        ref = list(map(int,value.split(","))); got = list(map(int,observed.split(",")))
                        if len(got) != len(ref) or len(ref) % 3 or got[::3] != ref[::3]:
                            raise AssertionError(f"{cid}/{point}: candidate owners {got[::3]} differ from {ref[::3]}")
                        actor_records += len(got)//3
                        for j in range(0,len(ref),3):
                            owner = ref[j]
                            in_scope = key == "actors" or owner in (1,2) or (owner == 3 and "battle-plans" in cid)
                            if in_scope:
                                strict_positions += 1
                                if got[j+1:j+3] != ref[j+1:j+3]:
                                    raise AssertionError(f"{cid}/{point}: player:{owner} location {got[j+1:j+3]} != {ref[j+1:j+3]}")
                            else:
                                open_positions += 1
                                if got[j+1:j+3] != ref[j+1:j+3]:
                                    divergent_positions += 1
                                    print(f"OPEN {cid}/{point} player:{owner} original {ref[j+1:j+3]} candidate {got[j+1:j+3]}",flush=True)
                        continue
                    if observed != value:
                        diffs = [(i,a,b) for i,(a,b) in enumerate(zip(value.split(','), observed.split(','))) if a!=b][:6]
                        raise AssertionError(f"{cid}/{point}/{key}: [index, reference, candidate] {diffs}; lengths {len(value)}, {len(observed)}")
            checked += len(expected)
            print(f"{cid}: {len(expected)} checkpoints",flush=True)
        print(f"{len(compiled)} cases, {checked} diplomatic state checkpoints")
        print(f"Physical census: {city_records} city owners/locations, {populations} populations, "
              f"{actor_records} unit owners, {strict_positions} strict unit locations; "
              f"{open_positions} additional MY2102 unit locations sampled, {divergent_positions} different")
        artifacts = [runtime, package_dir/"manifest.json"]
        if runtime.suffix == ".js": artifacts.append(runtime.with_suffix(".wasm"))
        for artifact in artifacts:
            print(f"{artifact.name} SHA-256 {hashlib.sha256(artifact.read_bytes()).hexdigest()}")

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime",type=Path,default=ROOT/"build/wasm/bin/GLSMAC.js")
    parser.add_argument("--case",help="run one suite or matching case IDs")
    parser.add_argument("--validate-only",action="store_true")
    replay(parser.parse_args())
