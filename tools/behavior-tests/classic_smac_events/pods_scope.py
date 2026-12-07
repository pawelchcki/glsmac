"""Identify edition-specific features in a paired raw-input observation."""

from planet_events.pods_original import ALGORITHM as PODS
from planet_events.rules_original import ALGORITHM as RULES


def projection(case):
    algorithm, data = case["algorithm"], case["input"]
    if algorithm == PODS:
        query = data["query"]
        if query == "monolith" and data["brood_pit"]:
            return ("Classic has no Brood Pit",)
        if query == "artifact_leap":
            slots = (data["available_weapon"], (data["available_weapon"] + 1) % 26)
            if max(slots) >= 21:
                return ("one or both weapon rows fall outside the 21-slot Classic table",)
            if max(slots) >= 12:
                return ("the synthetic weapon rows occupy differently numbered stock components",)
        if query == "artifact_study":
            reasons = []
            if data["expansion"]:
                reasons.append("Classic has no expansion-mode switch")
            if data["enabled"] & 8 or data["ownership"] & 32:
                reasons.append("technology 80 occupies a user slot in Classic")
            return tuple(reasons)
        if query == "artifact_base" and data["production_id"] < -38:
            return ("raw queue IDs use edition-specific project numbering",)
    if algorithm == RULES:
        if data["operation"] == "ballot" and data["aliens"]:
            return ("Classic has only terrestrial faction slots",)
        if data["operation"] == "transcending" and data["bases"]:
            return ("raw production IDs use edition-specific Ascent numbering",)
    return ()
