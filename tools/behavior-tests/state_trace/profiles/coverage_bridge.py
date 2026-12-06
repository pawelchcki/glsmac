#!/usr/bin/env python3
"""Relate standalone original-game contracts to world checkpoint observation scopes.

Links describe related mechanics. Only validated active game.state_trace.v1
records contribute checkpoint counts. A standalone row can inform several
domains. Each active recording contributes once regardless of catalog aliases
or recording repeats.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lanes import CATALOGS
from state_trace.domain_schemas import DOMAIN_NAMES
from state_trace.schema import ALGORITHM
from trace_audit import ROOT, audit
from trace_catalog import domain_for


# Provenance for the narrower unit-level column: the release helper/economy
# lanes and reviewed collections of standalone mechanics. Membership is by
# catalog binding, independent of the wire namespace or output field names.
# chained_scenarios combines multiple helpers in a persistent scenario and
# contributes standalone rows outside this unit-level subset.
HELPER_CATALOGS = frozenset({
    CATALOGS["helper"][0], CATALOGS["economy"][0], "economy-original-catalog.json",
    "factor-v1-historical-catalog.json", "world-rules-reference-catalog.json",
    *(name + "/reference-catalog.json" for name in (
        "ai_mapgen", "ai_strategy", "base_lifecycle", "classic_smac", "classic_smac_ai",
        "classic_smac_combat", "classic_smac_deep", "classic_smac_events", "classic_smac_units_base",
        "combat", "combat_tactical", "diplomacy_deep", "diplomacy_probe", "heldout_stress",
        "heldout_stress_v2", "planet_events", "smax_expansion", "units_facilities",
    )),
})
COLUMNS = ("standalone_rows", "helper_catalog_rows", "excluded_rows", "unbound_input_cases")


# The nine typed domain names describe related observations, including partial
# precursors (e.g. combat strength before damage). core.* identifies a world
# entity or map field. extension.* identifies mechanics requiring extra fields.
# Each name here is a reviewed wire ID. An unfamiliar contract or version
# stays visible as unmapped even in an established namespace. For a contract
# with multiple operations, scopes cover their union.
SCOPES = {
    "combat_event": """
        combat.artillery_strengths combat.base_morale_modifiers combat.basic_strengths
        combat.interceptor_dispatch combat.strategic_psi combat.tactical_planetary
        combat.tactical_promotion combat.tactical_resolution combat.tactical_strength
        combat.terrain_defense combat_tactical.best_defender
    """,
    "probe_event": """
        probe.base_mind_control_price probe.morale_and_mission_rates
        world.base_mind_control_cost world.probe_success
    """,
    "probe_event research": "probe.field_quote_base_actions_and_theft_scan",
    "diplomacy": """
        diplomacy.classic_two_party_atrocity diplomacy.friction_mood_patience
        diplomacy.relationship_flags diplomacy.two_party_atrocity base_lifecycle.ranked_commerce
        diplomacy.bilateral_treaty_transitions
    """,
    "diplomacy research core.map": "diplomacy.negotiated_trade",
    "council diplomacy": "diplomacy.council_agenda_votes_and_terms",
    "combat_event diplomacy": "combat.classic_planetary_atrocity",
    "diplomacy extension.ai_decision": "ai_strategy.wants_to_attack",
    "council": """
        diplomacy.council_votes_and_eligibility world.council_votes
        smax.progenitor_generators_and_council
    """,
    "research": """
        technology.ai_valuation_and_selection technology.available technology.category
        technology.has_tech technology.human_research_cost technology.initial_source_eligibility
        technology.prerequisite technology.acquisition_and_research
    """,
    "research social_engineering": """
        game.early_science_difficulties game.early_science_difficulty_timing.v2
        game.early_science_variants game.initial_research_progress
        game.initial_research_progress_sparse game.live_map_cost_context game.zero_labs_live_context
    """,
    "workshop": """
        ai.design_armor_budget ai.design_best_reactor ai.design_pick_chassis ai.design_weapon_budget
        ai.production_wants_prototype ai_strategy.fleet_upgrade unit.prototype_ability_cost
        unit.prototype_base_cost unit.upgrade_energy_quote unit.base_production_quote
    """,
    "social_engineering": """
        ai.social_policy_recommendation economy.stock_social_ratings_and_upheaval
        game.faction_social_ratings smax.manifold_nexus_roster
    """,
    "social_engineering extension.base_economy": """
        ai.production_facility_upkeep base.facility_upkeep economy.base_energy_allocation
        economy.base_hurry economy.custom_map_mineral_factor economy.custom_map_mineral_factor.v2
        economy.custom_map_nutrient_factor economy.custom_map_nutrient_factor.v2
        economy.human_mineral_factor economy.human_mineral_factor.v2 economy.human_nutrient_factor
        economy.human_nutrient_factor.v2 fixture.unit_recycling_pricing
    """,
    "ecology extension.base_economy": "economy.base_eco_damage ai.strategy_base_yield",
    "ecology council extension.terrain": "planet_events.climate",
    "council extension.scoring extension.game_rules": "planet_events.game_rules",
    "research core.units extension.base_economy": "planet_events.pods",
    "core.units workshop extension.terrain extension.ai_decision": "planet_events.stack_and_sensor",
    "ecology core.units extension.unit_condition": "planet_events.native_capture",
    "social_engineering ecology extension.base_economy": "chained_scenarios.economy",
    "combat_event core.units extension.unit_condition": "chained_scenarios.combat",
    "diplomacy council probe_event": "chained_scenarios.diplomacy_council",
    "core.bases ecology extension.base_economy": "chained_scenarios.base_lifecycle",
    "core.bases research": "base_lifecycle.capture",
    "core.bases": """
        game.colony_join_base game.natural_first_city game.natural_first_city_source_controls
        game.world_base_ownership
    """,
    "core.bases extension.base_economy": """
        base.nutrient_growth_decision base_lifecycle.growth_and_upkeep
    """,
    "extension.base_economy": """
        ai.production_claimed ai.production_retool_class ai.production_unit_choice
        ai.strategy_best_specialist base_lifecycle.orbital_output base_lifecycle.specialists
        classic.worker_tile_yields economy.base_square_resources economy.basic_production_switch_loss
        economy.garrison_support_psych economy.land_worker_resources economy.starvation_mineral_credit
        smax.project_energy_and_redundancy world.tile_yields
    """,
    "core.units": """
        game.startup_inventory game.startup_inventory_sources game.unit_wait_state
        game.unit_sentry_lifecycle game.former_road_movement unit.mobility_capacity_range
        world.movement_step_cost
    """,
    "core.units extension.terrain": """
        ai.strategy_former_order game.fungus_entry_controls game.former_work game.road_network
        map.zone_of_control world.former_work_estimate
    """,
    "core.units extension.unit_condition": "units_facilities.repair smax_expansion.native",
    "core.map": "map.custom_grid_dimensions",
    "extension.terrain": """
        ai.strategy_colony_site map.raw_vector_distance map.same_row_distance map.vector_distance
        map.seeded_bonus_pod map.tile_climate_edit map.tile_elevation world.elevation_fee
    """,
    "core.players presentation": "game.all_player_identity game.setup_roster_resolution",
    "core.players": "game.faction_identity",
    "extension.faction_rules": "smax.faction_rule_effects",
    "extension.scoring": "faction.score_and_rankings score.endgame_rating score.scenario_objective_count",
    "presentation core.units": "game.unit_selection",
    "presentation": "presentation.trace map.minimap_pick_locations map.tile_picking_locations",
}

# The ability contracts each select one design-workshop rule.
WORKSHOP_ABILITIES = """
    aaa_tracking air_superiority amphibious_assault antigrav_struts blink_displacer carrier_deck
    clean_support cloaking_device comm_jammer deep_pressure_hull deep_radar dissociative_wave
    drop_pods_range empath_psi fuel_nanocells fungicide_tanks heavy_transport high_morale
    marine_detachment nerve_gas polymorphic_encryption repair_bay soporific_gas super_former trance_psi
