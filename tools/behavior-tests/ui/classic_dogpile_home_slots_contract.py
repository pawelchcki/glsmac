"""Apply separately observed Classic unit homes to a verified Dogpile world."""

from hashlib import sha256

from protocol import ProtocolError, canonical


def state_digest(state):
    return sha256(canonical(state).encode("utf-8")).hexdigest()


def resolve_home(bases, home):
    if type(home) is not int or home < -1 or home >= len(bases):
        raise ProtocolError("observed Classic home slot is outside the checkpoint's base roster")
    if home == -1:
        return None
    base = bases[home]
    if base["native_slot"] != home:
        raise ProtocolError("Classic home slot does not identify its original base row")
    return {"id": base["id"], "name": base["name"]}


def corrected_world(legacy, correction):
    """Return the known world with just its individually observed home slots corrected."""
    if state_digest(legacy) != correction["legacy_world_sha256"]:
        raise ProtocolError("Classic home observations refer to a different legacy world")

    units, rows = legacy["units"], correction["units"]
    if len(units) != len(rows):
        raise ProtocolError("Classic home observation does not cover the selected unit table")
    corrected = []
    for unit, observed in zip(units, rows, strict=True):
        if (observed["unit_id"], observed["native_slot"], observed["legacy_byte_12"]) != (
            unit["id"], unit["native_slot"], unit["home_slot"],
        ):
            raise ProtocolError("Classic home observation does not identify its original unit row")
        home = observed["home_slot"]
        if observed["home_base"] != resolve_home(legacy["bases"], home):
            raise ProtocolError("Classic home observation does not identify its original base row")
        corrected.append({**unit, "home_slot": home})

    result = {**legacy, "units": corrected}
    if state_digest(result) != correction["corrected_world_sha256"]:
        raise ProtocolError("corrected Classic world does not match the observed home rows")
    return result
