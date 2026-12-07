"""Fingerprint-gated probes of Classic diplomacy, council and probe-team helpers."""

from classic_smac.runtime import run
from classic_smac_deep import diplomacy_atrocity as atrocity
from classic_smac_deep import diplomacy_morale as morale
from classic_smac_deep import diplomacy_pricing as pricing
from classic_smac_deep import diplomacy_relations as relations
from diplomacy_probe import (
    atrocity_original, council_original, friction_original, morale_original, pricing_original,
)
from protocol import ProtocolError


CONTRACTS = {
    friction_original.ALGORITHM: (friction_original, relations.observe_friction,
                                 (relations.CAUSE, relations.MOOD, relations.PATIENCE)),
    council_original.ALGORITHM: (council_original, relations.observe_council,
                                (relations.VOTES, relations.ELIGIBLE)),
    pricing.ALGORITHM: (pricing_original, pricing.observe, pricing.FUNCTIONS),
    morale.ALGORITHM: (morale_original, morale.observe, morale.FUNCTIONS),
    atrocity.ALGORITHM: (atrocity_original, atrocity.observe, atrocity.FUNCTIONS),
}
FUNCTIONS = {key: value[2] for key, value in CONTRACTS.items()}


def validate(algorithm, data):
    contract = CONTRACTS[algorithm][0]
    contract.validate_case({"algorithm": contract.ALGORITHM, "input": data})
    if contract == council_original and data["aliens"]:
        raise ProtocolError("Classic council requires seven terrestrial factions")
    if contract == morale_original and (data["algorithmic_enhancement"] or data["target_base"] == "covert_ops"):
        raise ProtocolError("expansion-only probe equipment or facility")
    if contract == atrocity_original and not data["skip_species_check"]:
        raise ProtocolError("Classic atrocity fixtures omit species checks")


def observe(oracle, algorithm, data):
    return CONTRACTS[algorithm][1](oracle, data)


if __name__ == "__main__":
    raise SystemExit(run(observe, FUNCTIONS, validate))
