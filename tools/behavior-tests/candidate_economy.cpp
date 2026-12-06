#include "game/backend/base/EnergyAllocationRules.h"
#include "game/backend/base/GarrisonPsychRules.h"
#include "game/backend/base/HurryCostRules.h"
#include "game/backend/ecology/EcoDamageRules.h"
#include "game/backend/faction/SocialEngineeringRules.h"

#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

int64_t ReadInt64( std::istringstream& input, const int64_t minimum, const int64_t maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid candidate economy input integer" );
	}
	return value;
}

int ReadInt( std::istringstream& input, const int minimum, const int maximum ) {
	return static_cast< int >( ReadInt64( input, minimum, maximum ) );
}

bool ReadBool( std::istringstream& input ) {
	return ReadInt( input, 0, 1 ) != 0;
}

void PrintSocialRatingsJson( std::ostream& out, const game::backend::faction::SocialRatings& ratings ) {
	static constexpr std::array< const char*, game::backend::faction::kSocialFactorCount > kNames = {
		"economy",
		"effic",
		"support",
		"talent",
		"morale",
		"police",
		"growth",
		"planet",
		"probe",
		"industry",
		"research",
	};
	out << '{';
	for ( int index = 0; index < game::backend::faction::kSocialFactorCount; ++index ) {
		if ( index > 0 ) {
			out << ',';
		}
		out << '"' << kNames[ index ] << "\":" << ratings[ index ];
	}
	out << '}';
}

void PrintEnergyTripletJson( std::ostream& out, const game::backend::base::EnergyTriplet& triplet ) {
	out << "{\"economy\":" << triplet.economy
		<< ",\"labs\":" << triplet.labs
		<< ",\"psych\":" << triplet.psych << '}';
}

void PrintCitizenMoodJson( std::ostream& out, const game::backend::base::CitizenMood& mood ) {
	out << "{\"drones\":" << mood.drones
		<< ",\"superdrones\":" << mood.superdrones
		<< ",\"talents\":" << mood.talents << '}';
}

