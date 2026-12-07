"""Check GLSMAC's unit-card home against the corrected Classic Dogpile relationships.

The recorded base directory and corrected home slots are input state. Each
distinct slot is assigned to a native unit and read through the shipped HUD
projection. Only the resulting home names are compared with the recording.
"""

import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import fast


def literal(value):
    if isinstance(value, str):
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if isinstance(value, list):
        return "[" + ",".join(literal(item) for item in value) + "]"
    return "(0 - 1)" if value == -1 else str(value)


def replay(runtime):
    directory = Path(__file__).parent
    records = json.loads((directory / "observations/smac-gog-classic-dogpile-home-slots.json").read_text())["observations"]
    cases = json.loads((directory / "cases/classic-dogpile-home-slots.json").read_text())["cases"]
    records = {row["id"]: row["output"] for row in records}
    expected = []
    directories = []
    painted = []
    for case in cases:
        output = records[case["id"]]
        if output["native_unit_fields"]["home_slot"] != 46:
            raise ValueError("Missing corrected Classic home field")
        source = (directory / output["legacy"]["file"]).read_bytes()
        if hashlib.sha256(source).hexdigest() != output["legacy"]["observation_sha256"]:
            raise ValueError("Dogpile base directory changed")
        for cp in output["checkpoints"]:
            world = json.loads(source)
            for key in cp["legacy_state_pointer"].strip("/").split("/"):
                world = world[int(key) if isinstance(world, list) else key]
            bases = [[base["native_slot"], base["name"]] for base in world["bases"]]
            if bases not in directories:
                directories.append(bases)
            index = directories.index(bases)
            for unit in cp["units"]:
                slot = unit["home_slot"]
                expected.append((index, slot, unit["home_base"]["name"] if slot >= 0 else "Independent"))
                hud = output["painted_home_match"]
                if hud["checkpoint"] == cp["id"] and hud["unit_id"] == unit["unit_id"]:
                    painted.append((index, slot, hud["painted_home"]["label"]))

    # Use a compact synthetic city layout. No legacy binary, save or original
    # engine loads here. Slot zero is a city, while -1 is an Independent unit.
    script = """
const behavior = #include('./_behavior');
const hud = #include('../default/game/unit_home');
const directories = DIRECTORY_INPUT;
let index = 0;
for (directory of directories) {
    const set_id = index + 0;
    behavior.scenario('Dogpile home directory ' + #to_string(set_id), () => {
        const f = test.selection_fixture('Fixture Base',16);
        f.enable_economy();
        const unit = f.game.get_um().get_unit(f.unit_id);
        for (row of directory) {
            const slot = row[0];
            const x = (slot % 8) * 2; const y = 4 + 2 * (slot / 8);
            let city = null;
            f.with_write(() => {
                city = f.game.get_bm().spawn_base(f.owner,f.game.get_tm().get_tile(x,y),{name:row[1],facilities:[]});
                unit.set_terraform_home(city.id);
            });
            test.assert(city != null && unit.get_home_base_id() == city.id);
            #print('DOGPILE_HOME ' + #json_text_exact([set_id, slot, hud(f.game,unit)]));
        }
        f.with_write(() => { unit.set_terraform_home(0); });
        #print('DOGPILE_HOME ' + #json_text_exact([set_id, (0 - 1), hud(f.game,unit)]));
    }); index++;
}
""".replace("DIRECTORY_INPUT", literal(directories))
    suite = {"id": "dogpile-home", "script": "GLSMAC_data/tests/dogpile_home_projection.gls.js",
             "domains": ["gameplay", "ui"], "evidence": "glsmac-regression"}
    with tempfile.TemporaryDirectory() as work:
        sources = fast.create_snapshot()
        sources[suite["script"]] = script
        snapshot = Path(work) / "scripts.json"
        snapshot.write_text(json.dumps(sources))
        run = fast.run_suite(suite, runtime.resolve(), snapshot, Path(work), 120)
        log = (Path(work) / "dogpile-home.log").read_text()
        if run["status"] != "passed":
            raise ValueError(log)
    names = {}
    for line in log.splitlines():
        if "DOGPILE_HOME " in line:
            index, slot, name = json.loads(line.split("DOGPILE_HOME ", 1)[1])
            names[index, slot] = name
    for index, slot, name in expected:
        if names[index, slot] != name:
            raise ValueError(f"Incorrect Dogpile home {index}, {slot}: {names[index, slot]!r} != {name!r}")
    for index, slot, name in painted:
        if names[index, slot].upper() != name:
            raise ValueError(f"Incorrect painted home for slot {slot}")
    print(f"{len(expected)} corrected unit home relationships, {len(painted)} painted names across five Dogpile checkpoints match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
