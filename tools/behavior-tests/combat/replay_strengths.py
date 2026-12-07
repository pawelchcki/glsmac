"""Replay all ordered raw-strength calls against the staged candidate policy."""
import argparse
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = """
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const {basic} = await import(pathToFileURL(process.argv[1]));
const flags = {soporific_gas: 24n, dissociative_wave: 25n};
const results = JSON.parse(fs.readFileSync(0, 'utf8')).map(c => {
  const units = c.input.units.map(u => ({
    offense: BigInt(u.weapon_offense), defense: BigInt(u.armor_defense),
    morale: BigInt(u.unit_morale), social: BigInt(u.social_morale), faction: BigInt(u.faction_morale),
    flags: u.abilities.reduce((word, a) => word | (1n << flags[a]), 0n),
    planet: 0n, land: true, air: false, mobile: false,
  }));
  const checkpoints = [], slots = [-1,-1];
  for (const actor of [0,1]) {
    const other = 1 - actor;
    const value = basic({attacker: units[actor], defender: units[other]});
    slots[0] = Number(value.attack_morale);
    checkpoints.push({kind:'offense',actor,other,strength:Number(value.offense),morale_output:[...slots]});
    slots[1] = Number(value.defense_morale);
    checkpoints.push({kind:'defense',actor:other,other:actor,strength:Number(value.defense),morale_output:[...slots]});
  }
  return {id:c.id,output:{checkpoints}};
});
process.stdout.write(JSON.stringify(results));
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, default=Path(os.environ.get("WASM_APP_DIR", ROOT / "build/wasm/bin")) / "scripts")
    stage = parser.parse_args().stage
    package = json.loads((stage / "manifest.json").read_text())["root"]
    cases = json.loads((HERE / "basic-strengths-cases.json").read_text())["cases"]
    expected = json.loads((HERE / "smacx-gog-2.0-basic-strengths.json").read_text())["observations"]
    process = subprocess.run(
        ["node", "--input-type=module", "-e", RUN, str((stage / package / "game/combat.js").resolve())],
        input=json.dumps(cases), text=True, capture_output=True, check=True,
    )
    actual = json.loads(process.stdout)
    if actual != [{k: row[k] for k in ("id", "output")} for row in expected]:
        raise SystemExit(f"Strength replay mismatch: {actual}")
    print(f"{len(actual)} cases, {sum(len(row['output']['checkpoints']) for row in actual)} ordered checkpoints passed")


if __name__ == "__main__":
    main()
