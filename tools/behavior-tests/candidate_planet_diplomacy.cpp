#include "game/backend/council/CouncilDeepRules.h"
#include "game/backend/diplomacy/NegotiatedTradeRules.h"
#include "game/backend/diplomacy/TreatyTransitionRules.h"
#include "game/backend/ecology/ClimateAndBloomRules.h"
#include "game/backend/ecology/NativeCaptureRules.h"
#include "game/backend/espionage/ProbeMissionRules.h"
#include "game/backend/event/GameRulesAndEvents.h"
#include "game/backend/event/PodAndArtifactRules.h"
#include "game/backend/event/StackSensorPlacementRules.h"
#include "game/backend/technology/TechAcquisitionRules.h"

#include <array>
#include <cstdint>
#include <iostream>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

int64_t ReadInt64( std::istringstream& input, const int64_t minimum, const int64_t maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid candidate planet/diplomacy input integer" );
	}
	return value;
}

int ReadInt( std::istringstream& input, const int minimum, const int maximum ) {
	return static_cast< int >( ReadInt64( input, minimum, maximum ) );
}

uint32_t ReadUInt32( std::istringstream& input ) {
	return static_cast< uint32_t >( ReadInt64( input, 0, 4294967295LL ) );
}

bool ReadBool( std::istringstream& input ) {
	return ReadInt( input, 0, 1 ) != 0;
}

void PrintBool( std::ostream& out, const bool value ) {
	out << ( value ? "true" : "false" );
}

void PrintIntVec( std::ostream& out, const std::vector< int >& values ) {
	out << '[';
	for ( size_t i = 0; i < values.size(); ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << values[ i ];
	}
	out << ']';
}

template< size_t N >
void PrintIntArray( std::ostream& out, const std::array< int, N >& values ) {
	out << '[';
	for ( size_t i = 0; i < N; ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << values[ i ];
	}
	out << ']';
}

template< size_t N >
void PrintUInt32Array( std::ostream& out, const std::array< uint32_t, N >& values ) {
	out << '[';
	for ( size_t i = 0; i < N; ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << values[ i ];
	}
	out << ']';
}

void PrintStringVec( std::ostream& out, const std::vector< std::string >& values ) {
	out << '[';
	for ( size_t i = 0; i < values.size(); ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << '"' << values[ i ] << '"';
	}
	out << ']';
}

void PrintTradeEvents( std::ostream& out, const std::vector< game::backend::diplomacy::TradeEvent >& events ) {
	out << '[';
	for ( size_t i = 0; i < events.size(); ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		const auto& ev = events[ i ];
		if ( ev.is_console_refresh ) {
			out << "{\"console_refresh\":1}";
		}
		else {
			out << "{\"dialog\":\"" << ev.dialog << "\",\"numbers\":";
			PrintIntArray( out, ev.numbers );
			out << '}';
		}
	}
	out << ']';
}

void PrintStackSnapshot( std::ostream& out, const game::backend::event::StackWorldSnapshot& snap ) {
	out << "{\"lifted_id\":" << snap.lifted_id
		<< ",\"lifted_origin\":[" << snap.lifted_origin[ 0 ] << ',' << snap.lifted_origin[ 1 ] << ']'
		<< ",\"tiles\":[";
	for ( size_t i = 0; i < snap.tiles.size(); ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		out << "{\"head\":" << snap.tiles[ i ].head
			<< ",\"items\":" << snap.tiles[ i ].items
			<< ",\"occupant_byte\":" << snap.tiles[ i ].occupant_byte << '}';
	}
	out << "],\"vehicles\":[";
	for ( size_t i = 0; i < snap.vehicles.size(); ++i ) {
		if ( i > 0 ) {
			out << ',';
		}
		PrintIntArray( out, snap.vehicles[ i ] );
	}
	out << "]}";
}

std::string RivalCodeToName( const int code ) {
	switch ( code ) {
		case 1:
			return "UNIV";
		case 2:
			return "MORGAN";
		default:
			return "OTHER";
	}
}

