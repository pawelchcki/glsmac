"""Classic social engineering, human hurry and base energy original-game adapter."""

from economy import economy_energy_original as energy_contract
from economy import economy_hurry_original as hurry_contract
from economy import economy_social_original as social_contract
from protocol import ProtocolError

from classic_smac import economy_energy, economy_hurry, economy_social
from classic_smac.runtime import run

SOCIAL, ENERGY, HURRY = social_contract.ALGORITHM, energy_contract.ALGORITHM, hurry_contract.ALGORITHM
FUNCTIONS = {SOCIAL: economy_social.FUNCTIONS, ENERGY: economy_energy.FUNCTIONS, HURRY: economy_hurry.FUNCTIONS}


def validate(algorithm, values):
    if algorithm == SOCIAL:
        social_contract.validate({"algorithm": algorithm, "input": values})
        if values["faction"] not in economy_social.FACTIONS:
            raise ProtocolError("expected a Classic faction")
    elif algorithm == HURRY:
        hurry_contract.validate(values)
        if values["item"] not in economy_hurry.ITEMS:
            raise ProtocolError("unsupported Classic hurry item")
    elif algorithm == ENERGY:
        energy_contract.validate_input(values)
    else:
        raise ProtocolError("unknown Classic economy contract")


def probe(oracle, algorithm, values):
    if algorithm == SOCIAL:
        return economy_social.observe(oracle, algorithm, values)
    if algorithm == HURRY:
        return economy_hurry.observe(oracle, values)
    return economy_energy.observe(oracle, values)


if __name__ == "__main__":
    raise SystemExit(run(probe, FUNCTIONS, validate, metadata={"stock_social_sources": economy_social.SOURCES}))
