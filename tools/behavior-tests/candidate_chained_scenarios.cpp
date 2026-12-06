#include "game/backend/rules/ChainedBaseLifecycleScenario.h"
#include "game/backend/rules/ChainedCombatScenario.h"
#include "game/backend/rules/ChainedDiplomacyScenario.h"
#include "game/backend/rules/ChainedEconomyScenario.h"

#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace rules = game::backend::rules;
namespace base = game::backend::base;
namespace combat = game::backend::combat;
namespace diplomacy = game::backend::diplomacy;

namespace {

int64_t ReadInt64( std::istringstream& input, const int64_t minimum, const int64_t maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid chained scenario integer input" );
	}
	return value;
}

int ReadInt( std::istringstream& input, const int minimum, const int maximum ) {
	return static_cast< int >( ReadInt64( input, minimum, maximum ) );
}

bool ReadBool( std::istringstream& input ) {
	return ReadInt( input, 0, 1 ) != 0;
}

uint32_t ReadUint32( std::istringstream& input ) {
	uint64_t value = 0;
	if ( !( input >> value ) || value > 0xFFFFFFFFull ) {
		throw std::invalid_argument( "Invalid chained scenario uint32 input" );
	}
	return static_cast< uint32_t >( value );
}

std::string ReadToken( std::istringstream& input ) {
	std::string token;
	if ( !( input >> token ) ) {
		throw std::invalid_argument( "Missing chained scenario token" );
	}
	return token;
}

combat::DefenderProfile ParseCombatProfile( const std::string& token ) {
	if ( token == "line" ) return combat::DefenderProfile::Line;
	if ( token == "rover" ) return combat::DefenderProfile::Rover;
	if ( token == "psi" ) return combat::DefenderProfile::Psi;
	if ( token == "garrison" ) return combat::DefenderProfile::Garrison;
	if ( token == "jammer" ) return combat::DefenderProfile::Jammer;
	if ( token == "fusion" ) return combat::DefenderProfile::Fusion;
	if ( token == "trance" ) return combat::DefenderProfile::Trance;
	if ( token == "scout" ) return combat::DefenderProfile::Scout;
	throw std::invalid_argument( "Unknown chained combat profile: " + token );
}

combat::DefenderSite ParseCombatSite( const std::string& token ) {
	if ( token == "land" ) return combat::DefenderSite::Land;
	if ( token == "bunker" ) return combat::DefenderSite::Bunker;
	if ( token == "land_base" ) return combat::DefenderSite::LandBase;
	throw std::invalid_argument( "Unknown chained combat site: " + token );
}

void WriteCombatRoster( std::ostream& out, const std::vector< rules::ChainedCombatVehicle >& roster ) {
	out << '[';
	for ( size_t i = 0; i < roster.size(); ++i ) {
		if ( i > 0 ) out << ',';
		const auto& v = roster[ i ];
		out << "{\"damage\":" << v.damage
			<< ",\"design\":" << v.design
			<< ",\"links\":[" << v.links[ 0 ] << ',' << v.links[ 1 ] << ']'
			<< ",\"morale\":" << v.morale
			<< ",\"movement_spent\":" << v.movement_spent
			<< ",\"owner\":" << v.owner
			<< ",\"state\":" << v.state
			<< ",\"xy\":[" << v.xy[ 0 ] << ',' << v.xy[ 1 ] << "]}";
	}
	out << ']';
}

void WriteCombatModifiers( std::ostream& out, const std::vector< combat::TacticalModifier >& mods ) {
	out << '[';
	for ( size_t i = 0; i < mods.size(); ++i ) {
		if ( i > 0 ) out << ',';
		out << "{\"label\":\"" << combat::TacticalModifierLabelName( mods[ i ].label )
			<< "\",\"percent\":" << mods[ i ].percent << '}';
	}
	out << ']';
}

template< size_t N >
void WriteIntArray( std::ostream& out, const std::array< int, N >& values ) {
	out << '[';
	for ( size_t i = 0; i < N; ++i ) {
		if ( i > 0 ) out << ',';
		out << values[ i ];
	}
	out << ']';
}