void EvaluateLine( std::istringstream& input, std::ostream& out ) {
	std::string op;
	if ( !( input >> op ) ) {
		throw std::invalid_argument( "Missing candidate planet/diplomacy operation" );
	}

	// =========================================================================
	// 1. planet_events.native_capture.v1
	// =========================================================================
	if ( op == "native_capture" ) {
		game::backend::ecology::NativeCaptureInput req;
		req.faction = ReadInt( input, 0, 7 );
		req.target_owner = ReadInt( input, 0, 7 );
		req.triad = ReadInt( input, 0, 2 );
		req.morale = ReadInt( input, 0, 6 );
		req.moves_spent = ReadInt( input, 0, 255 );
		req.planet = ReadInt( input, -10, 10 );
		req.base_planet = ReadInt( input, -10, 10 );
		req.active = ReadInt( input, 0, 1000 );
		req.attack_flags = ReadUInt32( input );
		req.target_flags = ReadUInt32( input );
		req.faction_flags = ReadUInt32( input );
		req.installations = ReadUInt32( input );
		req.agitation_owner = ReadInt( input, 0, 7 );
		req.eco_damage = ReadInt( input, 0, 10000 );
		req.near_owner = ReadInt( input, -1, 7 );
		req.near_pop = ReadInt( input, 0, 127 );
		req.target_slot = ReadInt( input, 0, 32 );
		req.turn = ReadInt( input, 0, 10000 );
		req.seed = ReadUInt32( input );
		const int stack_len = ReadInt( input, 1, 32 );
		std::vector< int > stack( static_cast< size_t >( stack_len ) );
		for ( int i = 0; i < stack_len; ++i ) {
			stack[ static_cast< size_t >( i ) ] = ReadInt( input, 0, 511 );
		}
		req.stack = stack;

		const auto res = game::backend::ecology::EvaluateNativeCapture( req );
		const char* cp_name = nullptr;
		switch ( res.checkpoint ) {
			case game::backend::ecology::NativeCaptureCheckpoint::StackTransferred:
				cp_name = "stack_transferred";
				break;
			case game::backend::ecology::NativeCaptureCheckpoint::CaptureFailed:
				cp_name = "capture_failed";
				break;
			case game::backend::ecology::NativeCaptureCheckpoint::Agitated:
				cp_name = "agitated";
				break;
			case game::backend::ecology::NativeCaptureCheckpoint::OrdinaryCombat:
				cp_name = "ordinary_combat";
				break;
			case game::backend::ecology::NativeCaptureCheckpoint::AlternateCombat:
				cp_name = "alternate_combat";
				break;
		}
		out << "{\"checkpoint\":\"" << cp_name
			<< "\",\"final_seed\":" << res.final_seed
			<< ",\"random_draws\":";
		PrintIntVec( out, res.random_draws );
		out << ",\"targets\":[";
		for ( size_t i = 0; i < res.targets.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			const auto& t = res.targets[ i ];
			out << "{\"flags\":" << t.flags
				<< ",\"home\":" << t.home
				<< ",\"morale\":" << t.morale
				<< ",\"moves_spent\":" << t.moves_spent
				<< ",\"owner\":" << t.owner << '}';
		}
		out << "]}\n";
		return;
	}

	// =========================================================================
	// 2. planet_events.climate.v1
	// =========================================================================
	if ( op == "climate_bloom_gate" ) {
		game::backend::ecology::BloomGateInput req;
		req.slot = ReadInt( input, 0, 7 );
		req.pending_planet = ReadInt( input, -16, 16 );
		req.eco_damage = ReadInt( input, 0, 10000 );
		req.accumulator = ReadInt( input, -100000, 100000 );
		req.random_draw = ReadInt( input, 0, 32767 );
		req.game_state = ReadUInt32( input );
		req.scenario_rules = ReadUInt32( input );

		const auto res = game::backend::ecology::EvaluateBloomGate( req );
		out << "{\"accumulator\":" << res.accumulator
			<< ",\"roll\":" << res.roll
			<< ",\"search_requested\":";
		PrintBool( out, res.search_requested );
		out << ",\"threshold\":" << res.threshold << "}\n";
		return;
	}

	if ( op == "climate_warming" ) {
		game::backend::ecology::WarmingEscalationInput req;
		req.slot = ReadInt( input, 0, 7 );
		req.human_mask = ReadUInt32( input );
		req.difficulty = ReadInt( input, 0, 5 );
		req.warming_level = ReadInt( input, -1000, 1000 );
		req.numerator = ReadInt( input, 0, 1000 );
		req.denominator = ReadInt( input, 0, 1000 );
		req.sea_level = ReadInt( input, -1000, 1000 );
		req.magnitude = ReadInt( input, 0, 1000 );
		req.clean_mineral_modifier = ReadInt( input, -1000, 1000 );
		req.council_level = ReadInt( input, -1000, 1000 );
		req.pending = ReadInt( input, -1000, 1000 );
		req.progress = ReadInt( input, -1000, 1000 );
		req.step = ReadInt( input, -1000, 1000 );
		req.threshold = ReadInt( input, -1000, 1000 );

		const auto res = game::backend::ecology::EvaluateWarmingEscalation( req );
		out << "{\"council_level\":" << res.council_level
			<< ",\"pending\":" << res.pending
			<< ",\"progress\":" << res.progress
			<< ",\"schedule_issued\":";
		PrintBool( out, res.schedule_issued );
		out << ",\"step\":" << res.step
			<< ",\"threshold\":" << res.threshold
			<< ",\"warming_level\":" << res.warming_level << "}\n";
		return;
	}

	if ( op == "climate_council" ) {
		game::backend::ecology::CouncilClimateActionInput req;
		req.action = ReadInt( input, 0, 16 );
		req.prior_count = ReadInt( input, 0, 1000 );
		req.previous_turn = ReadInt( input, -10000, 10000 );
		req.turn = ReadInt( input, 0, 10000 );
		req.magnitude = ReadInt( input, 0, 1000 );
		req.council_level = ReadInt( input, -1000, 1000 );
		req.pending = ReadInt( input, -1000, 1000 );
		req.progress = ReadInt( input, -1000, 1000 );
		req.step = ReadInt( input, -1000, 1000 );
		req.threshold = ReadInt( input, -1000, 1000 );

		const auto res = game::backend::ecology::EvaluateCouncilClimateAction( req );
		const char* br = ( res.branch == game::backend::ecology::CouncilClimateBranch::Shade )
			? "shade"
			: "melt";
		out << "{\"action_count\":" << res.action_count
			<< ",\"branch\":\"" << br
			<< "\",\"council_level\":" << res.council_level
			<< ",\"last_action_turn\":" << res.last_action_turn
			<< ",\"pending\":" << res.pending
			<< ",\"progress\":" << res.progress
			<< ",\"step\":" << res.step
			<< ",\"threshold\":" << res.threshold << "}\n";
		return;
	}

	if ( op == "climate_schedule" ) {
		game::backend::ecology::ClimateScheduleInput req;
		req.pending = ReadInt( input, -1000, 1000 );
		req.progress = ReadInt( input, -1000, 1000 );
		req.sea_level = ReadInt( input, -1000, 1000 );
		req.step = ReadInt( input, -1000, 1000 );
		req.threshold = ReadInt( input, -1000, 1000 );

		const auto res = game::backend::ecology::EvaluateClimateScheduleStep( req );
		out << "{\"pending\":" << res.pending
			<< ",\"progress\":" << res.progress
			<< ",\"refresh_requested\":";
		PrintBool( out, res.refresh_requested );
		out << ",\"sea_level\":" << res.sea_level
			<< ",\"step\":" << res.step
			<< ",\"threshold\":" << res.threshold << "}\n";
		return;
	}

	if ( op == "climate_shoreline" ) {
		game::backend::ecology::ShorelineMutationInput req;
		req.old_band = ReadInt( input, 0, 7 );
		req.climate_low_bits = ReadInt( input, 0, 255 );
		req.contour = ReadInt( input, -1000, 1000 );
		req.sea_level = ReadInt( input, -1000, 1000 );
		req.items = ReadUInt32( input );

		const auto res = game::backend::ecology::EvaluateShorelineMutation( req );
		out << "{\"band\":" << res.band
			<< ",\"climate_low_bits\":" << res.climate_low_bits
			<< ",\"contour\":" << res.contour
			<< ",\"draw_state\":" << res.draw_state
			<< ",\"items\":" << res.items
			<< ",\"rocky_flags\":" << res.rocky_flags
			<< ",\"visible_items\":";
		PrintUInt32Array( out, res.visible_items );
		out << "}\n";
		return;
	}

	if ( op == "climate_spawn" ) {
		game::backend::ecology::BloomSpawnInput req;
		req.slot = ReadInt( input, 0, 7 );
		req.x = ReadInt( input, 0, 512 );
		req.y = ReadInt( input, 0, 512 );
		req.region = ReadInt( input, 0, 255 );
		req.region_bases = ReadInt( input, 0, 1000 );
		req.occupant_flags = ReadInt( input, 0, 1000 );
		req.occupant_slot = ReadInt( input, 0, 7 );
		req.population = ReadInt( input, 0, 127 );
		req.prior_spawns = ReadInt( input, 0, 1000 );
		req.clean_mineral_modifier = ReadInt( input, -1000, 1000 );
		req.expansion = ReadBool( input );
		req.random_draw = ReadInt( input, 0, 32767 );
		req.vehicle_count = ReadInt( input, 0, 4096 );

		const auto res = game::backend::ecology::EvaluateBloomSpawn( req );
		out << "{\"pool_result\":";
		if ( res.pool_result == game::backend::ecology::SpawnPoolResult::Reserved ) {
			out << "\"reserved\"";
		}
		else if ( res.pool_result == game::backend::ecology::SpawnPoolResult::Full ) {
			out << "\"full\"";
		}
		else {
			out << "null";
		}
		out << ",\"random_draw_used\":";
		PrintBool( out, res.random_draw_used );
		out << ",\"requested\":";
		if ( res.requested.has_value() ) {
			out << "{\"owner\":" << res.requested->owner
				<< ",\"prototype\":" << res.requested->prototype
				<< ",\"x\":" << res.requested->x
				<< ",\"y\":" << res.requested->y << '}';
		}
		else {
			out << "null";
		}
		out << ",\"vehicle_count\":" << res.vehicle_count << "}\n";
		return;
	}

	if ( op == "climate_pearls" ) {
		game::backend::ecology::PlanetPearlsInput req;
		req.defeated_owner = ReadInt( input, 0, 7 );
		req.killer_owner = ReadInt( input, 0, 7 );
		req.recipient = ReadInt( input, 0, 7 );
		req.prototype = ReadInt( input, 0, 511 );
		req.turn = ReadInt( input, 0, 10000 );
		req.life_flags = ReadInt( input, 0, 255 );
		req.life_state_bit = ReadBool( input );
		req.prior_tally = ReadInt( input, 0, 100000 );
		req.planet = ReadInt( input, -16, 16 );
		req.credits = ReadInt( input, -100000, 1000000 );
		req.apply_credit = ReadBool( input );

		const auto res = game::backend::ecology::EvaluatePlanetPearls( req );
		out << "{\"credits\":" << res.credits << ",\"lifecycle\":";
		if ( res.lifecycle.has_value() ) {
			out << *res.lifecycle;
		}
		else {
			out << "null";
		}
		out << ",\"tally\":" << res.tally << "}\n";
		return;
	}

	// =========================================================================
	// 3. planet_events.pods.v1
	// =========================================================================
	if ( op == "pods_monolith" ) {
		game::backend::event::MonolithInterestInput req;
		req.weapon_rating = ReadInt( input, -16, 64 );
		req.morale = ReadInt( input, 0, 10 );
		req.social_morale = ReadInt( input, -16, 16 );
		req.faction_morale = ReadInt( input, -16, 16 );
		req.morale_immunity = ReadBool( input );
		req.home_base = ReadBool( input );
		req.creche = ReadBool( input );
		req.brood_pit = ReadBool( input );
		req.riot = ReadBool( input );
		req.upgraded = ReadBool( input );

		const auto res = game::backend::event::EvaluateMonolithInterest( req );
		out << "{\"effective_morale\":" << res.effective_morale
			<< ",\"wants_monolith\":";
		PrintBool( out, res.wants_monolith );
		out << "}\n";
		return;
	}

	if ( op == "pods_artifact_pod" ) {
		game::backend::event::ArtifactPodFallbackInput req;
		req.owner = ReadInt( input, 0, 7 );
		req.ocean = ReadBool( input );
		req.no_artifacts = ReadBool( input );
		req.artifact_objective = ReadBool( input );
		req.active_artifacts = ReadInt( input, 0, 1000 );
		req.pod_awards = ReadInt( input, 0, 1000 );
		req.artifact_explorer = ReadBool( input );
		const int base_count = ReadInt( input, 0, 64 );
		std::vector< game::backend::event::PodBaseEntry > bases( static_cast< size_t >( base_count ) );
		for ( int i = 0; i < base_count; ++i ) {
			bases[ static_cast< size_t >( i ) ].owner = ReadInt( input, 0, 7 );
			bases[ static_cast< size_t >( i ) ].linked = ReadBool( input );
		}
		req.bases = bases;

		const auto res = game::backend::event::EvaluateArtifactPodFallback( req );
		out << "{\"pod_awards_after\":" << res.pod_awards_after
			<< ",\"route\":\""
			<< ( res.route == game::backend::event::ArtifactPodRoute::SpawnCall ? "spawn_call" : "reroll" )
			<< "\",\"spawn_arguments\":";
		if ( res.spawn_arguments.has_value() ) {
			PrintIntArray( out, *res.spawn_arguments );
		}
		else {
			out << "null";
		}
		out << "}\n";
		return;
	}

	if ( op == "pods_artifact_base" ) {
		game::backend::event::ArtifactBaseDecisionInput req;
		req.owner = ReadInt( input, 0, 7 );
		req.base = ReadInt( input, 0, 511 );
		req.human = ReadBool( input );
		req.network_node = ReadBool( input );
		req.linked = ReadBool( input );
		req.translator_base = ReadInt( input, -1, 511 );
		req.production_id = ReadInt( input, -512, 512 );
		req.minerals = ReadInt( input, 0, 100000 );
		req.unit_cost_rows = ReadInt( input, 0, 1000 );

		const auto res = game::backend::event::EvaluateArtifactBaseDecision( req );
		const char* route_str = "continue";
		if ( res.route == game::backend::event::ArtifactBaseRoute::StudyCall ) {
			route_str = "study_call";
		}
		else if ( res.route == game::backend::event::ArtifactBaseRoute::ConsumeCall ) {
			route_str = "consume_call";
		}
		out << "{\"call_vehicle\":";
		if ( res.call_vehicle.has_value() ) {
			out << *res.call_vehicle;
		}
		else {
			out << "null";
		}
		out << ",\"mineral_snapshot\":" << res.mineral_snapshot
			<< ",\"minerals\":" << res.minerals
			<< ",\"previous_item\":" << res.previous_item
			<< ",\"route\":\"" << route_str << "\"}\n";
		return;
	}

	if ( op == "pods_artifact_study" ) {
		game::backend::event::ArtifactStudyInput req;
		req.owner = ReadInt( input, 0, 7 );
		req.base = ReadInt( input, -1, 511 );
		req.enabled = ReadUInt32( input );
		req.ownership = ReadUInt32( input );
		req.expansion = ReadBool( input );
		req.linked = ReadBool( input );
		req.player_flags = ReadUInt32( input );
		req.seed = ReadUInt32( input );

		const auto res = game::backend::event::EvaluateArtifactStudy( req );
		out << "{\"award_arguments\":";
		if ( res.award_arguments.has_value() ) {
			PrintIntArray( out, *res.award_arguments );
		}
		else {
			out << "null";
		}
		out << ",\"base_flags\":";
		if ( res.base_flags.has_value() ) {
			out << *res.base_flags;
		}
		else {
			out << "null";
		}
		out << ",\"player_flags\":" << res.player_flags
			<< ",\"seed_after\":" << res.seed_after << "}\n";
		return;
	}

	if ( op == "pods_artifact_leap" ) {
		game::backend::event::ArtifactTechLeapInput req;
		req.prerequisites[ 0 ] = ReadInt( input, -2, 88 );
		req.prerequisites[ 1 ] = ReadInt( input, -2, 88 );
		req.ancestor_owners = ReadUInt32( input );
		req.reactor_unlock = ReadBool( input );
		req.weapon_unlock = ReadBool( input );
		req.available_weapon = ReadInt( input, 0, 255 );
		req.weapon_rating = ReadInt( input, -1, 255 );
		req.faction_rank = ReadInt( input, 0, 7 );

		const bool valid = game::backend::event::EvaluateArtifactTechLeap( req );
		out << "{\"valid_tech_leap\":";
		PrintBool( out, valid );
		out << "}\n";
		return;
	}

	// =========================================================================
	// 4. planet_events.game_rules.v1
	// =========================================================================
	if ( op == "rules_calendar" ) {
		game::backend::event::CalendarInput req;
		req.difficulty = ReadInt( input, 0, 5 );
		req.start = ReadInt( input, 0, 10000 );
		req.early_end = ReadInt( input, 0, 10000 );
		req.late_end = ReadInt( input, 0, 10000 );
		req.turn = ReadInt( input, -100, 10000 );

		const auto res = game::backend::event::EvaluateCalendar( req );
		out << "{\"mission_year\":" << res.mission_year
			<< ",\"objective_points\":" << res.objective_points
			<< ",\"retirement_year\":" << res.retirement_year
			<< ",\"start_year\":" << res.start_year
			<< ",\"sudden_death_goal\":" << res.sudden_death_goal
			<< ",\"victory_bonus\":" << res.victory_bonus
			<< ",\"victory_goal\":" << res.victory_goal << "}\n";
		return;
	}

	if ( op == "rules_rating" ) {
		const int faction = ReadInt( input, 0, 7 );
		(void)faction;
		const int difficulty = ReadInt( input, 0, 5 );
		const int points = ReadInt( input, -1000000, 1000000 );
		const bool intense_rivalry = ReadBool( input );
		const bool blind_research = ReadBool( input );
		const bool iron_man = ReadBool( input );
		const bool tech_stagnation = ReadBool( input );
		const bool spoils_of_war = ReadBool( input );
		(void)blind_research;
		(void)iron_man;
		(void)tech_stagnation;
		(void)spoils_of_war;

		const int rating = game::backend::event::EvaluateScoreRating( points, difficulty, intense_rivalry );
		out << "{\"rating\":" << rating << "}\n";
		return;
	}

	if ( op == "rules_score" ) {
		game::backend::event::ScoreRulesInput req;
		req.faction = ReadInt( input, 0, 7 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.points = ReadInt( input, -1000000, 1000000 );
		req.native_life = ReadInt( input, 0, 2 );
		req.intense_rivalry = ReadBool( input );
		req.blind_research = ReadBool( input );
		req.iron_man = ReadBool( input );
		req.tech_stagnation = ReadBool( input );
		req.spoils_of_war = ReadBool( input );
		req.scenario = ReadBool( input );
		req.cheated = ReadBool( input );

		const auto res = game::backend::event::EvaluateScoreRules( req );
		out << "{\"components\":";
		PrintIntArray( out, res.components );
		out << ",\"faction_score\":" << res.faction_score
			<< ",\"rating\":" << res.rating
			<< ",\"total\":" << res.total << "}\n";
		return;
	}

	if ( op == "rules_market" ) {
		game::backend::event::WholeMarketQuoteInput req;
		req.buyer = ReadInt( input, 1, 7 );
		req.flat = ReadBool( input );
		for ( size_t i = 0; i < 7; ++i ) {
			req.credits[ i ] = ReadInt( input, 0, 1000000 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.relations[ i ] = static_cast< game::backend::event::MarketRelation >( ReadInt( input, 0, 3 ) );
		}
		const int base_count = ReadInt( input, 0, 64 );
		std::vector< game::backend::event::MarketBaseEntry > bases( static_cast< size_t >( base_count ) );
		for ( int i = 0; i < base_count; ++i ) {
			bases[ static_cast< size_t >( i ) ].owner = ReadInt( input, 0, 7 );
			bases[ static_cast< size_t >( i ) ].population = ReadInt( input, 1, 127 );
			bases[ static_cast< size_t >( i ) ].hq = ReadBool( input );
		}
		req.bases = bases;

		const int quote = game::backend::event::EvaluateWholeMarketQuote( req );
		out << "{\"energy_quote\":" << quote << "}\n";
		return;
	}

	if ( op == "rules_ballot" ) {
		game::backend::event::SupremeLeaderBallotInput req;
		req.living = ReadUInt32( input );
		req.aliens = ReadUInt32( input );
		for ( size_t i = 0; i < 7; ++i ) {
			req.weights[ i ] = ReadInt( input, 0, 10000 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.ballots[ i ] = static_cast< game::backend::event::SupremeLeaderVote >( ReadInt( input, 0, 2 ) );
		}

		const auto res = game::backend::event::EvaluateSupremeLeaderBallot( req );
		out << "{\"opposing_weight\":" << res.opposing_weight
			<< ",\"resolution\":" << res.resolution
			<< ",\"total_weight\":" << res.total_weight
			<< ",\"yes_weight\":" << res.yes_weight << "}\n";
		return;
	}

	if ( op == "rules_victory" ) {
		game::backend::event::VictoryScanInput req;
		req.living = ReadUInt32( input );
		req.player = ReadInt( input, 1, 7 );
		req.pacts = ReadUInt32( input );
		req.cooperative = ReadBool( input );
		req.turn = ReadInt( input, 0, 10000 );
		req.year = ReadInt( input, 0, 10000 );
		req.end = ReadInt( input, 0, 10000 );
		for ( size_t i = 0; i < 7; ++i ) {
			req.market_turns[ i ] = ReadInt( input, -100, 10000 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.investments[ i ] = ReadInt( input, 0, 1000000 );
		}

		const auto res = game::backend::event::EvaluateVictoryScan( req );
		out << "{\"faction_flags\":";
		PrintUInt32Array( out, res.faction_flags );
		out << ",\"game_state\":" << res.game_state
			<< ",\"victory_type\":" << res.victory_type << "}\n";
		return;
	}

	if ( op == "rules_transcending" ) {
		game::backend::event::TranscendingInput req;
		req.voice_site = ReadInt( input, -1, 511 );
		const int base_count = ReadInt( input, 0, 64 );
		std::vector< game::backend::event::TranscendingBaseEntry > bases( static_cast< size_t >( base_count ) );
		for ( int i = 0; i < base_count; ++i ) {
			bases[ static_cast< size_t >( i ) ].owner = ReadInt( input, 0, 7 );
			bases[ static_cast< size_t >( i ) ].production = ReadInt( input, -512, 512 );
		}
		req.bases = bases;

		const auto res = game::backend::event::EvaluateTranscending( req );
		out << "{\"ascending\":" << res.ascending << ",\"transcending\":";
		PrintIntArray( out, res.transcending );
		out << "}\n";
		return;
	}

	if ( op == "rules_event_clock" ) {
		game::backend::event::EventClockInput req;
		req.start_year = ReadInt( input, 0, 10000 );
		req.turn = ReadInt( input, 0, 10000 );
		req.perihelion = ReadBool( input );
		req.sunspots = ReadInt( input, -10000, 10000 );
		req.dust_cloud = ReadInt( input, -10000, 10000 );
		req.solar_flares = ReadInt( input, -100, 100 );
		const int count = ReadInt( input, 0, 64 );
		std::vector< game::backend::event::BaseEventEntry > events( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			events[ static_cast< size_t >( i ) ].flags = ReadUInt32( input );
			events[ static_cast< size_t >( i ) ].turns = ReadInt( input, -100, 1000 );
		}
		req.base_events = events;

		const auto res = game::backend::event::EvaluateEventClock( req );
		const char* cp = nullptr;
		switch ( res.checkpoint ) {
			case game::backend::event::EventClockCheckpoint::EarlyExit:
				cp = "early_exit";
				break;
			case game::backend::event::EventClockCheckpoint::SunspotsEnded:
				cp = "sunspots_ended";
				break;
			case game::backend::event::EventClockCheckpoint::DustCloudEnded:
				cp = "dust_cloud_ended";
				break;
			case game::backend::event::EventClockCheckpoint::PerihelionBegan:
				cp = "perihelion_began";
				break;
			case game::backend::event::EventClockCheckpoint::PerihelionEnded:
				cp = "perihelion_ended";
				break;
		}
		out << "{\"base_events\":[";
		for ( size_t i = 0; i < res.base_events.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"flags\":" << res.base_events[ i ].flags
				<< ",\"turns\":" << res.base_events[ i ].turns << '}';
		}
		out << "],\"checkpoint\":\"" << cp
			<< "\",\"dust_cloud\":" << res.dust_cloud
			<< ",\"perihelion\":";
		PrintBool( out, res.perihelion );
		out << ",\"solar_flares\":" << res.solar_flares
			<< ",\"sunspots\":" << res.sunspots << "}\n";
		return;
	}

	if ( op == "rules_event_draw" ) {
		game::backend::event::EventDrawInput req;
		req.upkeep = ReadBool( input );
		req.bell_curve = ReadBool( input );
		req.difficulty = ReadInt( input, 0, 5 );
		req.turn = ReadInt( input, 0, 10000 );
		req.map_seed = ReadUInt32( input );
		req.seed = ReadUInt32( input );
		req.base_count = ReadInt( input, 0, 1000 );
		req.owners = ReadInt( input, 1, 7 );
		req.population = ReadInt( input, 0, 127 );
		req.flags = ReadUInt32( input );

		const auto res = game::backend::event::EvaluateEventDraw( req );
		out << "{\"base_draw\":";
		if ( res.base_draw.has_value() ) {
			out << *res.base_draw;
		}
		else {
			out << "null";
		}
		out << ",\"checkpoint\":\""
			<< ( res.checkpoint == game::backend::event::EventDrawCheckpoint::EventIndexDrawn
					 ? "event_index_drawn"
					 : "early_exit" )
			<< "\",\"event_index\":";
		if ( res.event_index.has_value() ) {
			out << *res.event_index;
		}
		else {
			out << "null";
		}
		out << ",\"final_seed\":" << res.final_seed << "}\n";
		return;
	}

	// =========================================================================
	// 5. planet_events.stack_and_sensor.v1
	// =========================================================================
	if ( op == "stacks_sensor" ) {
		game::backend::event::SensorQueryInput req;
		req.x = ReadInt( input, 0, 512 );
		req.y = ReadInt( input, 0, 512 );
		req.flat = ReadBool( input );
		req.items = ReadUInt32( input );
		const int count = ReadInt( input, 0, 64 );
		std::vector< game::backend::event::SensorBaseSite > bases( static_cast< size_t >( count ) );
		for ( int i = 0; i < count; ++i ) {
			bases[ static_cast< size_t >( i ) ].x = ReadInt( input, 0, 512 );
			bases[ static_cast< size_t >( i ) ].y = ReadInt( input, 0, 512 );
			bases[ static_cast< size_t >( i ) ].survey = ReadBool( input );
		}
		req.bases = bases;

		const auto res = game::backend::event::EvaluateSensorSource( req );
		out << "{\"nearest_distance_cache\":" << res.nearest_distance_cache
			<< ",\"sensor_source\":" << res.sensor_source << "}\n";
		return;
	}

	if ( op == "stacks_design" ) {
		game::backend::event::DesignAvailabilityInput req;
		req.slot = ReadInt( input, 0, 511 );
		req.faction = ReadInt( input, 0, 7 );
		req.active = ReadBool( input );
		req.obsolete = ReadUInt32( input );
		req.tech = ReadInt( input, -2, 88 );
		req.prereq_a = ReadInt( input, -2, 88 );
		req.prereq_b = ReadInt( input, -2, 88 );
		req.tech_owners = ReadUInt32( input );
		req.triad = ReadInt( input, 0, 2 );
		req.weapon = ReadInt( input, 0, 64 );
		req.armor = ReadInt( input, 0, 64 );
		req.ability_bits = ReadUInt32( input );
		req.plan = ReadInt( input, 0, 32 );
		req.expansion = ReadBool( input );
		req.no_colonies = ReadBool( input );
		req.use_base = ReadBool( input );
		req.base_x = ReadInt( input, 0, 512 );
		req.base_y = ReadInt( input, 0, 512 );
		req.flat = ReadBool( input );
		req.sea_tiles = ReadUInt32( input );

		const auto res = game::backend::event::EvaluateDesignAvailability( req );
		out << "{\"available\":";
		PrintBool( out, res.available );
		out << ",\"coast_index\":";
		if ( res.coast_index.has_value() ) {
			out << *res.coast_index;
		}
		else {
			out << "null";
		}
		out << "}\n";
		return;
	}

	if ( op == "stacks_availability" ) {
		game::backend::event::PlacementAvailabilityInput req;
		req.action = ReadInt( input, 0, 32 );
		req.land_tech = ReadInt( input, -2, 88 );
		req.sea_tech = ReadInt( input, -2, 88 );
		req.known = ReadUInt32( input );
		req.owner = ReadInt( input, 0, 7 );
		req.project_owner = ReadInt( input, -1, 7 );
		req.no_terraform = ReadBool( input );

		const auto res = game::backend::event::EvaluatePlacementAvailability( req );
		out << "{\"land_available\":";
		PrintBool( out, res.land_available );
		out << ",\"sea_available\":";
		PrintBool( out, res.sea_available );
		out << "}\n";
		return;
	}

	if ( op == "stacks_site" ) {
		game::backend::event::PlacementSiteInput req;
		req.altitude = ReadInt( input, 0, 10 );
		req.rainfall = ReadInt( input, 0, 4 );
		req.rockiness = ReadInt( input, 0, 4 );
		req.items = ReadUInt32( input );
		req.knows_tech = ReadBool( input );
		req.sensor = static_cast< game::backend::event::NearbySensorKind >( ReadInt( input, 0, 3 ) );
		req.tile_owner = ReadInt( input, -1, 7 );
		req.surround_owner = ReadInt( input, -1, 7 );

		const auto res = game::backend::event::EvaluatePlacementSite( req );
		out << "{\"former_choice_code\":" << res.former_choice_code
			<< ",\"good_sensor\":";
		PrintBool( out, res.good_sensor );
		out << "}\n";
		return;
	}

	if ( op == "stacks_transfer" ) {
		game::backend::event::StackTransferInput req;
		req.source_items = ReadUInt32( input );
		req.destination_items = ReadUInt32( input );
		req.move = ReadInt( input, 0, 63 );
		req.same_site = ReadBool( input );
		req.owner_filter = ReadInt( input, -1, 7 );

		const int unit_count = ReadInt( input, 1, 64 );
		std::vector< game::backend::event::StackUnitSpec > units( static_cast< size_t >( unit_count ) );
		for ( int i = 0; i < unit_count; ++i ) {
			units[ static_cast< size_t >( i ) ].owner = ReadInt( input, 0, 7 );
			units[ static_cast< size_t >( i ) ].design = ReadInt( input, 0, 5 );
			units[ static_cast< size_t >( i ) ].morale = ReadInt( input, 0, 6 );
		}
		const int src_count = ReadInt( input, 1, 64 );
		std::vector< int > src( static_cast< size_t >( src_count ) );
		for ( int i = 0; i < src_count; ++i ) {
			src[ static_cast< size_t >( i ) ] = ReadInt( input, 0, unit_count - 1 );
		}
		const int dst_count = ReadInt( input, 0, 64 );
		std::vector< int > dst( static_cast< size_t >( dst_count ) );
		for ( int i = 0; i < dst_count; ++i ) {
			dst[ static_cast< size_t >( i ) ] = ReadInt( input, 0, unit_count - 1 );
		}
		req.units = units;
		req.source = src;
		req.destination = dst;

		const auto res = game::backend::event::EvaluateStackTransfer( req );
		out << "{\"before\":";
		PrintStackSnapshot( out, res.before );
		out << ",\"drop_result\":" << res.drop_result
			<< ",\"dropped\":";
		PrintStackSnapshot( out, res.dropped );
		out << ",\"lift_result\":" << res.lift_result
			<< ",\"lifted\":";
		PrintStackSnapshot( out, res.lifted );
		out << ",\"stack_query\":{\"air\":" << res.stack_query.air
			<< ",\"armor_sum\":" << res.stack_query.armor_sum
			<< ",\"artillery_bit\":" << res.stack_query.artillery_bit
			<< ",\"clean_reactor_bit\":" << res.stack_query.clean_reactor_bit
			<< ",\"cost_sum\":" << res.stack_query.cost_sum
			<< ",\"encryption_bit\":" << res.stack_query.encryption_bit
			<< ",\"land\":" << res.stack_query.land
			<< ",\"missile_count\":" << res.stack_query.missile_count
			<< ",\"offense_sum\":" << res.stack_query.offense_sum
			<< ",\"owner_count\":" << res.stack_query.owner_count
			<< ",\"sea\":" << res.stack_query.sea
			<< ",\"transport_balance\":" << res.stack_query.transport_balance << "}}\n";
		return;
	}

	// =========================================================================
	// 6. diplomacy.bilateral_treaty_transitions.v1
	// =========================================================================
	if ( op == "treaty_sequence" ) {
		game::backend::diplomacy::TreatySequenceInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.current = ReadInt( input, 1, 7 );
		req.turn = ReadInt( input, 0, 10000 );
		req.ambience = ReadInt( input, -1000, 1000 );
		for ( size_t i = 0; i < 2; ++i ) {
			req.initial[ i ].status = ReadUInt32( input );
			req.initial[ i ].agenda = ReadUInt32( input );
			req.initial[ i ].combat = ReadInt( input, -1000, 1000 );
			req.initial[ i ].spoke = ReadInt( input, -10000, 10000 );
			req.initial[ i ].reputation = ReadInt( input, -1000, 1000 );
		}
		const int step_count = ReadInt( input, 0, 32 );
		std::vector< game::backend::diplomacy::TreatyStep > steps( static_cast< size_t >( step_count ) );
		for ( int i = 0; i < step_count; ++i ) {
			steps[ static_cast< size_t >( i ) ].operation =
				static_cast< game::backend::diplomacy::TreatyStepOperation >( ReadInt( input, 0, 4 ) );
			steps[ static_cast< size_t >( i ) ].mask = ReadUInt32( input );
			steps[ static_cast< size_t >( i ) ].reverse = ReadBool( input );
		}
		req.steps = steps;

		const auto cps = game::backend::diplomacy::EvaluateTreatySequence( req );
		out << "{\"checkpoints\":[";
		for ( size_t i = 0; i < cps.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			const auto& cp = cps[ i ];
			out << "{\"agenda\":";
			PrintUInt32Array( out, cp.agenda );
			out << ",\"ambience\":" << cp.ambience
				<< ",\"combat\":";
			PrintIntArray( out, cp.combat );
			out << ",\"reputation\":";
			PrintIntArray( out, cp.reputation );
			out << ",\"spoke\":";
			PrintIntArray( out, cp.spoke );
			out << ",\"status\":";
			PrintUInt32Array( out, cp.status );
			out << '}';
		}
		out << "]}\n";
		return;
	}

	if ( op == "treaty_surrender" ) {
		game::backend::diplomacy::SurrenderEvaluationInput req;
		req.turn = ReadInt( input, 0, 10000 );
		req.bases = ReadInt( input, 0, 1000 );
		req.might[ 0 ] = ReadInt( input, 0, 1000000 );
		req.might[ 1 ] = ReadInt( input, 0, 1000000 );
		req.military[ 0 ] = ReadInt( input, 0, 1000000 );
		req.military[ 1 ] = ReadInt( input, 0, 1000000 );
		req.rival_rank = ReadInt( input, 0, 16 );
		req.rival_status = ReadUInt32( input );
		req.rival_agenda = ReadUInt32( input );
		req.allies = ReadInt( input, 0, 7 );

		const auto res = game::backend::diplomacy::EvaluateSurrenderEligibility( req );
		out << "{\"can_surrender\":" << res.can_surrender
			<< ",\"friction\":" << res.friction
			<< ",\"hostility\":" << res.hostility
			<< ",\"previous_hostility\":" << res.previous_hostility
			<< ",\"rival_pact_score\":" << res.rival_pact_score
			<< ",\"rival_pacts\":" << res.rival_pacts
			<< ",\"tribute_demand\":" << res.tribute_demand << "}\n";
		return;
	}

	if ( op == "treaty_intervention" ) {
		game::backend::diplomacy::PactInterventionInput req;
		req.alive = ReadUInt32( input );
		req.humans = ReadUInt32( input );
		req.defender = ReadInt( input, 1, 7 );
		req.attacker = ReadInt( input, 1, 7 );
		req.current = ReadInt( input, 1, 7 );
		for ( size_t i = 0; i < 7; ++i ) {
			req.to_attacker[ i ] = ReadUInt32( input );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.to_defender[ i ] = ReadUInt32( input );
		}

		const auto res = game::backend::diplomacy::EvaluatePactIntervention( req );
		out << "{\"changes\":[";
		for ( size_t i = 0; i < res.changes.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			const auto& ch = res.changes[ i ];
			out << '{';
			bool first = true;
			if ( ch.combat.has_value() ) {
				out << "\"combat\":" << *ch.combat;
				first = false;
			}
			if ( ch.counter.has_value() ) {
				if ( !first ) out << ',';
				out << "\"counter\":" << *ch.counter;
				first = false;
			}
			if ( !first ) out << ',';
			out << "\"from\":" << ch.from;
			if ( ch.spoke.has_value() ) {
				out << ",\"spoke\":" << *ch.spoke;
			}
			out << ",\"status\":" << ch.status
				<< ",\"to\":" << ch.to << '}';
		}
		out << "],\"dialogs\":[";
		for ( size_t i = 0; i < res.dialogs.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"ally\":\"" << res.dialogs[ i ].ally
				<< "\",\"key\":\"" << res.dialogs[ i ].key << "\"}";
		}
		out << "]}\n";
		return;
	}

	if ( op == "treaty_escalation" ) {
		game::backend::diplomacy::EscalationInput req;
		req.hostility = ReadInt( input, -100, 100 );
		req.refused = ReadBool( input );
		req.last_spoke = ReadInt( input, -10000, 10000 );
		req.player_status = ReadUInt32( input );
		req.rival_status = ReadUInt32( input );

		const auto res = game::backend::diplomacy::EvaluateRefusedDemandEscalation( req );
		const char* br = "continue";
		if ( res.branch == game::backend::diplomacy::EscalationBranch::ContinueAtSpokeCheck ) {
			br = "continue_at_spoke_check";
		}
		else if ( res.branch == game::backend::diplomacy::EscalationBranch::VendettaSet ) {
			br = "vendetta_set";
		}
		out << "{\"branch\":\"" << br << "\",\"combat\":";
		PrintIntArray( out, res.combat );
		out << ",\"status\":";
		PrintUInt32Array( out, res.status );
		out << "}\n";
		return;
	}

	if ( op == "treaty_unmet_commlink" ) {
		game::backend::diplomacy::UnmetCommlinkInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.alive = ReadBool( input );

		const auto res = game::backend::diplomacy::EvaluateUnmetCommlink( req );
		out << "{\"notices\":[{\"duration_ms\":" << res.duration_ms
			<< ",\"key\":\"" << res.notice_key << "\"}]"
			<< ",\"returned\":" << res.returned
			<< ",\"selected_target_word\":" << res.selected_target_word << "}\n";
		return;
	}

	if ( op == "treaty_contact" ) {
		game::backend::diplomacy::ContactInvitationInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.alien_mask = ReadUInt32( input );
		req.social_psych_owners = ReadUInt32( input );
		req.progenitor_psych_owners = ReadUInt32( input );
		req.caption_off = ReadBool( input );
		req.initial_mode = ReadInt( input, -10, 10 );
		req.button = ReadInt( input, 0, 10 );

		const auto res = game::backend::diplomacy::EvaluateContactInvitation( req );
		const char* cp = "invitation_dispatch";
		if ( res.checkpoint == game::backend::diplomacy::ContactCheckpoint::LanguageRefusal ) {
			cp = "language_refusal";
		}
		else if ( res.checkpoint == game::backend::diplomacy::ContactCheckpoint::CachedReturn ) {
			cp = "cached_return";
		}
		out << "{\"buttons_used\":";
		PrintIntVec( out, res.buttons_used );
		out << ",\"caption_mode\":" << res.caption_mode
			<< ",\"caption_off\":" << res.caption_off
			<< ",\"checkpoint\":\"" << cp
			<< "\",\"contact_target\":" << res.contact_target
			<< ",\"return_value\":";
		if ( res.return_value.has_value() ) {
			out << *res.return_value;
		}
		else {
			out << "null";
		}
		out << "}\n";
		return;
	}

	// =========================================================================
	// 7. diplomacy.negotiated_trade.v1
	// =========================================================================
	if ( op == "trade_exchange_gate" ) {
		game::backend::diplomacy::ExchangeGateInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.status[ 0 ] = ReadUInt32( input );
		req.status[ 1 ] = ReadUInt32( input );
		req.friction = ReadInt( input, -100, 100 );
		req.hostility = ReadInt( input, -100, 100 );
		req.captured = ReadInt( input, 0, 100 );
		req.rival = RivalCodeToName( ReadInt( input, 0, 2 ) );

		const bool refused = game::backend::diplomacy::EvaluateExchangeHostilityGateRefusal( req );
		out << "{\"hostility_gate\":\"" << ( refused ? "refusal" : "continue" ) << "\"}\n";
		return;
	}

	if ( op == "trade_maps" ) {
		game::backend::diplomacy::MapTradeInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.seed = ReadUInt32( input );
		req.status[ 0 ] = ReadUInt32( input );
		req.status[ 1 ] = ReadUInt32( input );
		req.friction = ReadInt( input, -100, 100 );
		req.patience = ReadInt( input, -100, 100 );
		req.history[ 0 ] = ReadUInt32( input );
		req.history[ 1 ] = ReadUInt32( input );
		const int tile_count = ReadInt( input, 0, 64 );
		req.tiles.resize( static_cast< size_t >( tile_count ) );
		for ( int i = 0; i < tile_count; ++i ) {
			auto& t = req.tiles[ static_cast< size_t >( i ) ];
			t.visible = ReadUInt32( input );
			t.items = ReadUInt32( input );
			for ( size_t j = 0; j < 7; ++j ) {
				t.known[ j ] = ReadUInt32( input );
			}
		}

		const auto res = game::backend::diplomacy::EvaluateMapTrade( req );
		out << "{\"events\":";
		PrintTradeEvents( out, res.events );
		out << ",\"final_seed\":" << res.final_seed
			<< ",\"history\":";
		PrintUInt32Array( out, res.history );
		out << ",\"map_trade_flag\":" << res.map_trade_flag
			<< ",\"patience\":" << res.patience
			<< ",\"tiles\":[";
		for ( size_t i = 0; i < res.tiles.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << "{\"known\":";
			PrintUInt32Array( out, res.tiles[ i ].known );
			out << ",\"visible\":" << res.tiles[ i ].visible << '}';
		}
		out << "]}\n";
		return;
	}

	if ( op == "trade_exchange" ) {
		game::backend::diplomacy::TechExchangeInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.no_trade = ReadBool( input );
		const int row_count = ReadInt( input, 0, 89 );
		req.rows.resize( static_cast< size_t >( row_count ) );
		for ( int i = 0; i < row_count; ++i ) {
			auto& r = req.rows[ static_cast< size_t >( i ) ];
			r.tech = ReadInt( input, 0, 88 );
			r.owners = ReadUInt32( input );
			for ( size_t j = 0; j < 4; ++j ) {
				r.weights[ j ] = ReadInt( input, 0, 100 );
			}
		}

		const auto res = game::backend::diplomacy::EvaluateTechExchange( req );
		out << "{\"offered\":[";
		for ( size_t i = 0; i < res.offered.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '[' << res.offered[ i ].tech << ',' << res.offered[ i ].score << ']';
		}
		out << "],\"wanted\":[";
		for ( size_t i = 0; i < res.wanted.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '[' << res.wanted[ i ].tech << ',' << res.wanted[ i ].score << ']';
		}
		out << "]}\n";
		return;
	}

	if ( op == "trade_purchase" ) {
		game::backend::diplomacy::TechPurchaseInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.seed = ReadUInt32( input );
		req.turn = ReadInt( input, 0, 10000 );
		req.counter = ReadInt( input, 0, 100 );
		req.offered = ReadInt( input, -1, 88 );
		req.wants = ReadInt( input, -1, 88 );
		req.owners = ReadUInt32( input );
		for ( size_t j = 0; j < 4; ++j ) {
			req.weights[ j ] = ReadInt( input, 0, 100 );
		}
		req.energy[ 0 ] = ReadInt( input, 0, 1000000 );
		req.energy[ 1 ] = ReadInt( input, 0, 1000000 );
		req.status[ 0 ] = ReadUInt32( input );
		req.status[ 1 ] = ReadUInt32( input );
		req.high_price = ReadBool( input );
		req.rival_hostile = ReadBool( input );
		req.rival = RivalCodeToName( ReadInt( input, 0, 2 ) );

		const auto res = game::backend::diplomacy::EvaluateTechPurchase( req );
		out << "{\"energy\":";
		PrintIntArray( out, res.energy );
		out << ",\"events\":";
		PrintTradeEvents( out, res.events );
		out << ",\"final_seed\":" << res.final_seed
			<< ",\"returned\":" << res.returned << "}\n";
		return;
	}

	if ( op == "trade_energy" ) {
		game::backend::diplomacy::EnergyTradeInput req;
		req.first = ReadInt( input, 1, 7 );
		req.second = ReadInt( input, 1, 7 );
		req.seed = ReadUInt32( input );
		req.counter = ReadInt( input, 0, 100 );
		req.choice = ReadInt( input, 0, 10 );
		req.patience = ReadInt( input, -100, 100 );
		req.reputation = ReadInt( input, -100, 100 );
		req.status[ 0 ] = ReadUInt32( input );
		req.status[ 1 ] = ReadUInt32( input );
		req.energy[ 0 ] = ReadInt( input, 0, 1000000 );
		req.energy[ 1 ] = ReadInt( input, 0, 1000000 );
		req.balance[ 0 ] = ReadInt( input, -1000000, 1000000 );
		req.balance[ 1 ] = ReadInt( input, -1000000, 1000000 );
		req.payment[ 0 ] = ReadInt( input, -1000000, 1000000 );
		req.payment[ 1 ] = ReadInt( input, -1000000, 1000000 );
		req.commerce[ 0 ] = ReadInt( input, -100, 100 );
		req.commerce[ 1 ] = ReadInt( input, -100, 100 );
		req.rank[ 0 ] = ReadInt( input, 0, 100 );
		req.rank[ 1 ] = ReadInt( input, 0, 100 );
		req.tech_rank[ 0 ] = ReadInt( input, 0, 100 );
		req.tech_rank[ 1 ] = ReadInt( input, 0, 100 );
		req.rival = RivalCodeToName( ReadInt( input, 0, 2 ) );

		const auto res = game::backend::diplomacy::EvaluateEnergyTrade( req );
		out << "{\"balance\":";
		PrintIntArray( out, res.balance );
		out << ",\"energy\":";
		PrintIntArray( out, res.energy );
		out << ",\"events\":";
		PrintTradeEvents( out, res.events );
		out << ",\"final_seed\":" << res.final_seed
			<< ",\"patience\":" << res.patience
			<< ",\"payment\":";
		PrintIntArray( out, res.payment );
		out << ",\"returned\":" << res.returned
			<< ",\"rival_energy_value\":" << res.rival_energy_value << "}\n";
		return;
	}

	// =========================================================================
	// 8. probe.field_quote_base_actions_and_theft_scan.v1
	// =========================================================================
	if ( op == "probe_field" ) {
		game::backend::espionage::FieldSubversionInput req;
		req.actor = ReadInt( input, 1, 7 );
		req.target = ReadInt( input, 1, 7 );
		req.target_credits = ReadInt( input, 0, 1000000 );
		req.actor_credits = ReadInt( input, 0, 1000000 );
		req.target_probe = ReadInt( input, -16, 16 );
		const bool has_hq = ReadBool( input );
		const int hq_x = ReadInt( input, 0, 512 );
		const int hq_y = ReadInt( input, 0, 512 );
		if ( has_hq ) {
			req.hq = std::array< int, 2 >{ hq_x, hq_y };
		}
		req.flat_map = ReadBool( input );
		req.punishment_sphere = ReadBool( input );
		req.net_hack = ReadBool( input );
		req.hunter_seeker = ReadBool( input );
		req.immune = ReadBool( input );
		req.encrypted = ReadBool( input );
		req.air_superiority = ReadBool( input );
		req.enhanced = ReadBool( input );
		req.stacked = ReadBool( input );
		req.prototype_cost = ReadInt( input, 0, 1000 );
		req.target_kind = static_cast< game::backend::espionage::FieldTargetKind >( ReadInt( input, 0, 3 ) );
		req.plan = static_cast< game::backend::espionage::FieldTargetPlan >( ReadInt( input, 0, 2 ) );
		req.cost_percent = ReadInt( input, 0, 1000 );

		const auto res = game::backend::espionage::EvaluateFieldSubversionOffer( req );
		if ( res.kind == game::backend::espionage::FieldSubversionOutcomeKind::ClosedBeforeOffer ) {
			out << "{\"closed_before_offer\":true}\n";
			return;
		}
		if ( res.kind == game::backend::espionage::FieldSubversionOutcomeKind::Notice ) {
			out << "{\"notice\":\"" << res.notice << "\"}\n";
			return;
		}
		out << "{\"available_credits\":" << res.available_credits
			<< ",\"quote_credits\":" << res.quote_credits
			<< ",\"rate_text\":[\"" << res.rate_text[ 0 ] << "\",\"" << res.rate_text[ 1 ] << "\"]"
			<< ",\"sections\":";
		PrintStringVec( out, res.sections );
		out << "}\n";
		return;
	}

	if ( op == "probe_base_menu" ) {
		game::backend::espionage::BaseProbeMenuInput req;
		req.actor = ReadInt( input, 1, 7 );
		req.target = ReadInt( input, 1, 7 );
		req.headquarters = ReadBool( input );
		req.infiltrated = ReadBool( input );
		req.steal_enabled = ReadBool( input );
		req.expansion = ReadBool( input );
		req.captive_slot = ReadInt( input, -1, 7 );
		const int tech_count = ReadInt( input, 0, 89 );
		req.technologies.resize( static_cast< size_t >( tech_count ) );
		for ( int i = 0; i < tech_count; ++i ) {
			auto& t = req.technologies[ static_cast< size_t >( i ) ];
			t.id = ReadInt( input, 0, 88 );
			t.owners = ReadUInt32( input );
			t.prerequisites[ 0 ] = ReadInt( input, -2, 88 );
			t.prerequisites[ 1 ] = ReadInt( input, -2, 88 );
			t.gene_warfare = ReadBool( input );
		}

		const auto res = game::backend::espionage::EvaluateBaseProbeMenu( req );
		out << "{\"action_ids\":";
		PrintIntVec( out, res.action_ids );
		out << ",\"sections\":";
		PrintStringVec( out, res.sections );
		out << "}\n";
		return;
	}

	if ( op == "probe_theft_scan" ) {
		game::backend::espionage::TheftScanInput req;
		req.actor = ReadInt( input, 1, 7 );
		req.target = ReadInt( input, 1, 7 );
		req.rng_seed = ReadUInt32( input );
		const int tech_count = ReadInt( input, 0, 89 );
		req.technologies.resize( static_cast< size_t >( tech_count ) );
		for ( int i = 0; i < tech_count; ++i ) {
			auto& t = req.technologies[ static_cast< size_t >( i ) ];
			t.id = ReadInt( input, 0, 88 );
			t.owners = ReadUInt32( input );
			t.prerequisites[ 0 ] = ReadInt( input, -2, 88 );
			t.prerequisites[ 1 ] = ReadInt( input, -2, 88 );
			t.gene_warfare = ReadBool( input );
		}

		const auto res = game::backend::espionage::EvaluateTheftCandidateScan( req );
		out << "{\"candidate_id\":" << res.candidate_id
			<< ",\"candidates_rejected\":" << res.candidates_rejected
			<< ",\"rng_state_after\":" << res.rng_state_after << "}\n";
		return;
	}

	// =========================================================================
	// 9. technology.acquisition_and_research.v1
	// =========================================================================
	if ( op == "tech_grant" ) {
		game::backend::technology::TechGrantInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.tech = ReadInt( input, 0, 88 );
		req.owners = ReadUInt32( input );
		req.flags = ReadUInt32( input );
		req.source = ReadInt( input, -10, 7 );
		req.project_owner = ReadInt( input, -1, 7 );
		req.share_owner = ReadInt( input, -1, 7 );
		req.share_threshold = ReadInt( input, 0, 7 );
		req.turn = ReadInt( input, 0, 10000 );
		req.researching = ReadBool( input );

		const auto res = game::backend::technology::EvaluateTechGrant( req );
		out << "{\"achieved_counts\":";
		PrintIntArray( out, res.achieved_counts );
		out << ",\"commerce\":";
		PrintIntArray( out, res.commerce );
		out << ",\"fungus\":[";
		for ( size_t i = 0; i < 7; ++i ) {
			if ( i > 0 ) out << ',';
			PrintIntArray( out, res.fungus[ i ] );
		}
		out << "],\"owner_mask\":" << res.owner_mask
			<< ",\"player_flags\":";
		PrintUInt32Array( out, res.player_flags );
		out << ",\"rankings\":";
		PrintIntArray( out, res.rankings );
		out << ",\"sources\":";
		PrintIntArray( out, res.sources );
		out << ",\"targets\":";
		PrintIntArray( out, res.targets );
		out << ",\"transcendent_counts\":";
		PrintIntArray( out, res.transcendent_counts );
		out << "}\n";
		return;
	}

	if ( op == "tech_research" ) {
		game::backend::technology::TechResearchInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.starting_labs = ReadInt( input, -10000, 100000 );
		req.cost = ReadInt( input, 0, 100000 );
		req.credit = ReadInt( input, -10000, 100000 );
		req.secrets = ReadBool( input );
		req.owners = ReadUInt32( input );
		req.defer = ReadBool( input );

		const auto res = game::backend::technology::EvaluateTechResearch( req );
		out << "{\"achieved_count\":" << res.achieved_count
			<< ",\"cost\":" << res.cost
			<< ",\"labs\":" << res.labs
			<< ",\"owner_masks\":";
		PrintUInt32Array( out, res.owner_masks );
		out << ",\"player_flags\":" << res.player_flags
			<< ",\"saved_advances\":" << res.saved_advances
			<< ",\"target\":" << res.target << "}\n";
		return;
	}

	if ( op == "tech_pick" ) {
		game::backend::technology::TechPickInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.known = ReadUInt32( input );
		req.priorities = ReadUInt32( input );
		req.rotation = ReadInt( input, -100, 100 );
		req.human = ReadBool( input );
		req.seed = ReadUInt32( input );

		const auto res = game::backend::technology::EvaluateBlindTechPick( req );
		out << "{\"crt_rng\":" << res.crt_rng
			<< ",\"game_rng\":" << res.game_rng
			<< ",\"selected\":" << res.selected
			<< ",\"weights\":[";
		for ( size_t i = 0; i < 4; ++i ) {
			if ( i > 0 ) out << ',';
			PrintIntArray( out, res.weights[ i ] );
		}
		out << "]}\n";
		return;
	}

	if ( op == "tech_setup" ) {
		game::backend::technology::TechSetupInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.turn = ReadInt( input, 0, 10000 );
		req.expansion = ReadBool( input );
		req.alien = ReadBool( input );
		req.configured_bonus = ReadBool( input );
		req.initial_owners = ReadUInt32( input );

		const auto res = game::backend::technology::EvaluateStartingTechSetup( req );
		out << "{\"achieved_count\":" << res.achieved_count
			<< ",\"owner_masks\":";
		PrintUInt32Array( out, res.owner_masks );
		out << ",\"reached_grant_block_end\":";
		PrintBool( out, res.reached_grant_block_end );
		out << "}\n";
		return;
	}

	// =========================================================================
	// 10. diplomacy.council_agenda_votes_and_terms.v1
	// =========================================================================
	if ( op == "council_agenda" ) {
		game::backend::council::CouncilAgendaInput req;
		req.caller = ReadInt( input, 1, 7 );
		req.governor = ReadInt( input, -1, 7 );
		req.proposal = ReadInt( input, -1, 10 );
		req.turn = ReadInt( input, 0, 10000 );
		req.interval = ReadInt( input, 0, 1000 );
		req.last_call = ReadInt( input, -100000, 10000 );
		req.last_proposal = ReadInt( input, -100000, 10000 );
		req.diplomatic_victory = ReadBool( input );
		req.game_done = ReadBool( input );
		req.override_gates = ReadBool( input );
		req.alien_mask = ReadUInt32( input );
		req.known_mask = ReadUInt32( input );
		for ( size_t i = 0; i < 7; ++i ) {
			req.populations[ i ] = ReadInt( input, 0, 10000 );
		}
		for ( size_t i = 0; i < 11; ++i ) {
			req.passes[ i ] = ReadInt( input, 0, 1000 );
		}
		for ( size_t i = 0; i < 11; ++i ) {
			req.prerequisites[ i ] = ReadInt( input, -2, 88 );
		}

		const auto res = game::backend::council::EvaluateCouncilAgenda( req );
		out << "{\"listed\":";
		PrintIntVec( out, res.listed );
		out << ",\"selection_result\":\"" << res.selection_result << "\"}\n";
		return;
	}

	if ( op == "council_vote" ) {
		game::backend::council::CouncilVoteInput req;
		req.caller = ReadInt( input, 1, 7 );
		req.governor = ReadInt( input, -1, 7 );
		req.proposal = ReadInt( input, 0, 10 );
		req.turn = ReadInt( input, 0, 10000 );
		req.fight = ReadInt( input, -10, 10 );
		for ( size_t i = 0; i < 4; ++i ) {
			req.priorities[ i ] = ReadInt( input, 0, 10 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.populations[ i ] = ReadInt( input, 0, 10000 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.coast[ i ] = ReadInt( input, 0, 10 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.commerce[ i ] = ReadInt( input, 0, 10000 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.commitments[ i ] = ReadInt( input, -10, 10 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.relations[ i ] = static_cast< game::backend::council::CouncilRelation >( ReadInt( input, 0, 5 ) );
		}
		req.weapon_tech_owners[ 0 ] = ReadUInt32( input );
		req.weapon_tech_owners[ 1 ] = ReadUInt32( input );

		const auto res = game::backend::council::EvaluateCouncilVotes( req );
		out << "{\"voters\":[";
		for ( size_t i = 0; i < 7; ++i ) {
			if ( i > 0 ) out << ',';
			out << "{\"ballot\":" << res.voters[ i ].ballot
				<< ",\"preference\":" << res.voters[ i ].preference
				<< ",\"slot\":" << res.voters[ i ].slot << '}';
		}
		out << "]}\n";
		return;
	}

	if ( op == "council_purchase" ) {
		game::backend::council::CouncilVotePurchaseInput req;
		req.caller = ReadInt( input, 1, 7 );
		req.seller = ReadInt( input, 1, 7 );
		req.governor = ReadInt( input, -1, 7 );
		req.proposal = ReadInt( input, 0, 10 );
		req.requested_vote = ReadInt( input, -3, 7 );
		req.turn = ReadInt( input, 0, 10000 );
		req.credits = ReadInt( input, 0, 1000000 );
		req.fear = ReadInt( input, -100, 100 );
		req.fight = ReadInt( input, -10, 10 );
		req.relation = static_cast< game::backend::council::CouncilRelation >( ReadInt( input, 0, 5 ) );
		for ( size_t i = 0; i < 4; ++i ) {
			req.finance[ i ] = ReadInt( input, -100000, 100000 );
		}
		for ( size_t i = 0; i < 7; ++i ) {
			req.populations[ i ] = ReadInt( input, 0, 10000 );
		}
		const int offer_count = ReadInt( input, 0, 16 );
		req.offer_weights.resize( static_cast< size_t >( offer_count ) );
		for ( int i = 0; i < offer_count; ++i ) {
			for ( size_t j = 0; j < 4; ++j ) {
				req.offer_weights[ static_cast< size_t >( i ) ][ j ] = ReadInt( input, 0, 100 );
			}
		}

		const auto res = game::backend::council::EvaluateCouncilVotePurchase( req );
		out << "{\"decision\":\"" << res.decision << "\",\"energy_quote\":";
		if ( res.energy_quote.has_value() ) {
			out << *res.energy_quote;
		}
		else {
			out << "null";
		}
		out << ",\"offered_techs\":";
		PrintIntVec( out, res.offered_techs );
		out << ",\"vote_requested_in_terms\":";
		if ( res.vote_requested_in_terms.has_value() ) {
			out << *res.vote_requested_in_terms;
		}
		else {
			out << "null";
		}
		out << "}\n";
		return;
	}

	throw std::invalid_argument( "Unknown candidate planet/diplomacy operation: " + op );
}

}// namespace

int main() {
	std::ios::sync_with_stdio( false );
	std::cin.tie( nullptr );

	std::string line;
	while ( std::getline( std::cin, line ) ) {
		if ( line.empty() ) {
			continue;
		}
		std::istringstream input( line );
		try {
			EvaluateLine( input, std::cout );
		}
		catch ( const std::exception& error ) {
			std::cerr << error.what() << '\n';
			return 1;
		}
	}
	return 0;
}