void EvaluateLine( std::istringstream& input, std::ostream& out ) {
	std::string operation;
	if ( !( input >> operation ) ) {
		throw std::invalid_argument( "Missing candidate economy operation" );
	}

	if ( operation == "base_hurry" ) {
		game::backend::base::HurryQuoteInput req;
		req.item = ReadInt( input, -133, 511 );
		req.cost_rows = ReadInt( input, 1, 32 );
		req.minerals = ReadInt( input, 0, 1024 );
		req.industry = ReadInt( input, -8, 8 );
		req.map_size_level = ReadInt( input, 0, 4 );
		req.faction_id = ReadInt( input, 1, 7 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.early_threshold = ReadInt( input, 0, 40 );
		req.faction_hurry_percent = ReadInt( input, 10, 300 );
		req.voice_built = ReadBool( input );
		req.credits = ReadInt64( input, 0, 1000000 );
		const int payment_mode = ReadInt( input, 0, 2 );
		req.payment_kind = static_cast< game::backend::base::HurryPaymentKind >( payment_mode );
		req.partial_payment = ReadInt64( input, 0, 1000000 );

		const auto res = game::backend::base::EvaluateBaseHurry( req );
		out << "{\"accumulated_minerals\":" << res.accumulated_minerals
			<< ",\"energy_credits\":" << res.energy_credits
			<< ",\"full_cost_energy\":" << res.full_cost_energy
			<< ",\"partial_hurry_flag\":" << ( res.partial_hurry_flag ? "true" : "false" )
			<< ",\"target_minerals\":" << res.target_minerals << "}\n";
		return;
	}

	if ( operation == "stock_social" ) {
		game::backend::faction::StockSocialInput req;
		req.faction = static_cast< game::backend::faction::StockFactionId >(
			ReadInt( input, 0, game::backend::faction::kStockFactionCount - 1 ) );
		for ( int& value : req.current ) {
			value = ReadInt( input, 0, 3 );
		}
		for ( int& value : req.proposed ) {
			value = ReadInt( input, 0, 3 );
		}
		req.human = ReadBool( input );
		req.difficulty = ReadInt( input, 0, 5 );

		const auto res = game::backend::faction::EvaluateStockSocial( req );
		out << "{\"innate_ratings\":";
		PrintSocialRatingsJson( out, res.innate_ratings );
		out << ",\"ratings\":";
		PrintSocialRatingsJson( out, res.ratings );
		out << ",\"upheaval_credits\":" << res.upheaval_credits << "}\n";
		return;
	}

	if ( operation == "base_energy" ) {
		game::backend::base::BaseEnergyInput req;
		req.map_width = ReadInt( input, 16, 256 );
		if ( req.map_width % 2 != 0 ) {
			throw std::invalid_argument( "Map width must be even" );
		}
		req.flat = ReadBool( input );
		req.base_x = ReadInt( input, 0, req.map_width - 1 );
		req.base_y = ReadInt( input, 0, 127 );
		if ( req.base_x % 2 != req.base_y % 2 ) {
			throw std::invalid_argument( "Base coordinates must have matching parity" );
		}
		req.has_hq = ReadBool( input );
		req.hq_x = ReadInt( input, 0, req.map_width - 1 );
		req.hq_y = ReadInt( input, 0, 127 );
		if ( req.has_hq && req.hq_x % 2 != req.hq_y % 2 ) {
			throw std::invalid_argument( "HQ coordinates must have matching parity" );
		}
		req.faction_id = ReadInt( input, 1, 7 );
		req.efficiency = ReadInt( input, -6, 8 );
		req.intake = ReadInt( input, 0, 12000 );
		req.convoy_in = ReadInt( input, 0, 128 );
		req.convoy_out = ReadInt( input, 0, 128 );
		req.psych_tenths = ReadInt( input, 0, 10 );
		req.labs_tenths = ReadInt( input, 0, 10 );
		if ( req.psych_tenths + req.labs_tenths > 10 ) {
			throw std::invalid_argument( "Slider allocations exceed 10 tenths" );
		}
		const uint32_t fac_mask = static_cast< uint32_t >( ReadInt( input, 0, ( 1 << 11 ) - 1 ) );
		req.facilities.childrens_creche = ( fac_mask & ( 1u << 0 ) ) != 0;
		req.facilities.energy_bank = ( fac_mask & ( 1u << 1 ) ) != 0;
		req.facilities.network_node = ( fac_mask & ( 1u << 2 ) ) != 0;
		req.facilities.biology_lab = ( fac_mask & ( 1u << 3 ) ) != 0;
		req.facilities.hologram_theatre = ( fac_mask & ( 1u << 4 ) ) != 0;
		req.facilities.tree_farm = ( fac_mask & ( 1u << 5 ) ) != 0;
		req.facilities.hybrid_forest = ( fac_mask & ( 1u << 6 ) ) != 0;
		req.facilities.fusion_lab = ( fac_mask & ( 1u << 7 ) ) != 0;
		req.facilities.quantum_lab = ( fac_mask & ( 1u << 8 ) ) != 0;
		req.facilities.research_hospital = ( fac_mask & ( 1u << 9 ) ) != 0;
		req.facilities.nanohospital = ( fac_mask & ( 1u << 10 ) ) != 0;

		const auto res = game::backend::base::EvaluateBaseEnergyAllocation( req );
		out << "{\"allocation\":";
		PrintEnergyTripletJson( out, res.allocation );
		out << ",\"consumption\":" << res.consumption
			<< ",\"final\":";
		PrintEnergyTripletJson( out, res.final_output );
		out << ",\"inefficiency\":" << res.inefficiency
			<< ",\"intake\":" << res.intake
			<< ",\"surplus\":" << res.surplus
			<< ",\"with_facilities\":";
		PrintEnergyTripletJson( out, res.with_facilities );
		out << "}\n";
		return;
	}

	if ( operation == "base_eco_damage" ) {
		game::backend::ecology::BaseEcoDamageInput req;
		req.minerals = ReadInt( input, 0, 200 );
		req.clean_mineral_modifier = ReadInt( input, 0, 64 );
		req.planet = ReadInt( input, -6, 6 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.native_life = ReadInt( input, 0, 2 );
		req.tech_ranking = ReadInt( input, 0, 180 );
		req.transcendent_techs = ReadInt( input, 0, 89 );
		if ( req.transcendent_techs > req.tech_ranking ) {
			throw std::invalid_argument( "transcendent_techs exceeds tech_ranking" );
		}
		req.convoy_in = ReadInt( input, 0, 16 );
		req.convoy_out = ReadInt( input, 0, 16 );
		req.unit_upkeep = ReadInt( input, 0, 32 );
		const uint32_t fac_mask = static_cast< uint32_t >( ReadInt( input, 0, ( 1 << 8 ) - 1 ) );
		req.facilities.tree_farm = ( fac_mask & ( 1u << 0 ) ) != 0;
		req.facilities.hybrid_forest = ( fac_mask & ( 1u << 1 ) ) != 0;
		req.facilities.robotic_assembly_plant = ( fac_mask & ( 1u << 2 ) ) != 0;
		req.facilities.nanoreplicator = ( fac_mask & ( 1u << 3 ) ) != 0;
		req.facilities.quantum_converter = ( fac_mask & ( 1u << 4 ) ) != 0;
		req.facilities.genejack_factory = ( fac_mask & ( 1u << 5 ) ) != 0;
		req.facilities.centauri_preserve = ( fac_mask & ( 1u << 6 ) ) != 0;
		req.facilities.temple_of_planet = ( fac_mask & ( 1u << 7 ) ) != 0;

		const int tile_count = ReadInt( input, 0, 21 );
		std::vector< game::backend::ecology::EcoTile > tiles;
		tiles.reserve( static_cast< size_t >( tile_count ) );
		std::array< bool, 21 > seen_slots = {};
		for ( int i = 0; i < tile_count; ++i ) {
			game::backend::ecology::EcoTile tile;
			tile.slot = ReadInt( input, 0, 20 );
			if ( seen_slots[ tile.slot ] ) {
				throw std::invalid_argument( "Duplicate ecology tile slot" );
			}
			seen_slots[ tile.slot ] = true;
			tile.worked = ReadBool( input );
			tile.items = static_cast< uint32_t >( ReadInt( input, 0, ( 1 << 10 ) - 1 ) );
			tiles.push_back( tile );
		}
		req.tiles = tiles;

		const auto res = game::backend::ecology::EvaluateBaseEcoDamage( req );
		out << "{\"eco_damage\":" << res.eco_damage
			<< ",\"final_mineral_surplus\":" << res.final_mineral_surplus
			<< ",\"mineral_consumption\":" << res.mineral_consumption
			<< ",\"mineral_inefficiency\":" << res.mineral_inefficiency
			<< ",\"mineral_intake\":" << res.mineral_intake
			<< ",\"mineral_surplus\":" << res.mineral_surplus
			<< ",\"terraform_weight\":" << res.terraform_weight << "}\n";
		return;
	}

	if ( operation == "garrison_psych" ) {
		game::backend::base::GarrisonPsychInput req;
		req.population = ReadInt( input, 1, 16 );
		req.support = ReadInt( input, -6, 6 );
		req.police = ReadInt( input, -6, 6 );
		req.talent = ReadInt( input, -4, 4 );
		req.difficulty = ReadInt( input, 0, 5 );
		req.psych = ReadInt( input, 0, 80 );
		req.faction_base_count = ReadInt( input, 1, 96 );
		const uint32_t fac_mask = static_cast< uint32_t >( ReadInt( input, 0, ( 1 << 6 ) - 1 ) );
		req.facilities.recreation_commons = ( fac_mask & ( 1u << 0 ) ) != 0;
		req.facilities.hologram_theatre = ( fac_mask & ( 1u << 1 ) ) != 0;
		req.facilities.paradise_garden = ( fac_mask & ( 1u << 2 ) ) != 0;
		req.facilities.research_hospital = ( fac_mask & ( 1u << 3 ) ) != 0;
		req.facilities.punishment_sphere = ( fac_mask & ( 1u << 4 ) ) != 0;
		req.facilities.brood_pit = ( fac_mask & ( 1u << 5 ) ) != 0;

		const int unit_count = ReadInt( input, 0, 16 );
		std::vector< game::backend::base::GarrisonUnitKind > units;
		units.reserve( static_cast< size_t >( unit_count ) );
		for ( int i = 0; i < unit_count; ++i ) {
			units.push_back( static_cast< game::backend::base::GarrisonUnitKind >( ReadInt( input, 0, 3 ) ) );
		}
		req.units = units;

		const auto res = game::backend::base::EvaluateGarrisonSupportAndPsych( req );
		out << "{\"charged_units\":" << res.charged_units
			<< ",\"final\":";
		PrintCitizenMoodJson( out, res.final_mood );
		out << ",\"pacifism_units\":" << res.pacifism_units
			<< ",\"psych_rows\":[";
		for ( size_t i = 0; i < res.psych_rows.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			PrintCitizenMoodJson( out, res.psych_rows[ i ] );
		}
		out << "],\"support_eligible_units\":" << res.support_eligible_units
			<< ",\"upkeep_minerals\":" << res.upkeep_minerals
			<< ",\"vehicle_state_flags\":[";
		for ( size_t i = 0; i < res.vehicle_state_flags.size(); ++i ) {
			if ( i > 0 ) {
				out << ',';
			}
			out << res.vehicle_state_flags[ i ];
		}
		out << "]}\n";
		return;
	}

	throw std::invalid_argument( "Unknown candidate economy operation" );
}

}// namespace

int main() {
	try {
		std::string line;
		while ( std::getline( std::cin, line ) ) {
			std::istringstream input( line );
			EvaluateLine( input, std::cout );
			std::string extra;
			if ( input >> extra ) {
				throw std::invalid_argument( "Trailing candidate economy input" );
			}
		}
		if ( !std::cin.eof() ) {
			throw std::invalid_argument( "Cannot read candidate economy input" );
		}
	}
	catch ( const std::exception& error ) {
		std::cerr << error.what() << '\n';
		return 1;
	}
	return 0;
}
