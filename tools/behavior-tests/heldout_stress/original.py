"""Route mixed suites to the verified standalone original adapter CLIs."""

import argparse
from collections import defaultdict
import hashlib
from pathlib import Path
import shlex
import sys

from compare import run_probe, validate_reference_metadata
from protocol import ProtocolError, load_request, write_response


EXECUTABLE_SHA256 = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
ADAPTERS = {
    "ai.design_armor_budget.v1": "ai_mapgen.design_original",
    "ai.design_best_reactor.v1": "ai_mapgen.design_original",
    "ai.design_pick_chassis.v1": "ai_mapgen.design_original",
    "ai.design_weapon_budget.v1": "ai_mapgen.design_original",
    "base.facility_upkeep.v1": "units_facilities.upkeep_original",
    "base.nutrient_growth_decision.v1": "units_facilities.growth_original",
    "combat.artillery_strengths.v1": "combat.combat_artillery_original",
    "combat.base_morale_modifiers.v1": "combat.combat_morale_original",
    "combat.interceptor_dispatch.v1": "combat.combat_interception_original",
    "combat.strategic_psi.v1": "combat.combat_psi_original",
    "combat.terrain_defense.v1": "combat.combat_terrain_original",
    "diplomacy.council_votes_and_eligibility.v1": "diplomacy_probe.council_original",
    "diplomacy.friction_mood_patience.v1": "diplomacy_probe.friction_original",
    "diplomacy.two_party_atrocity.v1": "diplomacy_probe.atrocity_original",
    "economy.base_eco_damage.v1": "economy.economy_ecology_original",
    "economy.base_energy_allocation.v1": "economy.economy_energy_original",
    "economy.base_hurry.v1": "economy.economy_hurry_original",
    "economy.garrison_support_psych.v1": "economy.economy_garrison_original",
    "economy.stock_social_ratings_and_upheaval.v1": "economy.economy_social_original",
    "faction.score_and_rankings.v1": "ai_mapgen.score_original",
    "map.seeded_bonus_pod.v1": "ai_mapgen.map_original",
    "map.tile_climate_edit.v1": "ai_mapgen.map_original",
    "map.tile_elevation.v1": "ai_mapgen.map_original",
    "map.zone_of_control.v1": "ai_mapgen.zoc_original",
    "probe.base_mind_control_price.v1": "diplomacy_probe.pricing_original",
    "probe.morale_and_mission_rates.v1": "diplomacy_probe.morale_original",
    "score.endgame_rating.v1": "world_rules.world_faction_actions_original",
    "score.scenario_objective_count.v1": "world_rules.world_faction_actions_original",
    "smax.faction_rule_effects.v1": "smax_expansion.factions_original",
    "smax.manifold_nexus_roster.v1": "smax_expansion.nexus_original",
    "smax.progenitor_generators_and_council.v1": "smax_expansion.alien_original",
    "smax.project_energy_and_redundancy.v1": "smax_expansion.projects_original",
    "smax_expansion.native.v1": "smax_expansion.native_original",
    "technology.ai_valuation_and_selection.v1": "ai_mapgen.tech_original",
    "unit.base_production_quote.v1": "units_facilities.production_original",
    "unit.mobility_capacity_range.v1": "units_facilities.mobility_original",
    "unit.prototype_ability_cost.v1": "world_rules.world_design_costs_original",
    "unit.upgrade_energy_quote.v1": "world_rules.world_design_costs_original",
    "units_facilities.repair.v1": "units_facilities.repair_original",
    "world.base_mind_control_cost.v1": "world_rules.world_faction_actions_original",
    "world.council_votes.v1": "world_rules.world_faction_actions_original",
    "world.elevation_fee.v1": "world_rules.world_terraform_original",
    "world.former_work_estimate.v1": "world_rules.world_terraform_original",
    "world.movement_step_cost.v1": "world_rules.world_movement_original",
    "world.probe_success.v1": "world_rules.world_faction_actions_original",
    "world.tile_yields.v1": "world_rules.world_yields_original",
}


def run(request, exe):
    groups = defaultdict(list)
    for case in request["cases"]:
        module = ADAPTERS.get(case["algorithm"])
        if module is None:
            raise ProtocolError(f"no original adapter for {case['algorithm']}")
        groups[module].append(case)
    adapters = {}
    results = {}
    for module, cases in groups.items():
        command = shlex.join([sys.executable, "-m", module, "--exe", str(exe)])
        response = run_probe(command, {"version": 1, "cases": cases}, timeout=600)
        metadata = response["implementation"]
        validate_reference_metadata(metadata)
        if metadata["executable_sha256"] != EXECUTABLE_SHA256:
            raise ProtocolError(f"{module} reported the wrong executable")
        adapters[module] = metadata
        results.update((row["id"], row) for row in response["results"])
    reference = {
        "name": "SMAX GOG 2.0 held-out original adapters", "kind": "original-executable",
        "executable_sha256": EXECUTABLE_SHA256, "adapter_version": 1,
        "dispatcher_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "adapters": adapters,
    }
    write_response(reference, [results[case["id"]] for case in request["cases"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    try:
        run(load_request(), parser.parse_args().exe.resolve())
    except (ProtocolError, OSError) as error:
        sys.exit(f"Held-out original adapter: {error}")
