#include "game/backend/map/MapClimateElevationRules.h"
#include "game/backend/map/SeededBonusPodRules.h"
#include "game/backend/rules/FactionActionScoreRules.h"
#include "game/backend/technology/TechAiValuationRules.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace map_rules = game::backend::map;
namespace faction_rules = game::backend::rules;
namespace tech_rules = game::backend::technology;

namespace {

int ReadInt( std::istringstream& input, const int64_t minimum, const int64_t maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid candidate input integer" );
	}
	return static_cast< int >( value );
}

uint32_t ReadU32( std::istringstream& input, const uint64_t maximum = 0xFFFFFFFFull ) {
	uint64_t value = 0;
	if ( !( input >> value ) || value > maximum ) {
		throw std::invalid_argument( "Invalid candidate input uint32" );
	}
	return static_cast< uint32_t >( value );
}

bool ReadBool( std::istringstream& input ) {
	return ReadInt( input, 0, 1 ) != 0;
}

void WriteJsonString( std::ostringstream& out, const std::string& text ) {
	out << '"';
	for ( const char ch : text ) {
		if ( ch == '"' || ch == '\\' ) {
			out << '\\';
		}
		out << ch;
	}
	out << '"';
}

void WriteClimateState( std::ostringstream& out, const map_rules::TileClimateState& s ) {
	out << "{\"climate\":" << static_cast< unsigned >( s.climate )
		<< ",\"draw_state\":" << s.draw_state
		<< ",\"landmarks\":" << s.landmarks
		<< ",\"region\":" << static_cast< unsigned >( s.region )
		<< ",\"rocky_flags\":" << static_cast< unsigned >( s.rocky_flags )
		<< '}';
}

