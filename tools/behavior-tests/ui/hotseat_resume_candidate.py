"""Compare protected local-seat recovery in two independent WASM processes."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))
import fast


def replay(runtime):
    case = json.loads((DIRECTORY / "cases/classic-hotseat-save-resume.json").read_text())["cases"][0]
    records = json.loads((DIRECTORY / "observations/smac-gog-classic-hotseat-save-resume.json").read_text())
    output = next(r["output"] for r in records["observations"] if r["id"] == case["id"])
    paints = {r["id"]: r["paint"] for r in output["trace"]}
    filename = output["persistence"]["save_name"]
    with tempfile.TemporaryDirectory() as work:
        profile = Path(work)
        snapshot = profile / "scripts.json"
        snapshot.write_text(json.dumps(fast.create_snapshot()))
        args = dict(runtime=str(runtime.resolve()), prefix=work, snapshot=str(snapshot),
                    script="GLSMAC_data/tests/hotseat_resume.gls.js")
        saved_actors = None
        for mode in ("write", "read"):
            proc = subprocess.run(["node", str(DIRECTORY / "queue_persistence_worker.cjs"),
                                   str(runtime.resolve()), work, mode, filename], input=json.dumps(args),
                                  capture_output=True, text=True, timeout=180)
            data = proc.stdout + proc.stderr
            if proc.returncode:
                raise RuntimeError(data[-6500:])
            def rows(marker):
                return [json.loads(line.split(marker, 1)[1]) for line in data.splitlines() if marker in line]
            for name, state in rows("HOTSEAT_STATE "):
                paint = paints[name]
                year = paint["campaign"]["year"] if "campaign" in paint else paint["year"]
                assert year["label"] == f"MISSION YEAR {state[0]}"
                assert state[1] == (1 if name == "hive-resumed" else 0)
                assert state[2] == paint.get("campaign_values_hidden", False)
            assert len(rows("HOTSEAT_STATE ")) == (5 if mode == "write" else 4)
            slot, = rows("HOTSEAT_SLOT ")
            assert slot == [filename, int(paints["load-summary"]["year"]["label"].split()[-1]),
                            paints["load-summary"]["title"]["label"].split()[-1].title(), True]
            if mode == "write":
                saved_actors, = rows("HOTSEAT_WRITE ")
                archive = (profile / "saves" / filename).read_bytes()
                assert b"synthetic local test" not in archive
            restored, = rows("HOTSEAT_READ ")
            assert restored == saved_actors
            for actor, name in zip(restored, ("gaian-resumed", "hive-resumed"), strict=True):
                assert actor[2] == paints[name]["scout"]["order"]["label"]
            assert archive == (profile / "saves" / filename).read_bytes()
            print(f"{mode}: slot summary, both Scout orders and positions, "
                  f"{len(rows('HOTSEAT_STATE '))} handoff/active projections, "
                  f"{fast.parse_output(data)['assertions']} GSE assertions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", required=True, type=Path)
    replay(parser.parse_args().runtime)
