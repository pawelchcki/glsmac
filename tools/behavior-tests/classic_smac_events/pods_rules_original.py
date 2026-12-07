"""Fingerprint-gated Classic pod and game rules recorder."""

from pathlib import Path

from classic_smac import combat as layout, core, runtime
from classic_smac_combat import crt
from combat.trace_runner import source_hash
from combat_tactical import checkpoints
from economy import blocks
from classic_smac_deep import diplomacy_pricing
import original
from classic_smac_events import events, pods, rules
from planet_events import pods_original, rules_original

FUNCTIONS = {pods.ALGORITHM: pods.FUNCTIONS, rules.ALGORITHM: rules.FUNCTIONS}


def validate(algorithm, data):
    if algorithm == pods.ALGORITHM:
        pods_original.validate_case({"algorithm": algorithm, "input": data})
    else:
        rules_original.validate_input(data)


def observe(oracle, algorithm, data):
    if algorithm == pods.ALGORITHM:
        return pods.observe(oracle, data)
    return rules.observe(oracle, data)


def metadata():
    sources = (pods, rules, events, runtime, original, layout, core, crt, diplomacy_pricing,
               checkpoints, blocks, pods_original, rules_original)
    return {"adapter_sha256": source_hash(__file__),
            "sources": {Path(m.__file__).stem: source_hash(m.__file__) for m in sources}}


if __name__ == "__main__":
    raise SystemExit(runtime.run(observe, FUNCTIONS, validate, metadata=metadata()))
