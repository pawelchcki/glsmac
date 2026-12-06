"""Dispatch mixed requests to the verified original CLIs for the selected edition."""

import argparse
from collections import defaultdict
import hashlib
from pathlib import Path
import shlex
import sys

from compare import run_probe, validate_reference_metadata
from protocol import ProtocolError, load_request, write_response


SMAX = "01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf"
CLASSIC = "0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01"

# Several public contracts are implemented by different executables. Select the
# suite first so a shared algorithm can never cross edition boundaries.
ROUTES = {
    "combat-tactical": {
        "combat_tactical.best_defender.v1": "combat_tactical.defender_original",
        "combat.tactical_planetary.v1": "combat_tactical.planetary_original",
        "combat.tactical_promotion.v1": "combat_tactical.promotion_original",
        "combat.tactical_resolution.v1": "combat_tactical.resolution_original",
        "combat.tactical_strength.v1": "combat_tactical.strength_original",
    },
    "base-lifecycle": {
        "base_lifecycle.capture.v1": "base_lifecycle.capture_original",
        "base_lifecycle.ranked_commerce.v1": "base_lifecycle.commerce_original",
        "base_lifecycle.growth_and_upkeep.v1": "base_lifecycle.growth_original",
        "base_lifecycle.orbital_output.v1": "base_lifecycle.satellites_original",
        "base_lifecycle.specialists.v1": "base_lifecycle.specialists_original",
    },
    "ai-strategy": {
        "ai.strategy_colony_site.v1": "ai_strategy.colony_original",
        "ai.strategy_former_order.v1": "ai_strategy.colony_original",
        "ai_strategy.fleet_upgrade.v1": "ai_strategy.colony_original",
        "ai_strategy.wants_to_attack.v1": "ai_strategy.diplomacy_original",
        "ai.strategy_base_yield.v1": "ai_strategy.governor_original",
        "ai.strategy_best_specialist.v1": "ai_strategy.governor_original",
        "ai.production_claimed.v1": "ai_strategy.production_original",
        "ai.production_facility_upkeep.v1": "ai_strategy.production_original",
        "ai.production_retool_class.v1": "ai_strategy.production_original",
        "ai.production_unit_choice.v1": "ai_strategy.production_original",
        "ai.production_wants_prototype.v1": "ai_strategy.production_original",
        "ai.social_policy_recommendation.v1": "ai_strategy.social_original",
    },
    "planet-events": {
        "planet_events.climate.v1": "planet_events.climate_original",
        "planet_events.native_capture.v1": "planet_events.native_original",
        "planet_events.pods.v1": "planet_events.pods_original",
        "planet_events.game_rules.v1": "planet_events.rules_original",
        "planet_events.stack_and_sensor.v1": "planet_events.stacks_original",
    },
    "classic-smac": {
        "combat.base_morale_modifiers.v1": "classic_smac.combat",
        "combat.basic_strengths.v1": "classic_smac.combat",
        "combat.strategic_psi.v1": "classic_smac.combat",
        "combat.terrain_defense.v1": "classic_smac.combat",
        "economy.custom_map_mineral_factor.v2": "classic_smac.core",
        "economy.custom_map_nutrient_factor.v2": "classic_smac.core",
        "economy.human_mineral_factor.v2": "classic_smac.core",
        "economy.human_nutrient_factor.v2": "classic_smac.core",
        "map.raw_vector_distance.v1": "classic_smac.core",
        "map.vector_distance.v1": "classic_smac.core",
        "technology.category.v1": "classic_smac.core",
        "technology.has_tech.v1": "classic_smac.core",
        "technology.human_research_cost.v1": "classic_smac.core",
        "technology.prerequisite.v1": "classic_smac.core",
        "unit.prototype_base_cost.v1": "classic_smac.core",
        "combat_tactical.best_defender.v1": "classic_smac_combat.defender_original",
        "combat.classic_planetary_atrocity.v1": "classic_smac_combat.planetary_original",
        "combat.tactical_planetary.v1": "classic_smac_combat.planetary_original",
        "combat.tactical_promotion.v1": "classic_smac_combat.promotion_original",
        "combat.tactical_resolution.v1": "classic_smac_combat.resolution_original",
        "combat.tactical_strength.v1": "classic_smac_combat.strength_original",
        "map.seeded_bonus_pod.v1": "classic_smac_deep.ai_map",
        "map.tile_climate_edit.v1": "classic_smac_deep.ai_map",
        "map.tile_elevation.v1": "classic_smac_deep.ai_map",
        "ai.design_armor_budget.v1": "classic_smac_deep.ai_mapgen",
        "ai.design_best_reactor.v1": "classic_smac_deep.ai_mapgen",
        "ai.design_pick_chassis.v1": "classic_smac_deep.ai_mapgen",
        "ai.design_weapon_budget.v1": "classic_smac_deep.ai_mapgen",
        "faction.score_and_rankings.v1": "classic_smac_deep.ai_mapgen",
        "map.zone_of_control.v1": "classic_smac_deep.ai_mapgen",
        "technology.ai_valuation_and_selection.v1": "classic_smac_deep.ai_mapgen",
        "combat.artillery_strengths.v1": "classic_smac_deep.combat_world",
        "combat.interceptor_dispatch.v1": "classic_smac_deep.combat_world",
        "unit.prototype_ability_cost.v1": "classic_smac_deep.combat_world",
        "unit.upgrade_energy_quote.v1": "classic_smac_deep.combat_world",
        "world.movement_step_cost.v1": "classic_smac_deep.combat_world",
        "diplomacy.classic_two_party_atrocity.v1": "classic_smac_deep.diplomacy",
        "diplomacy.council_votes_and_eligibility.v1": "classic_smac_deep.diplomacy",
        "diplomacy.friction_mood_patience.v1": "classic_smac_deep.diplomacy",
        "probe.base_mind_control_price.v1": "classic_smac_deep.diplomacy",
        "probe.morale_and_mission_rates.v1": "classic_smac_deep.diplomacy",
        "economy.base_eco_damage.v1": "classic_smac_deep.ecology_garrison",
        "economy.garrison_support_psych.v1": "classic_smac_deep.ecology_garrison",
        "economy.base_energy_allocation.v1": "classic_smac.economy",
        "economy.base_hurry.v1": "classic_smac.economy",
        "economy.stock_social_ratings_and_upheaval.v1": "classic_smac.economy",
        "classic.worker_tile_yields.v1": "classic_smac.tiles",
        "economy.base_square_resources.v1": "classic_smac.tiles",
        "economy.land_worker_resources.v1": "classic_smac.tiles",
        "world.former_work_estimate.v1": "classic_smac.tiles",
    },
}


