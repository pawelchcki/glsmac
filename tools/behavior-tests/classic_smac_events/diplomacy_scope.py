"""Identify SMAX-only input conditions in the four paired diplomacy catalogs."""

from . import diplomacy_acquisition, diplomacy_probe, diplomacy_treaty


def projection(case):
    values = case["input"]
    algorithm = case["algorithm"]
    mode = values.get("mode", values.get("operation"))
    reasons = []
    if algorithm == diplomacy_treaty.ALGORITHM and mode == "contact":
        if values["alien_mask"] or values["progenitor_psych_owners"]:
            reasons.append("Classic contact uses human factions and has no Progenitor language gate.")
    elif algorithm == diplomacy_acquisition.ALGORITHM:
        if mode == "setup" and (values["expansion"] or values["alien"]):
            reasons.append("Classic setup has ordinary faction bonuses and no Progenitor technology grants.")
        if mode == "grant" and 78 <= values["tech"] <= 86:
            reasons.append("The same synthetic technology ID occupies a user slot in Classic.")
    elif algorithm == diplomacy_probe.ALGORITHM:
        if mode == "base_menu" and (values["expansion"] or values["captive_slot"] >= 0):
            reasons.append("Classic base probes have no expansion switch or captured-leader action.")
        if mode == "field":
            if values["target_kind"] == "spore_launcher":
                reasons.append("Classic receives the synthetic design in slot 15, which has no stock Spore Launcher.")
            if values["enhanced"] or values["net_hack"]:
                reasons.append("Algorithmic Enhancement and Nethack Terminus are absent from Classic.")
            if values["cost_percent"] != 100:
                reasons.append("Classic has no faction PROBECOST percentage modifier.")
    return tuple(reasons)