std::string Evaluate( std::istringstream& input ) {
	std::string op;
	if ( !( input >> op ) ) {
		throw std::invalid_argument( "Missing candidate operation" );
	}
	std::ostringstream out;

	if ( op == "probe_success" ) {
		faction_rules::ProbeSuccessInput req;
		req.target_faction = ReadInt( input, 1, 7 );
		req.morale = ReadInt( input, 0, 6 );
		req.difficulty = ReadInt( input, -1, 10 );
		req.probe_rating = ReadInt( input, -16, 16 );
		req.base = static_cast< faction_rules::ProbeTargetBaseKind >( ReadInt( input, 0, 2 ) );
		req.enhanced = ReadBool( input );
		req.hunter_seeker = ReadBool( input );
		const auto res = faction_rules::EvaluateProbeSuccess( req );
		out << "{\"dialog_odds\":";
		WriteJsonString( out, res.dialog_odds );
		out << ",\"parse_gender\":" << res.parse_gender
			<< ",\"parse_plural\":" << res.parse_plural
			<< ",\"returned\":" << res.returned << '}';
		return out.str();
	}

	if ( op == "base_mind_control_cost" ) {
		faction_rules::WorldBaseMindControlInput req;
		req.population = ReadInt( input, 1, 127 );
		req.energy = ReadInt( input, 0, 1000000 );
		req.prior_control = ReadInt( input, 0, 1000000 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.human_attacker = ReadBool( input );
		req.hq = static_cast< faction_rules::MindControlHqLocation >( ReadInt( input, 0, 4 ) );
		req.garrison = static_cast< faction_rules::MindControlGarrisonKind >( ReadInt( input, 0, 3 ) );
		req.has_creche = ReadBool( input );
		req.has_genejack = ReadBool( input );
		req.has_punishment = ReadBool( input );
		req.stapled = ReadBool( input );
		req.former_owner = ReadBool( input );
		req.state = static_cast< faction_rules::MindControlBaseState >( ReadInt( input, 0, 2 ) );
		req.pact = ReadBool( input );
		req.grievance = static_cast< faction_rules::MindControlGrievance >( ReadInt( input, 0, 2 ) );
		const int quote = faction_rules::EvaluateWorldBaseMindControlCost( req );
		out << "{\"energy_quote\":" << quote << '}';
		return out.str();
	}

	if ( op == "world_council_votes" ) {
		faction_rules::WorldCouncilVotesInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.expansion = ReadBool( input );
		req.alien = ReadBool( input );
		req.vote_bonus = ReadInt( input, -1, 16 );
		const int base_count = ReadInt( input, 0, 64 );
		req.bases.reserve( static_cast< size_t >( base_count ) );
		for ( int i = 0; i < base_count; ++i ) {
			const int owner = ReadInt( input, 1, 7 );
			const int population = ReadInt( input, 1, 127 );
			req.bases.push_back( { owner, population } );
		}
		req.guild_base = ReadInt( input, -1, base_count - 1 );
		req.immortality_base = ReadInt( input, -1, base_count - 1 );
		const int votes = faction_rules::EvaluateWorldCouncilVotes( req );
		out << "{\"votes\":" << votes << '}';
		return out.str();
	}

	if ( op == "endgame_rating" ) {
		faction_rules::EndgameRatingInput req;
		req.faction_id = ReadInt( input, 1, 7 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.intense_rivalry = ReadBool( input );
		req.score_points = ReadInt( input, 0, 10000000 );
		const int pct = faction_rules::EvaluateEndgameRatingPercent( req );
		out << "{\"rating_percent\":" << pct << '}';
		return out.str();
	}

	if ( op == "scenario_objective_count" ) {
		faction_rules::ScenarioObjectiveCountInput req;
		req.faction_id = ReadInt( input, 1, 7 );
		req.alive = ReadBool( input );
		req.energy_credits = ReadInt( input, 0, 10000000 );
		req.all_bases = ReadBool( input );
		req.count_population = ReadBool( input );
		req.count_credits = ReadBool( input );
		const int base_count = ReadInt( input, 0, 64 );
		std::vector< faction_rules::ScenarioObjectiveBase > bases;
		bases.reserve( static_cast< size_t >( base_count ) );
		for ( int i = 0; i < base_count; ++i ) {
			faction_rules::ScenarioObjectiveBase b;
			b.owner = ReadInt( input, 0, 7 );
			b.population = ReadInt( input, 1, 127 );
			b.objective = ReadBool( input );
			bases.push_back( b );
		}
		const int veh_count = ReadInt( input, 0, 64 );
		std::vector< faction_rules::ScenarioObjectiveVehicle > vehicles;
		vehicles.reserve( static_cast< size_t >( veh_count ) );
		for ( int i = 0; i < veh_count; ++i ) {
			faction_rules::ScenarioObjectiveVehicle v;
			v.owner = ReadInt( input, 0, 7 );
			v.objective = ReadBool( input );
			vehicles.push_back( v );
		}
		const int count = faction_rules::EvaluateScenarioObjectiveCount( req, bases, vehicles );
		out << "{\"objective_count\":" << count << '}';
		return out.str();
	}

	if ( op == "tech_value" ) {
		tech_rules::TechValuationInput req;
		req.faction = ReadInt( input, 1, 7 );
		req.tech = ReadInt( input, 0, 88 );
		for ( size_t i = 0; i < 4; ++i ) {
			req.weights[ i ] = ReadInt( input, 0, 255 );
		}
		for ( size_t i = 0; i < 4; ++i ) {
			req.priorities[ i ] = ReadInt( input, 0, 1 );
		}
		req.human = ReadBool( input );
		req.blind = ReadBool( input );
		req.owners = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.vendettas = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.tech_flags = ReadU32( input );
		req.turn = ReadInt( input, 0, 100000 );
		req.regional_bases = ReadInt( input, 0, 512 );
		req.psi_rule = ReadInt( input, -1000, 1000 );
		req.population_rule = ReadInt( input, -100, 100 );
		const auto res = tech_rules::EvaluateTechValuation( req );
		out << "{\"components\":[" << res.components[ 0 ] << ',' << res.components[ 1 ]
			<< ',' << res.components[ 2 ] << ',' << res.components[ 3 ]
			<< "],\"research_value\":" << res.research_value
			<< ",\"trade_value\":" << res.trade_value << '}';
		return out.str();
	}

	if ( op == "tech_select" ) {
		tech_rules::TechSelectionInput req;
		req.human = ReadBool( input );
		req.faction = ReadInt( input, 1, 7 );
		req.blind = ReadBool( input );
		req.expansion = ReadBool( input );
		for ( size_t i = 0; i < 4; ++i ) {
			req.priorities[ i ] = ReadInt( input, 0, 1 );
		}
		req.former_tech = ReadInt( input, -2, 88 );
		req.seed = ReadU32( input );
		const int choice_count = ReadInt( input, 0, 89 );
		std::vector< tech_rules::TechChoiceEntry > choices;
		choices.reserve( static_cast< size_t >( choice_count ) );
		for ( int i = 0; i < choice_count; ++i ) {
			tech_rules::TechChoiceEntry ch;
			ch.id = ReadInt( input, 0, 88 );
			ch.owned = ReadBool( input );
			for ( size_t j = 0; j < 4; ++j ) {
				ch.weights[ j ] = ReadInt( input, 0, 255 );
			}
			choices.push_back( ch );
		}
		const auto res = tech_rules::SelectResearchTech( req, choices );
		out << "{\"final_seed\":" << res.final_seed
			<< ",\"selected\":" << res.selected << '}';
		return out.str();
	}

	if ( op == "tile_elevation" ) {
		map_rules::TileElevationInput req;
		req.x = ReadInt( input, 0, 255 );
		req.y = ReadInt( input, 0, 255 );
		req.climate = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.contour = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.sea_level = ReadInt( input, -255, 255 );
		const auto res = map_rules::EvaluateTileElevation( req );
		out << "{\"altitude\":" << res.altitude
			<< ",\"contour\":" << res.contour
			<< ",\"elevation_m\":" << res.elevation_m
			<< ",\"ocean\":" << res.ocean << '}';
		return out.str();
	}

	if ( op == "tile_climate_edit" ) {
		map_rules::TileClimateEditInput req;
		req.x = ReadInt( input, 0, 255 );
		req.y = ReadInt( input, 0, 255 );
		req.initial.climate = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.initial.rocky_flags = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.initial.region = static_cast< uint8_t >( ReadU32( input, 255u ) );
		req.initial.landmarks = ReadU32( input );
		req.initial.draw_state = ReadU32( input );
		req.rain_to = static_cast< uint8_t >( ReadU32( input, 3u ) );
		req.rock_to = static_cast< uint8_t >( ReadU32( input, 3u ) );
		req.region_to = static_cast< uint8_t >( ReadU32( input, 255u ) );
		const auto res = map_rules::EvaluateTileClimateEditSequence( req );
		out << "{\"climate_set\":";
		WriteClimateState( out, res.after_climate_set );
		out << ",\"region_at\":" << res.region_at << ",\"region_set\":";
		WriteClimateState( out, res.after_region_set );
		out << ",\"rocky_set\":";
		WriteClimateState( out, res.after_rocky_set );
		out << '}';
		return out.str();
	}

	if ( op == "seeded_bonus_pod" ) {
		map_rules::SeededBonusPodInput req;
		req.x = ReadInt( input, 0, 255 );
		req.y = ReadInt( input, 0, 255 );
		req.altitude = ReadInt( input, 0, 7 );
		req.items = ReadU32( input );
		req.map_seed = ReadU32( input );
		req.no_scattering = ReadBool( input );
		const auto res = map_rules::EvaluateSeededBonusAndPod( req );
		out << "{\"bonus_type\":" << res.bonus_type
			<< ",\"pod_code\":" << res.pod_code << '}';
		return out.str();
	}

	throw std::invalid_argument( "Unsupported candidate operation: " + op );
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
		const std::string output = Evaluate( input );
		std::string trailing;
		if ( input >> trailing ) {
			std::cerr << "Unexpected trailing token: " << trailing << '\n';
			return 1;
		}
		std::cout << output << '\n';
	}
	return 0;
}