def run(request, topic, executable):
    routes = ROUTES[topic]
    digest = CLASSIC if topic == "classic-smac" else SMAX
    groups = defaultdict(list)
    for case in request["cases"]:
        module = routes.get(case["algorithm"])
        if module is None:
            raise ProtocolError(f"No {topic} adapter for {case['algorithm']}")
        groups[module].append(case)

    adapters = {}
    results = {}
    for module, cases in groups.items():
        command = shlex.join([sys.executable, "-m", module, "--exe", str(executable)])
        response = run_probe(command, {"version": 1, "cases": cases}, timeout=600)
        metadata = response["implementation"]
        validate_reference_metadata(metadata)
        if metadata["executable_sha256"] != digest:
            raise ProtocolError(f"Unexpected executable reported by {module}")
        adapters[module] = metadata
        results.update((row["id"], row) for row in response["results"])

    reference = {
        "name": f"Wave 2 {topic} original adapters", "kind": "original-executable",
        "executable_sha256": digest, "adapter_version": 1,
        "dispatcher_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "adapters": adapters,
    }
    write_response(reference, [results[case["id"]] for case in request["cases"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=ROUTES, required=True)
    parser.add_argument("--exe", type=Path, required=True)
    args = parser.parse_args()
    try:
        run(load_request(), args.suite, args.exe.resolve())
    except (ProtocolError, OSError) as exc:
        sys.exit(f"Wave 2 original adapter: {exc}")