"""

# The classic scenarios predate namespaced wire IDs.
CLASSIC_SCENARIOS = {
    "presentation": """
        classic-stock-pod-guide-v1 classic-stock-pod-west-v1 classic-stock-scenario-turn-v1
        classic-stock-scenario-v1 classic-hotseat-dogpile-v1 classic-hotseat-dogpile-round-v1
    """,
    "presentation diplomacy": "classic-hotseat-dogpile-believer-v1 classic-hotseat-dogpile-intelligence-v1",
    "core.map core.players core.units core.bases": """
        classic-hotseat-dogpile-seeded-v1 classic-hotseat-dogpile-world-v1
    """,
}

# UI contracts include both cataloged controls and uncataloged scenario recordings.
UI_SCOPES = {
    "presentation": """
        audio_visual_locations base_locator_locations base_open_citizens base_open_city_recalc
        base_rename base_resource_hud base_window_widget_tree citizen_job classic_advanced_governor
        classic_autosave classic_autosave_slots classic_base_locator_preference classic_base_operations
        classic_city_governor classic_city_governor_turn classic_city_production_locations
        classic_city_viewport classic_coastal_elevation classic_conquer_capture
        classic_conquer_eradication classic_conquer_save_resume classic_conquer_time_limit
        classic_context_menu_locations classic_custom_rules_locations classic_dogpile_home_slots
        classic_faction_identity_locations classic_faction_personality_strategy
        classic_first_turn_warning classic_governor_base_scope classic_governor_pod_eligibility
        classic_headquarters_relocation classic_home_transfer classic_hotseat_first_round
        classic_hotseat_save_resume classic_hq_reports classic_landing_locations classic_map_file
        classic_map_preferences classic_map_rockiness classic_map_viewport classic_menu_locations
        classic_menu_modes classic_menu_viewport classic_military_nexus classic_movie_selector
        classic_natural_landmark classic_pbem_transfer classic_preferences_gamma
        classic_project_orbital_reports classic_queue_persistence classic_queue_template
        classic_queue_turn classic_queued_facility classic_random_map_setup_locations
        classic_report_icons classic_reports_viewport classic_save_overwrite
        classic_scenario_base_facilities classic_scenario_base_minerals classic_scenario_base_population
        classic_scenario_create_unit classic_scenario_edit_damage classic_scenario_edit_home
        classic_scenario_edit_moves classic_scenario_edit_owner classic_scenario_edit_unit
        classic_scenario_editor classic_scenario_file classic_scenario_lurking classic_scenario_rules
        classic_scenario_unit_objective classic_scenario_values classic_scenario_victory
        classic_sell_facility classic_stockpile_energy classic_to_crossfire_load
        classic_tutorial_preference colony_adjacent_warning colony_found_menu colony_menu_join
        crossfire_advanced_preferences crossfire_audio_visual_viewport crossfire_city_hurry
        crossfire_city_queue crossfire_city_rename crossfire_city_viewport
        crossfire_compact_save_restart crossfire_datalinks_compact_sweep crossfire_datalinks_viewport
        crossfire_game_map_preferences crossfire_map_zoom crossfire_map_zoom_presets
        crossfire_menu_viewport crossfire_minimap_viewport crossfire_pause_at_turn_end
        crossfire_preferences_restart crossfire_report_icons
        crossfire_report_navigation crossfire_to_classic_load custom_planet custom_size_kind
        datalinks_category_sweep datalinks_crossrefs datalinks_locations datalinks_widget_tree
        energy_banks_locations energy_market energy_market_ending energy_market_victory faction_setup
        first_city_governor_modes first_city_hurry first_city_hurry_full first_city_locations
        first_city_production_picker_locations first_city_production_queue_locations first_city_tooltips
        highest_score hotseat_first_round individual_audio ingame_menu_locations ingame_menu_trace
        initial_production_controls.v2 initial_production_stock interface_tour_controls
        interface_tour_controls.v2 laboratory_locations landmark_locations large_map_warning
        lower_hud_widget_tree map_dimension_dialog map_grid_locations map_hud_locations
        map_size_keyboard map_widget_tree menu_trace multiplayer_locations multiplayer_setup opening_art
        opening_movie_request opening_sequence original_main_audio pod_landing preferences_widget_tree
        resign_locations save_load_locations score_datalinks scout_patrol_encounter
        scout_patrol_locations scout_patrol_waypoint seeded_pod_landing_locations sfx_gain
        starvation_dialog starvation_notice_controls tcp_loopback technology_voice
        terraform_menu_presentation terraform_menu_work title_credits transcendence_partial_payment
        transcendence_projects unit_activation_picker unit_asset_color_controls
        unit_asset_color_indices.v2 unit_disband unit_disband_shortcut unit_menu_context
        unit_menu_orders unit_motion_and_base_report unit_orders unit_recycling unit_sentry_activation
        whole_scout_blink
    """,
    "presentation combat_event": """
        live_scout_combat scout_combat_audio
    """,
    "presentation council": """
        planetary_charter_vote planetary_council_cooldown planetary_council_elapsed
        planetary_council_locations planetary_global_trade_vote planetary_governor_charter_choice
        planetary_governor_cooldown planetary_governor_vote planetary_incoming_governor
        planetary_salvage_vote planetary_supreme_leader_below_threshold
        planetary_supreme_leader_boundary planetary_supreme_leader_success
        planetary_supreme_leader_threshold planetary_supreme_leader_vote
    """,
    "presentation diplomacy": """
        classic_scenario_diplomacy hive_diplomacy_locations hive_treaty_acceptance
    """,
    "presentation research": """
        blind_research_rule classic_queue_tech_invalidation classic_scenario_technology
        initial_blind_priorities initial_directed_research
    """,
    "presentation social_engineering": """
        classic_social_locations classic_social_viewport crossfire_social_viewport
        social_energy_allocation social_engineering_politics social_engineering_widget_tree
    """,
    "presentation workshop": """
        classic_workshop_bulk_upgrade classic_workshop_individual_upgrade classic_workshop_laser
        classic_workshop_laser_obsolete classic_workshop_laser_production classic_workshop_laser_retire
        classic_workshop_locations classic_workshop_stock_apply classic_workshop_viewport
        crossfire_workshop_components crossfire_workshop_duplicate_apply crossfire_workshop_rename
        crossfire_workshop_roster crossfire_workshop_upgrade crossfire_workshop_upgrade_insufficient
        crossfire_workshop_viewport design_workshop_creation_trace
        design_workshop_first_production_trace design_workshop_geometry design_workshop_retirement_trace
        design_workshop_trace design_workshop_upgrade_locations design_workshop_upgrade_trace
        design_workshop_widget_tree workshop_auto_design_proposal_yes workshop_auto_recon_production
        workshop_built_retirement workshop_coastal_foil workshop_component_locations
        workshop_done_cancel workshop_fusion_production workshop_fusion_reactor
        workshop_individual_upgrade workshop_naval_launch workshop_needlejet
        workshop_needlejet_dual_ability workshop_needlejet_flight workshop_needlejet_refuel
        workshop_nested_locations workshop_neural_abilities workshop_obsolete workshop_persistence
        workshop_police_chassis_eligibility workshop_police_city_effect workshop_queued_retirement
        workshop_queued_upgrade workshop_queued_upgrade_shortfall workshop_recreated_design_production
        workshop_retired_design_recreation workshop_second_ability_eligibility
        workshop_special_locations workshop_tooltips workshop_transport_cargo
        workshop_two_base_retirement workshop_two_base_upgrade
    """,
    "presentation workshop research": """
        workshop_research_auto_design workshop_research_auto_design_off workshop_research_auto_prune_off
    """,
}


def _wire_id(name):
    return name if re.search(r"\.v\d+$", name) else name + ".v1"


def reviewed_scopes():
    routes = {}
    groups = [
        (SCOPES, _wire_id),
        ({"workshop": WORKSHOP_ABILITIES}, lambda name: f"reference.workshop_{name}.v1"),
        (CLASSIC_SCENARIOS, str),
        (UI_SCOPES, lambda name: "ui." + _wire_id(name)),
    ]
    for grouped, wire_id in groups:
        for scopes, names in grouped.items():
            for name in names.split():
                algorithm = wire_id(name)
                if algorithm in routes:
                    raise ValueError(f"duplicate scope mapping for {algorithm}")
                routes[algorithm] = scopes.split()
    return routes


def build_report(root=ROOT):
    inventory = audit(root)
    routes = reviewed_scopes()
    suite_algorithms = {}
    counts = defaultdict(Counter)
    for suite in inventory["case_suite_inventory"]:
        suite_algorithms[suite["suite"]] = suite["algorithms"]
        for algorithm, number in suite["algorithms"].items():
            if algorithm != ALGORITHM:
                counts[algorithm]["input_suites"] += 1
                if suite["status"] == "unobserved":
                    counts[algorithm]["unbound_input_cases"] += number

    records = []
    for row in inventory["records"]:
        # audit binds and validates the whole record, including every input case.
        algorithms = suite_algorithms[row["suite"]]
        helper_catalogs = (HELPER_CATALOGS.intersection(row["catalogs"]).difference(row["archived_catalogs"])
                          if not row["excluded"] else set())
        records.append(dict(row, algorithms=algorithms, active_helper_catalogs=sorted(helper_catalogs)))
        column = "excluded_rows" if row["excluded"] else "standalone_rows"
        for algorithm, number in algorithms.items():
            if algorithm != ALGORITHM:
                counts[algorithm][column] += number
                if helper_catalogs:
                    counts[algorithm]["helper_catalog_rows"] += number

    domains = {}
    for domain, points in inventory["domains"].items():
        legacy = points["observed_checkpoints"] - points["v1_profile_checkpoints"]
        domains[domain] = dict(points, legacy_checkpoints=legacy, **dict.fromkeys(COLUMNS, 0))
    algorithms = {}
    families = {}
    unmapped = []
    for algorithm, totals in sorted(counts.items()):
        scopes = routes.get(algorithm, [])
        if not scopes:
            unmapped.append(algorithm)
        family = domain_for(algorithm)
        summary = families.setdefault(family, dict(algorithms=0, scopes=set(), **dict.fromkeys(COLUMNS, 0)))
        summary["scopes"].update(scopes)
        summary["algorithms"] += 1
        typed_domains = [scope for scope in scopes if scope in DOMAIN_NAMES]
        row_counts = {key: totals[key] for key in COLUMNS}
        for target in [summary, *(domains[domain] for domain in typed_domains)]:
            for column, number in row_counts.items():
                target[column] += number
        algorithms[algorithm] = dict(row_counts, family=family, scopes=scopes, input_suites=totals["input_suites"])

    total = {key: sum(row[key] for row in algorithms.values()) for key in COLUMNS}
    for summary in families.values():
        summary["scopes"] = sorted(summary["scopes"])
    return {
        "schema": "game.state_trace.coverage_bridge.v1",
        "candidate_executed": False,
        "state_trace_checkpoints": inventory["state_trace_checkpoints"],
        "standalone_totals": total,
        "domains": domains,
        "families": dict(sorted(families.items())),
        "algorithms": algorithms,
        "unmapped_algorithms": unmapped,
        "catalogs": inventory["catalogs"],
        "helper_catalogs": sorted(HELPER_CATALOGS),
        "records": records,
        "unbound_case_suites": [dict(row, algorithms=suite_algorithms[row["suite"]])
                                for row in inventory["unbound_case_suites"]],
        "unbound_archived_runs": inventory["unbound_archived_runs"],
        "unbound_diagnostics": inventory["unbound_diagnostics"],
    }


def markdown(report):
    standalone = report["standalone_totals"]
    lines = [
        "# Standalone contracts and world checkpoint coverage", "",
        f"{len(report['algorithms'])} standalone contracts, {standalone['standalone_rows']:,} active standalone "
        f"rows, {standalone['excluded_rows']:,} excluded rows and {standalone['unbound_input_cases']} unbound "
        f"input cases. {report['state_trace_checkpoints']} validated active game.state_trace.v1 checkpoints.",
        "Standalone rows count repeat-verified original observations once per recording. "
        f"Of those, {standalone['helper_catalog_rows']:,} have an active binding to a listed helper catalog. "
        "Related domains can share a standalone row. Only world records contribute checkpoint counts. "
        "Candidate agreement is unmeasured.", "",
        "| Related domain | Active helper catalog rows | All active standalone rows | Excluded rows | Unbound input cases | "
        "Typed v1 checkpoints | Legacy checkpoints | Absent checkpoints |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, row in report["domains"].items():
        lines.append(f"| {name} | {row['helper_catalog_rows']} | {row['standalone_rows']} | {row['excluded_rows']} "
                     f"| {row['unbound_input_cases']} "
                     f"| {row['v1_profile_checkpoints']} | {row['legacy_checkpoints']} | {row['unobserved_checkpoints']} |")
    lines += ["", "| Standalone family | Contracts | Active rows | Excluded rows | Unbound cases | Related scopes |",
              "| --- | ---: | ---: | ---: | ---: | --- |"]
    for name, row in report["families"].items():
        lines.append(f"| {name} | {row['algorithms']} | {row['standalone_rows']} | {row['excluded_rows']} "
                     f"| {row['unbound_input_cases']} | {', '.join(row['scopes']) or 'Unmapped'} |")
    lines += ["", "Core scopes identify related world entities or map dimensions. Extension scopes identify "
              "additional fields required to observe the mechanic.",
              "", "Helper catalog membership is defined by these paths. Archived bindings are excluded. "
              + ", ".join(f"`{path}`" for path in report["helper_catalogs"]) + ".",
              f"Unmapped contracts: {', '.join(report['unmapped_algorithms']) or 'none'}.",
              "The JSON report lists the scope for each contract and its input and recording paths."]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="behavior-tests evidence directory")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.root)
        document = json.dumps(report, indent=2) if args.format == "json" else markdown(report)
        print(document)
    except (ValueError, OSError) as error:
        print(f"Coverage bridge failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
