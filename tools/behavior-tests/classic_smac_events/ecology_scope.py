"""Flag edition-specific controls among the paired ecology fixtures."""

from planet_events.climate_original import ALGORITHM as CLIMATE
from planet_events.native_original import ALGORITHM as CAPTURE


def projection(case):
    values = case["input"]
    reasons = []
    if case["algorithm"] == CAPTURE:
        if set(values["stack"]).intersection((14, 15, 19)):
            reasons.append("Classic uses synthetic designs in expansion-native prototype slots")
        if values["installations"] & 1:
            reasons.append("Brood Pit has no Classic facility counterpart")
    if case["algorithm"] == CLIMATE:
        if values["operation"] == "spawn" and values["expansion"]:
            reasons.append("expansion-enabled spawn selection has no Classic switch")
        if values["operation"] == "pearls" and values["prototype"] in (14, 15):
            reasons.append("Classic uses synthetic designs in expansion-native prototype slots")
    return tuple(reasons)