template< size_t N >
void WriteUint32Array( std::ostream& out, const std::array< uint32_t, N >& values ) {
	out << '[';
	for ( size_t i = 0; i < N; ++i ) {
		if ( i > 0 ) out << ',';
		out << values[ i ];
	}
	out << ']';
}

void WriteIntVector( std::ostream& out, const std::vector< int >& values ) {
	out << '[';
	for ( size_t i = 0; i < values.size(); ++i ) {
		if ( i > 0 ) out << ',';
		out << values[ i ];
	}
	out << ']';
}

void WriteStringVector( std::ostream& out, const std::vector< std::string >& values ) {
	out << '[';
	for ( size_t i = 0; i < values.size(); ++i ) {
		if ( i > 0 ) out << ',';
		out << '"' << values[ i ] << '"';
	}
	out << ']';
}

void WriteUint32Vector( std::ostream& out, const std::vector< uint32_t >& values ) {
	out << '[';
	for ( size_t i = 0; i < values.size(); ++i ) {
		if ( i > 0 ) out << ',';
		out << values[ i ];
	}
	out << ']';
}

void WriteMoodTriplet( std::ostream& out, const base::CitizenMood& mood ) {
	out << '[' << mood.talents << ',' << mood.drones << ',' << mood.superdrones << ']';
}

void WriteEnergyStep(
	std::ostream& out,
	const char* step_name,
	const base::BaseEnergyResult& e,
	const base::EnergyTriplet& t ) {
	out << "{\"consumption\":" << e.consumption
		<< ",\"economy\":" << t.economy
		<< ",\"inefficiency\":" << e.inefficiency
		<< ",\"intake\":" << e.intake
		<< ",\"labs\":" << t.labs
		<< ",\"psych\":" << t.psych
		<< ",\"step\":\"" << step_name << '"'
		<< ",\"surplus\":" << e.surplus << '}';
}

