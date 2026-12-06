"""Top-level output fields selected by standalone reference contract inputs.

The public contracts are cited in trace_invariants.SCHEMA_SOURCES. Conditional
fields are checked there before these fixed fields are compared. A missing
selector (None) is valid only for the two original untagged fixtures.
"""


def layout(**by_type):
    return {name: kind for kind, names in by_type.items() for name in names.split()}


MODE_LAYOUTS = {
    "base.facility_upkeep.v1": ("query", {
        None: layout(
            array="facility_quotes installed",
            boolean="carry",
            integer="credits maintenance_total",
            string="checkpoint",
        ),
        "availability": layout(boolean="available", string="checkpoint"),
    }),
    "base_lifecycle.growth_and_upkeep.v1": ("operation", {
        "colony": layout(boolean="base_removal_requested", integer="population storage"),
        "growth": layout(
            array="events popup_requests",
            integer=(
                "consumption effective_growth final_surplus nutrient_cost_factor "
                "population storage storage_after_nutrients surplus"),
            string="checkpoint",
        ),
        "happiness": layout(array="popup_requests", boolean="drone_riot golden_age riot_handler_entered"),
        "stockpile": layout(integer="economy"),
    }),
    "combat.tactical_planetary.v1": ("stage", {
        "atrocity": layout(array="dispatched_arguments"),
        "blast": layout(
            array="tiles_visited",
            integer="base_victim radius search_positions unit_victim",
            string="next_action",
        ),
        "crater": layout(array="changed_tiles passes", integer="map_flags planet_busting_active seed"),
        "interception": layout(
            array="attempts",
            boolean="intercepted",
            integer="pods_after rng_state used_after",
        ),
    }),
    "combat.tactical_promotion.v1": ("action", {
        "monolith": layout(
            integer=(
                "damage effective_after effective_before morale movement_spent "
                "owner_view_items seed_after state tile_items want_after want_before"),
        ),
        "promote": layout(
            integer="damage effective_after effective_before morale movement_spent seed_after state",
        ),
        "retreat": layout(integer="attacker_speed defender_speed withdrawal_damage_countdown"),
        "stack_order": layout(array="lift units", integer="tile_items tile_owner"),
        "withdrawal": layout(
            array="occupied_tiles rounds units",
            integer="defender_moved initial_countdown seed_after",
            string="checkpoint",
        ),
    }),
    "combat.tactical_resolution.v1": ("stage", {
        "adjust": layout(
            array="atrocity_arguments final_strengths",
            integer="after_gas modifier_percent",
            string="modifier",
        ),
        "air_battle": layout(
            array="damage_weights raw_strengths round_damage",
            integer="defender_slot evaluation_score mode rng_state",
        ),
        "amphibious": layout(
            integer="source_water target_base_slot target_water triad",
            string="decision substitution",
        ),
        "base": layout(integer="intel_for_attacker population_after state", string="next_action"),
        "bombard": layout(integer="applied_damage damage_after minimum_hp rng_state rolled_damage state"),
        "collateral": layout(
            array="casualty_decisions damage_after state_after visited",
            integer="damaged_count",
            string="stack_disposition",
        ),
        "elimination": layout(
            array="active combat_totals counters lost removal_order selected_ids survivors tile_items",
            integer="vehicle_count",
        ),
        "gas_decision": layout(array="atrocity_arguments", integer="activated offense state"),
        "round": layout(array="damage_after damage_weights displayed_odds hit_points", integer="rng_state"),
    }),
    "diplomacy.bilateral_treaty_transitions.v1": ("mode", {
        None: layout(array="checkpoints"),
        "contact": layout(
            array="buttons_used",
            integer="caption_mode caption_off contact_target",
            string="checkpoint",
        ),
        "escalation": layout(array="combat status", string="branch"),
        "intervention": layout(array="changes dialogs"),
        "surrender": layout(
            integer=(
                "can_surrender friction hostility "
                "previous_hostility rival_pact_score rival_pacts tribute_demand"),
        ),
        "unmet_commlink": layout(array="notices", integer="returned selected_target_word"),
    }),
    "diplomacy.council_agenda_votes_and_terms.v1": ("mode", {
        "agenda": layout(array="listed", string="selection_result"),
        "purchase": layout(array="offered_techs", string="decision"),
        "vote": layout(array="voters"),
    }),
    "diplomacy.negotiated_trade.v1": ("mode", {
        "energy": layout(
            array="balance energy events payment",
            integer="final_seed patience returned rival_energy_value",
        ),
        "exchange": layout(array="offered wanted"),
        "exchange_gate": layout(string="hostility_gate"),
        "maps": layout(array="events history tiles", integer="final_seed map_trade_flag patience"),
        "purchase": layout(array="energy events", integer="final_seed returned"),
    }),
    "faction.score_and_rankings.v1": ("operation", {
        "rankings": layout(
            array="factions_by_rank history_slots might_slots rank_by_faction",
            integer="first_human game_state last_human",
        ),
        "score": layout(
            array="bonus_population_slots",
            integer="bonus_pool selected_base stored_score total",
            object="components",
        ),
    }),
    "planet_events.climate.v1": ("operation", {
        "bloom_gate": layout(boolean="search_requested", integer="accumulator roll threshold"),
        "council": layout(
            integer="action_count council_level last_action_turn pending progress step threshold",
            string="branch",
        ),
        "pearls": layout(integer="credits tally"),
        "schedule": layout(boolean="refresh_requested", integer="pending progress sea_level step threshold"),
        "shoreline": layout(
            array="visible_items",
            integer="band climate_low_bits contour draw_state items rocky_flags",
        ),
        "spawn": layout(boolean="random_draw_used", integer="vehicle_count"),
        "warming": layout(
            boolean="schedule_issued",
            integer="council_level pending progress step threshold warming_level",
        ),
    }),
    "planet_events.game_rules.v1": ("operation", {
        "ballot": layout(integer="opposing_weight resolution total_weight yes_weight"),
        "calendar": layout(
            integer=(
                "mission_year objective_points retirement_year "
                "start_year sudden_death_goal victory_bonus victory_goal"),
        ),
        "event_clock": layout(
            array="base_events",
            boolean="perihelion",
            integer="dust_cloud solar_flares sunspots",
            string="checkpoint",
        ),
        "event_draw": layout(integer="final_seed", string="checkpoint"),
        "market": layout(integer="energy_quote"),
        "rating": layout(integer="rating"),
        "score": layout(array="components", integer="faction_score rating total"),
        "transcending": layout(array="transcending", integer="ascending"),
        "victory": layout(array="faction_flags", integer="game_state victory_type"),
    }),
    "planet_events.pods.v1": ("query", {
        "artifact_base": layout(integer="mineral_snapshot minerals previous_item", string="route"),
        "artifact_leap": layout(boolean="valid_tech_leap"),
        "artifact_pod": layout(integer="pod_awards_after", string="route"),
        "artifact_study": layout(integer="player_flags seed_after"),
        "monolith": layout(boolean="wants_monolith", integer="effective_morale"),
    }),
    "planet_events.stack_and_sensor.v1": ("operation", {
        ("placement", "availability"): layout(boolean="land_available sea_available"),
        ("placement", "site"): layout(boolean="good_sensor", integer="former_choice_code"),
        "design": layout(boolean="available"),
        "sensor": layout(integer="nearest_distance_cache sensor_source"),
        "transfer": layout(integer="drop_result lift_result", object="before dropped lifted stack_query"),
    }),
    "probe.field_quote_base_actions_and_theft_scan.v1": ("mode", {
        ("field", "closed"): layout(boolean="closed_before_offer"),
        ("field", "notice"): layout(string="notice"),
        ("field", "offer"): layout(array="rate_text sections", integer="available_credits quote_credits"),
        "base_menu": layout(array="action_ids sections"),
        "theft_scan": layout(integer="candidate_id candidates_rejected rng_state_after"),
    }),
    "smax.faction_rule_effects.v1": ("operation", {
        "ability": layout(boolean="has_ability"),
        "psych": layout(array="psych_rows", object="final"),
        "tech_conquest": layout(integer="research"),
        "tech_share": layout(),
    }),
    "smax_expansion.native.v1": ("query", {
        "artillery": layout(integer="excluding_sea including_sea"),
        "lifecycle": layout(integer="lifecycle"),
        "tower": layout(integer="lifecycle"),
    }),
    "technology.acquisition_and_research.v1": ("operation", {
        "grant": layout(
            array="achieved_counts commerce fungus player_flags rankings sources targets transcendent_counts",
            integer="owner_mask",
        ),
        "pick": layout(array="weights", integer="crt_rng game_rng selected"),
        "research": layout(
            array="owner_masks",
            integer="achieved_count cost labs player_flags saved_advances target",
        ),
        "setup": layout(array="owner_masks", boolean="reached_grant_block_end", integer="achieved_count"),
    }),
    "technology.ai_valuation_and_selection.v1": ("mode", {
        "select": layout(integer="final_seed selected"),
        "select-computer": layout(integer="final_seed selected"),
        "value": layout(array="components", integer="research_value trade_value"),
    }),
    "unit.mobility_capacity_range.v1": ("query", {
        "cargo": layout(integer="vehicle_capacity"),
        "drop": layout(integer="drop_range"),
        "fuel": layout(object="order_arrival turn_upkeep"),
        "speed": layout(integer="prototype_subunits vehicle_subunits vehicle_without_elite_subunits"),
        "transport": layout(integer="design_capacity"),
    }),
    "units_facilities.repair.v1": ("action", {
        "monolith": layout(object="rival unit", string="checkpoint"),
        "repair_phase": layout(integer="odp_deployed", object="rival unit", string="checkpoint"),
    }),
}
