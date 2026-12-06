"""Fresh copies of an invented four-turn world and its malformed variants."""

from collections.abc import Iterator
from copy import deepcopy
from pathlib import Path

from compare import read_json
from state_trace.schema import validate_reference_output

FIXTURES = Path(__file__).with_name("fixtures")


def load_fixture() -> dict:
    """Load the wire input and output and verify the full declared checkpoint plan."""
    case_input = read_json(FIXTURES / "case-input.json")
    output = read_json(FIXTURES / "trace.json")
    validate_reference_output(output, case_input)
    return {"input": case_input, "output": output}


def _states() -> dict:
    return {point["id"]: point["state"] for point in load_fixture()["output"]["checkpoints"]}


def _replace(source: dict, path: list, value: object) -> dict:
    state = deepcopy(source)
    parent = state
    for key in path[:-1]:
        parent = parent[key]
    parent[path[-1]] = value
    return state


def boundary_examples() -> Iterator[tuple[str, list, dict]]:
    """Yield (checkpoint ID, field path, state) for individual legal wire values."""
    states = _states()
    for example in read_json(FIXTURES / "boundaries.json"):
        point, path = example["checkpoint"], example["path"]
        for value in example["values"]:
            yield point, path, _replace(states[point], path, value)


def rejection_examples() -> Iterator[tuple[str, str, dict, str]]:
    """Yield (label, checkpoint ID, malformed state, expected validator message)."""
    states = _states()
    for example in read_json(FIXTURES / "rejections.json")["mutations"]:
        point = example["checkpoint"]
        state = _replace(states[point], example["path"], example["value"])
        yield example["label"], point, state, example["error"]