void EvaluateLine( std::istringstream& input, std::ostream& out ) {
	std::string op;
	if ( !( input >> op ) ) {
		throw std::invalid_argument( "Missing chained scenario operation" );
	}

	if ( op == "economy" ) {
		rules::ChainedEconomyInput req;
		for ( int& m : req.models ) {
			m = ReadInt( input, 0, 1 );
		}
		req.difficulty = ReadInt( input, 0, 5 );
		req.partial_payment_mode = ReadBool( input );
		req.partial_payment = ReadInt64( input, 0, 1000000 );
		req.facilities = static_cast< rules::EconomyFacilitySet >( ReadInt( input, 0, 2 ) );
		req.intake = ReadInt( input, 0, 12000 );
		req.psych_tenths = ReadInt( input, 0, 7 );
		const int unit_count = ReadInt( input, 0, 16 );
		std::vector< base::GarrisonUnitKind > units;
		units.reserve( static_cast< size_t >( unit_count ) );
		for ( int i = 0; i < unit_count; ++i ) {
			units.push_back( static_cast< base::GarrisonUnitKind >( ReadInt( input, 0, 3 ) ) );
		}
		req.units = units;

		const auto res = rules::RunChainedEconomyScenario( req );

		out << "{\"checkpoints\":[";
		// 1. switch_quote
		out << "{\"cost\":" << res.switch_cost
			<< ",\"step\":\"switch_quote\""
			<< ",\"treasury\":" << res.switch_quote_treasury << "},";
		// 2. switch_payment
		out << "{\"ledger\":" << res.switch_ledger
			<< ",\"pending_models\":";
		WriteIntArray( out, res.pending_models );
		out << ",\"step\":\"switch_payment\""
			<< ",\"treasury\":" << res.switch_payment_treasury << "},";
		// 3. policy_ratings
		out << "{\"current_models\":";
		WriteIntArray( out, res.current_models );
		out << ",\"ratings\":";
		WriteIntArray( out, res.pending_ratings );
		out << ",\"step\":\"policy_ratings\"},";
		// 4. hurry_quote
		out << "{\"cost\":" << res.hurry_cost
			<< ",\"minerals\":" << res.hurry_initial_minerals
			<< ",\"step\":\"hurry_quote\""
			<< ",\"target\":" << res.hurry_target_minerals
			<< ",\"treasury\":" << res.hurry_quote_treasury << "},";
		// 5. hurry_payment
		out << "{\"minerals\":" << res.hurry_final_minerals
			<< ",\"partial\":" << ( res.hurry_partial ? "true" : "false" )
			<< ",\"step\":\"hurry_payment\""
			<< ",\"treasury\":" << res.hurry_payment_treasury << "},";
		// 6, 7, 8. energy_split, energy_facilities, energy_final
		WriteEnergyStep( out, "energy_split", res.energy, res.energy.allocation );
		out << ',';
		WriteEnergyStep( out, "energy_facilities", res.energy, res.energy.with_facilities );
		out << ',';
		WriteEnergyStep( out, "energy_final", res.energy, res.energy.final_output );
		out << ',';
		// 9. support
		out << "{\"charged\":" << res.garrison_psych.charged_units
			<< ",\"eligible\":" << res.garrison_psych.support_eligible_units
			<< ",\"pacifism\":" << res.garrison_psych.pacifism_units
			<< ",\"step\":\"support\""
			<< ",\"unit_flags\":";
		WriteUint32Vector( out, res.garrison_psych.vehicle_state_flags );
		out << ",\"upkeep\":" << res.garrison_psych.upkeep_minerals << "},";
		// 10. radius_scan
		out << "{\"step\":\"radius_scan\""
			<< ",\"terraform_weight\":" << res.eco_damage.terraform_weight << "},";
		// 11. minerals
		out << "{\"consumption\":" << res.eco_damage.mineral_consumption
			<< ",\"eco_damage\":" << res.eco_damage.eco_damage
			<< ",\"final_surplus\":" << res.eco_damage.final_mineral_surplus
			<< ",\"inefficiency\":" << res.eco_damage.mineral_inefficiency
			<< ",\"intake\":" << res.eco_damage.mineral_intake
			<< ",\"step\":\"minerals\""
			<< ",\"surplus\":" << res.eco_damage.mineral_surplus << "},";
		// 12. psych
		out << "{\"final\":";
		WriteMoodTriplet( out, res.garrison_psych.final_mood );
		out << ",\"rows\":[";
		for ( size_t i = 0; i < res.garrison_psych.psych_rows.size(); ++i ) {
			if ( i > 0 ) out << ',';
			WriteMoodTriplet( out, res.garrison_psych.psych_rows[ i ] );
		}
		out << "],\"spending\":" << res.energy.final_output.psych
			<< ",\"step\":\"psych\"}";
		out << "]}\n";
		return;
	}

	if ( op == "combat" ) {
		rules::ChainedCombatInput req;
		req.attacker = ParseCombatProfile( ReadToken( input ) );
		req.defenders[ 0 ] = ParseCombatProfile( ReadToken( input ) );
		req.defenders[ 1 ] = ParseCombatProfile( ReadToken( input ) );
		req.site = ParseCombatSite( ReadToken( input ) );
		req.first_damage = ReadInt( input, 0, 19 );
		req.reverse = ReadBool( input );
		req.morale = ReadInt( input, 0, 6 );
		req.seed = ReadUint32( input );

		const auto res = rules::RunChainedCombatScenario( req );

		out << "{\"checkpoints\":[";
		// 1. selection
		out << "{\"roster\":";
		WriteCombatRoster( out, res.selection_roster );
		out << ",\"selected\":" << res.selected_slot
			<< ",\"step\":\"selection\""
			<< ",\"tile_items\":[" << res.selection_tile_items[ 0 ] << ',' << res.selection_tile_items[ 1 ] << ']'
			<< ",\"visited\":[";
		for ( size_t i = 0; i < res.visits.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& v = res.visits[ i ];
			out << "{\"leader\":" << v.leader
				<< ",\"score\":" << v.score
				<< ",\"slot\":" << v.slot
				<< ",\"strengths\":[" << v.strengths[ 0 ] << ',' << v.strengths[ 1 ] << "]}";
		}
		out << "]},";
		// 2. strength
		out << "{\"attacker_modifiers\":";
		WriteCombatModifiers( out, res.strength.attacker_modifiers );
		out << ",\"defender_modifiers\":";
		WriteCombatModifiers( out, res.strength.defender_modifiers );
		out << ",\"effective_morale\":[" << res.strength.morale[ 0 ] << ',' << res.strength.morale[ 1 ] << ']'
			<< ",\"raw\":[" << res.strength.strengths[ 0 ] << ',' << res.strength.strengths[ 1 ] << ']'
			<< ",\"step\":\"strength\"},";
		// 3. weights
		out << "{\"damage_weights\":[" << res.damage_weights[ 0 ] << ',' << res.damage_weights[ 1 ] << ']'
			<< ",\"hit_points\":[" << res.hit_points[ 0 ] << ',' << res.hit_points[ 1 ] << ']'
			<< ",\"step\":\"weights\"},";
		// 4. rounds
		out << "{\"casualty\":" << res.casualty_slot
			<< ",\"damage\":[";
		for ( size_t i = 0; i < res.round_damage.size(); ++i ) {
			if ( i > 0 ) out << ',';
			out << '[' << res.round_damage[ i ][ 0 ] << ',' << res.round_damage[ i ][ 1 ] << ']';
		}
		out << "],\"seed\":" << res.rounds_seed
			<< ",\"step\":\"rounds\"},";
		// 5. promotion
		out << "{\"roster\":";
		WriteCombatRoster( out, res.promotion_roster );
		out << ",\"seed\":" << res.promotion_seed
			<< ",\"step\":\"promotion\""
			<< ",\"survivor\":" << res.survivor_slot << "},";
		// 6. elimination
		out << "{\"combat_totals\":[" << res.combat_totals[ 0 ] << ',' << res.combat_totals[ 1 ] << ']'
			<< ",\"counters\":[" << res.elimination_counters[ 0 ] << ',' << res.elimination_counters[ 1 ]
			<< ',' << res.elimination_counters[ 2 ] << ']'
			<< ",\"roster\":";
		WriteCombatRoster( out, res.elimination_roster );
		out << ",\"step\":\"elimination\""
			<< ",\"tile_items\":[" << res.elimination_tile_items[ 0 ] << ',' << res.elimination_tile_items[ 1 ] << "]},";
		// 7. monolith
		out << "{\"roster\":";
		WriteCombatRoster( out, res.monolith_roster );
		out << ",\"seed\":" << res.monolith_seed
			<< ",\"slot\":" << res.monolith_slot
			<< ",\"step\":\"monolith\""
			<< ",\"tile_items\":[" << res.monolith_tile_items[ 0 ] << ',' << res.monolith_tile_items[ 1 ] << "]},";
		// 8. effective_morale_slot_0
		out << "{\"level\":" << res.effective_morale[ 0 ]
			<< ",\"slot\":0,\"step\":\"effective_morale_slot_0\"},";
		// 9. effective_morale_slot_1
		out << "{\"level\":" << res.effective_morale[ 1 ]
			<< ",\"slot\":1,\"step\":\"effective_morale_slot_1\"}";
		out << "]}\n";
		return;
	}

	if ( op == "diplomacy_council" ) {
		rules::ChainedDiplomacyInput req;
		const std::string treaty = ReadToken( input );
		if ( treaty == "remove_treaty" ) req.treaty = rules::DiplomacyTreatyAction::RemoveTreaty;
		else if ( treaty == "add_treaty" )
			req.treaty = rules::DiplomacyTreatyAction::AddTreaty;
		else if ( treaty == "add_pact" )
			req.treaty = rules::DiplomacyTreatyAction::AddPact;
		else
			throw std::invalid_argument( "Unknown chained diplomacy treaty action: " + treaty );

		const std::string event = ReadToken( input );
		if ( event == "ordinary" ) req.event = diplomacy::AtrocityEventKind::Ordinary;
		else if ( event == "major" )
			req.event = diplomacy::AtrocityEventKind::Major;
		else
			throw std::invalid_argument( "Unknown chained diplomacy atrocity event: " + event );

		req.prior_atrocities = ReadInt( input, 0, 100 );
		req.charter_repeals = ReadInt( input, 0, 10 );
		req.friction_delta = ReadInt( input, -100, 100 );
		req.proposal = ReadInt( input, 0, 9 );
		req.target_population = ReadInt( input, 1, 127 );
		req.probe_tech = ReadBool( input );

		const auto res = rules::RunChainedDiplomacyScenario( req );

		out << "{\"checkpoints\":[";
		// 1. opening_quote
		out << "{\"credits\":" << res.opening_quote_credits << ",\"step\":\"opening_quote\"},";
		// 2. treaty
		out << "{\"agenda\":";
		WriteUint32Array( out, res.treaty_agenda );
		out << ",\"ambience\":" << res.treaty_ambience
			<< ",\"combat\":";
		WriteIntArray( out, res.treaty_combat );
		out << ",\"spoke\":";
		WriteIntArray( out, res.treaty_spoke );
		out << ",\"status\":";
		WriteUint32Array( out, res.treaty_status );
		out << ",\"step\":\"treaty\"},";
		// 3. treaty_quote
		out << "{\"credits\":" << res.treaty_quote_credits << ",\"step\":\"treaty_quote\"},";
		// 4. atrocity
		out << "{\"agenda\":";
		WriteUint32Array( out, res.atrocity_agenda );
		out << ",\"agenda_to_actor\":";
		WriteUint32Array( out, res.agenda_to_actor );
		out << ",\"atrocities\":" << res.atrocities
			<< ",\"blemishes\":" << res.blemishes
			<< ",\"combat\":";
		WriteIntArray( out, res.atrocity_combat );
		out << ",\"major_atrocities\":" << res.major_atrocities
			<< ",\"notice_turns\":" << res.notice_turns
			<< ",\"notices\":";
		WriteStringVector( out, res.notices );
		out << ",\"sanctions\":" << res.sanctions
			<< ",\"spoke\":";
		WriteIntArray( out, res.atrocity_spoke );
		out << ",\"status\":";
		WriteUint32Array( out, res.atrocity_status );
		out << ",\"status_from_actor\":";
		WriteUint32Array( out, res.status_from_actor );
		out << ",\"status_to_actor\":";
		WriteUint32Array( out, res.status_to_actor );
		out << ",\"step\":\"atrocity\""
			<< ",\"victim_flags\":" << res.victim_flags << "},";
		// 5. friction
		out << "{\"cached\":" << res.friction_cached
			<< ",\"step\":\"friction\""
			<< ",\"stored\":" << res.friction_stored << "},";
		// 6. mood
		out << "{\"step\":\"mood\",\"value\":" << res.mood << "},";
		// 7. patience (owner 2)
		out << "{\"owner\":2,\"step\":\"patience\",\"value\":" << res.patience_victim << "},";
		// 8. patience (owner 1)
		out << "{\"owner\":1,\"step\":\"patience\",\"value\":" << res.patience_actor << "},";
		// 9-29. council queries for factions 1..7
		for ( const auto& entry : res.council ) {
			out << "{\"faction\":" << entry.faction
				<< ",\"step\":\"vote_weight\""
				<< ",\"votes\":" << entry.votes << "},"
				<< "{\"eligible\":" << entry.eligible
				<< ",\"faction\":" << entry.faction
				<< ",\"step\":\"election_eligibility\"},"
				<< "{\"faction\":" << entry.faction
				<< ",\"score\":" << entry.governor_score
				<< ",\"step\":\"governor_preference\"},";
		}
		// 30. proposal
		out << "{\"decision\":\"" << res.proposal_decision
			<< "\",\"listed\":";
		WriteIntVector( out, res.listed_proposals );
		out << ",\"step\":\"proposal\"},";
		// 31. probe_morale
		out << "{\"effective\":" << res.probe_effective_morale
			<< ",\"step\":\"probe_morale\""
			<< ",\"stored\":" << res.probe_stored_morale << "},";
		// 32. mind_control
		out << "{\"agenda\":";
		WriteUint32Array( out, res.final_agenda );
		out << ",\"combat\":";
		WriteIntArray( out, res.final_combat );
		out << ",\"credits\":" << res.final_quote_credits
			<< ",\"spoke\":";
		WriteIntArray( out, res.final_spoke );
		out << ",\"status\":";
		WriteUint32Array( out, res.final_status );
		out << ",\"step\":\"mind_control\"}";
		out << "]}\n";
		return;
	}

	if ( op == "base_lifecycle" ) {
		rules::ChainedBaseLifecycleInput req;
		const std::string bg = ReadToken( input );
		if ( bg == "arid" ) req.background = rules::LifecycleBackgroundKind::Arid;
		else if ( bg == "rainy" )
			req.background = rules::LifecycleBackgroundKind::Rainy;
		else
			throw std::invalid_argument( "Unknown chained base lifecycle background: " + bg );

		const std::string land = ReadToken( input );
		if ( land == "arid" ) req.land = rules::LifecycleEastLandKind::Arid;
		else if ( land == "farm" )
			req.land = rules::LifecycleEastLandKind::Farm;
		else if ( land == "forest" )
			req.land = rules::LifecycleEastLandKind::Forest;
		else if ( land == "borehole" )
			req.land = rules::LifecycleEastLandKind::Borehole;
		else
			throw std::invalid_argument( "Unknown chained base lifecycle land: " + land );

		req.population = ReadInt( input, 1, 127 );
		req.food_store = ReadInt( input, -1000, 10000 );
		req.saved_specialists = ReadInt( input, 0, req.population );
		req.psych_tenths = ReadInt( input, 0, 8 );
		req.social_talent = ReadInt( input, -8, 8 );
		req.seed = ReadUint32( input );
		req.orbitals = ReadInt( input, 0, 100 );
		req.aerospace_complex = ReadBool( input );
		req.stockpile = ReadBool( input );
		req.probe_capture = ReadBool( input );

		const auto res = rules::RunChainedBaseLifecycleScenario( req );

		out << "{\"checkpoints\":[";
		// 1-3. tile_nutrients, tile_minerals, tile_energy
		out << "{\"step\":\"tile_nutrients\",\"units\":" << res.east_tile_yields.nutrients << "},"
			<< "{\"step\":\"tile_minerals\",\"units\":" << res.east_tile_yields.minerals << "},"
			<< "{\"step\":\"tile_energy\",\"units\":" << res.east_tile_yields.energy << "},";
		// 4. satellites
		out << "{\"orbital_intake\":";
		WriteIntArray( out, res.orbital_intake );
		out << ",\"step\":\"satellites\"},";
		// 5. worked_land
		out << "{\"intake\":";
		WriteIntArray( out, res.worked_intake );
		out << ",\"jobs\":";
		WriteIntVector( out, res.worked_jobs );
		out << ",\"step\":\"worked_land\""
			<< ",\"terraforming_weight\":" << res.terraforming_weight
			<< ",\"worked_mask\":" << res.worked_mask << "},";
		// 6. nutrients
		out << "{\"consumption\":" << res.nutrient_consumption
			<< ",\"drones\":" << res.nutrient_drones
			<< ",\"food_store\":" << res.nutrient_food_store
			<< ",\"food_surplus\":" << res.nutrient_food_surplus
			<< ",\"population\":" << res.nutrient_population
			<< ",\"step\":\"nutrients\""
			<< ",\"talents\":" << res.nutrient_talents << "},";
		// 7. minerals
		out << "{\"eco_damage\":" << res.eco_damage
			<< ",\"step\":\"minerals\""
			<< ",\"surplus\":" << res.mineral_surplus << "},";
		// 8. specialists
		out << "{\"assigned_jobs\":";
		WriteIntVector( out, res.assigned_jobs );
		out << ",\"income\":";
		WriteIntArray( out, res.specialist_stage_income );
		out << ",\"step\":\"specialists\"},";
		// 9. stockpile_entry
		out << "{\"economy\":" << res.stockpile_entry_economy
			<< ",\"mineral_surplus\":" << res.stockpile_entry_mineral_surplus
			<< ",\"step\":\"stockpile_entry\"},";
		// 10. stockpile_exit
		out << "{\"economy\":" << res.stockpile_exit_economy
			<< ",\"mineral_surplus\":" << res.stockpile_exit_mineral_surplus
			<< ",\"step\":\"stockpile_exit\"},";
		// 11. psych
		out << "{\"drones\":" << res.psych_drones
			<< ",\"food_store\":" << res.psych_food_store
			<< ",\"food_surplus\":" << res.psych_food_surplus
			<< ",\"income\":";
		WriteIntArray( out, res.psych_income );
		out << ",\"population\":" << res.psych_population
			<< ",\"step\":\"psych\""
			<< ",\"talents\":" << res.psych_talents << "},";
		// 12. growth
		out << "{\"drones\":" << res.growth_drones
			<< ",\"events\":[";
		for ( size_t i = 0; i < res.growth_events.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& ev = res.growth_events[ i ];
			out << "{\"event\":\"" << ev.event
				<< "\",\"population\":" << ev.population
				<< ",\"storage\":" << ev.storage << '}';
		}
		out << "],\"food_store\":" << res.growth_food_store
			<< ",\"food_surplus\":" << res.growth_food_surplus
			<< ",\"population\":" << res.growth_population
			<< ",\"popups\":";
		WriteStringVector( out, res.growth_popups );
		out << ",\"step\":\"growth\""
			<< ",\"talents\":" << res.growth_talents
			<< ",\"threshold\":";
		if ( res.growth_threshold.has_value() ) {
			out << *res.growth_threshold;
		}
		else {
			out << "null";
		}
		out << "},";
		// 13. happiness
		out << "{\"drone_riot\":" << ( res.drone_riot ? "true" : "false" )
			<< ",\"drones\":" << res.happiness_drones
			<< ",\"food_store\":" << res.happiness_food_store
			<< ",\"food_surplus\":" << res.happiness_food_surplus
			<< ",\"golden_age\":" << ( res.golden_age ? "true" : "false" )
			<< ",\"population\":" << res.happiness_population
			<< ",\"popups\":";
		WriteStringVector( out, res.happiness_popups );
		out << ",\"riot_handler\":" << ( res.riot_handler ? "true" : "false" )
			<< ",\"step\":\"happiness\""
			<< ",\"talents\":" << res.happiness_talents << "},";
		// 14. plunder_quote
		out << "{\"captor_credits\":" << res.quote_captor_credits
			<< ",\"credits\":" << res.quote_credits
			<< ",\"defender_credits\":" << res.quote_defender_credits
			<< ",\"facilities\":";
		WriteIntVector( out, res.quote_facilities );
		out << ",\"owner\":" << res.quote_owner
			<< ",\"population\":" << res.quote_population
			<< ",\"position\":";
		WriteIntArray( out, res.quote_position );
		out << ",\"step\":\"plunder_quote\"},";
		// 15. captured
		out << "{\"captor_bases\":" << res.captured_captor_bases
			<< ",\"captor_credits\":" << res.captured_captor_credits
			<< ",\"defender_bases\":" << res.captured_defender_bases
			<< ",\"defender_credits\":" << res.captured_defender_credits
			<< ",\"facilities\":";
		WriteIntVector( out, res.captured_facilities );
		out << ",\"owner\":" << res.captured_owner
			<< ",\"population\":" << res.captured_population
			<< ",\"position\":";
		WriteIntArray( out, res.captured_position );
		out << ",\"step\":\"captured\"}";
		out << "]}\n";
		return;
	}

	throw std::invalid_argument( "Unknown chained scenario operation: " + op );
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
			std::string trailing;
			if ( input >> trailing ) {
				throw std::invalid_argument( "Unexpected trailing token" );
			}
		}
		catch ( const std::exception& error ) {
			std::cerr << "candidate_chained_scenarios error: " << error.what() << '\n';
			return 1;
		}
	}
	return 0;
}
