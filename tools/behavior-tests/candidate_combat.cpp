#include "game/backend/combat/ArtilleryRules.h"
#include "game/backend/combat/BaseMoraleRules.h"
#include "game/backend/combat/InterceptorRules.h"
#include "game/backend/combat/StrategicPsiRules.h"
#include "game/backend/combat/TerrainDefenseRules.h"

#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

namespace combat = game::backend::combat;

namespace {

int ReadInt( std::istringstream& input, const int minimum, const int maximum ) {
	int64_t value = 0;
	if ( !( input >> value ) || value < minimum || value > maximum ) {
		throw std::invalid_argument( "Invalid integer input" );
	}
	return static_cast< int >( value );
}

uint32_t ReadUint32( std::istringstream& input, const uint32_t allowed_mask ) {
	uint64_t value = 0;
	if ( !( input >> value ) || value > 0xFFFFFFFFull || ( static_cast< uint32_t >( value ) & ~allowed_mask ) != 0 ) {
		throw std::invalid_argument( "Invalid bitmask input" );
	}
	return static_cast< uint32_t >( value );
}

std::string ReadToken( std::istringstream& input ) {
	std::string token;
	if ( !( input >> token ) ) {
		throw std::invalid_argument( "Missing token input" );
	}
	return token;
}

combat::CombatTriad ParseTriad( const std::string& token ) {
	if ( token == "land" ) return combat::CombatTriad::Land;
	if ( token == "sea" ) return combat::CombatTriad::Sea;
	if ( token == "air" ) return combat::CombatTriad::Air;
	throw std::invalid_argument( "Unknown triad: " + token );
}

const char* TerrainLabelName( const combat::TerrainLabel label ) {
	switch ( label ) {
		case combat::TerrainLabel::Unchanged:
			return "unchanged";
		case combat::TerrainLabel::Rocky:
			return "rocky";
		case combat::TerrainLabel::Forest:
			return "forest";
		case combat::TerrainLabel::Fungus:
			return "fungus";
	}
	throw std::logic_error( "Invalid TerrainLabel" );
}

const char* ArtilleryModifierName( const combat::ArtilleryModifierLabel label ) {
	switch ( label ) {
		case combat::ArtilleryModifierLabel::Altitude:
			return "altitude";
		case combat::ArtilleryModifierLabel::LandGuns:
			return "land_guns";
		case combat::ArtilleryModifierLabel::Bunker:
			return "bunker";
		case combat::ArtilleryModifierLabel::OpenGround:
			return "open_ground";
		case combat::ArtilleryModifierLabel::Sensor:
			return "sensor";
	}
	throw std::logic_error( "Invalid ArtilleryModifierLabel" );
}

combat::TerrainUnitProfile ParseTerrainUnitProfile( const std::string& token, const int default_faction ) {
	if ( token == "infantry" ) {
		return combat::TerrainUnitProfile{ combat::CombatTriad::Land, false, default_faction };
	}
	if ( token == "foil" ) {
		return combat::TerrainUnitProfile{ combat::CombatTriad::Sea, false, default_faction };
	}
	if ( token == "aircraft" ) {
		return combat::TerrainUnitProfile{ combat::CombatTriad::Air, false, default_faction };
	}
	if ( token == "custom_psi" ) {
		return combat::TerrainUnitProfile{ combat::CombatTriad::Land, false, default_faction };
	}
	if ( token == "mind_worms" ) {
		return combat::TerrainUnitProfile{ combat::CombatTriad::Land, true, default_faction };
	}
	if ( token == "wild_worms" ) {
		return combat::TerrainUnitProfile{ combat::CombatTriad::Land, true, 0 };
	}
	throw std::invalid_argument( "Unknown terrain unit profile: " + token );
}

void WriteModifiersJson( std::ostringstream& out, const std::vector< combat::ArtilleryModifier >& modifiers ) {
	out << '[';
	for ( size_t i = 0; i < modifiers.size(); ++i ) {
		if ( i > 0 ) out << ',';
		out << "{\"label\":\"" << ArtilleryModifierName( modifiers[ i ].label )
			<< "\",\"percent\":" << modifiers[ i ].percent << '}';
	}
	out << ']';
}

std::string EvaluateLine( std::istringstream& input ) {
	const auto algorithm = ReadToken( input );
	std::ostringstream out;

	if ( algorithm == "strategic_psi" ) {
		combat::StrategicPsiInput req{};
		req.faction = ReadInt( input, 1, 7 );
		req.faction_psi_percent = ReadInt( input, -100, 100 );
		req.enemy_best_weapon = ReadInt( input, 0, 99 );
		req.enemy_best_armor = ReadInt( input, 0, 99 );
		req.land_psi_offense = ReadInt( input, 1, 8 );
		req.land_psi_defense = ReadInt( input, 1, 8 );
		const int dream = ReadInt( input, -1, 7 );
		const int neural = ReadInt( input, -1, 7 );
		if ( dream != -1 ) req.dream_twister_owner = dream;
		if ( neural != -1 ) req.neural_amplifier_owner = neural;

		const auto res = combat::EvaluateStrategicPsi( req );
		out << "{\"armor_score\":" << res.armor_score
			<< ",\"weapon_score\":" << res.weapon_score << '}';
		return out.str();
	}

	if ( algorithm == "terrain_defense" ) {
		combat::TerrainDefenseInput req{};
		req.altitude = ReadInt( input, 0, 7 );
		req.rockiness = ReadInt( input, 0, 2 );
		const auto surface = ReadToken( input );
		if ( surface == "clear" ) req.surface = combat::TerrainSurface::Clear;
		else if ( surface == "forest" )
			req.surface = combat::TerrainSurface::Forest;
		else if ( surface == "fungus" )
			req.surface = combat::TerrainSurface::Fungus;
		else
			throw std::invalid_argument( "Unknown terrain surface: " + surface );

		const auto feature = ReadToken( input );
		if ( feature == "none" ) req.feature = combat::TerrainFeature::None;
		else if ( feature == "base" )
			req.feature = combat::TerrainFeature::Base;
		else if ( feature == "river" )
			req.feature = combat::TerrainFeature::River;
		else if ( feature == "bunker" )
			req.feature = combat::TerrainFeature::Bunker;
		else if ( feature == "sensor" )
			req.feature = combat::TerrainFeature::Sensor;
		else
			throw std::invalid_argument( "Unknown terrain feature: " + feature );

		const auto defender = ReadToken( input );
		req.defender = ParseTerrainUnitProfile( defender, 2 );

		const auto attacker = ReadToken( input );
		if ( attacker == "none" ) {
			req.has_attacker = false;
		}
		else {
			req.has_attacker = true;
			req.attacker = ParseTerrainUnitProfile( attacker, 1 );
		}

		req.pholus_owner = ReadInt( input, -1, 7 );

		const auto res = combat::EvaluateTerrainDefense( req );
		out << "{\"factor_half_units\":" << res.factor_half_units
			<< ",\"terrain_label\":\"" << TerrainLabelName( res.terrain_label ) << "\"}";
		return out.str();
	}

	if ( algorithm == "base_morale_modifiers" ) {
		ReadInt( input, 0, 2 );// base_slot fixture identity
		ReadInt( input, 1, 7 );// faction_id fixture identity
		combat::BaseMoraleInput req{};
		req.pending_morale = ReadInt( input, -4, 4 );
		req.faction_psi = ReadInt( input, -50, 50 );
		req.facilities = ReadUint32( input, 0x1FFu );
		req.owned_projects = ReadUint32( input, 0x1FFu );

		const auto res = combat::EvaluateBaseMoraleModifiers( req );
		out << "{\"breeding_modifier\":" << res.breeding_modifier
			<< ",\"conventional\":{\"air\":" << res.conventional_air
			<< ",\"land\":" << res.conventional_land
			<< ",\"sea\":" << res.conventional_sea
			<< "},\"native_lifecycle_modifier\":" << res.native_lifecycle_modifier << '}';
		return out.str();
	}

	if ( algorithm == "artillery_strengths" ) {
		combat::ArtilleryStrengthInput req{};
		const auto mode = ReadToken( input );
		if ( mode == "duel" ) req.mode = combat::ArtilleryMode::Duel;
		else if ( mode == "bombardment" )
			req.mode = combat::ArtilleryMode::Bombardment;
		else
			throw std::invalid_argument( "Unknown artillery mode: " + mode );

		const auto read_unit = [ & ]() {
			combat::ArtilleryUnit u{};
			u.triad = ParseTriad( ReadToken( input ) );
			u.altitude = ReadInt( input, 0, 7 );
			u.weapon = ReadInt( input, 1, 24 );
			u.armor = ReadInt( input, 1, 12 );
			u.morale = ReadInt( input, 0, 6 );
			return u;
		};
		req.attacker = read_unit();
		req.defender = read_unit();
		req.bunker = ReadInt( input, 0, 1 ) != 0;

		const auto sensor = ReadToken( input );
		if ( sensor == "none" ) req.sensor = combat::SensorPlacement::None;
		else if ( sensor == "target" )
			req.sensor = combat::SensorPlacement::Target;
		else if ( sensor == "near" )
			req.sensor = combat::SensorPlacement::Near;
		else if ( sensor == "distant" )
			req.sensor = combat::SensorPlacement::Distant;
		else
			throw std::invalid_argument( "Unknown sensor placement: " + sensor );

		req.altitude_percent = ReadInt( input, 0, 100 );
		req.land_guns_percent = ReadInt( input, 0, 100 );
		req.sensor_percent = ReadInt( input, 0, 100 );

		const auto res = combat::EvaluateArtilleryStrengths( req );
		out << "{\"battle_state\":[" << res.battle_state[ 0 ] << ',' << res.battle_state[ 1 ]
			<< "],\"modifiers\":{\"attacker\":";
		WriteModifiersJson( out, res.attacker_modifiers );
		out << ",\"defender\":";
		WriteModifiersJson( out, res.defender_modifiers );
		out << "},\"morale\":[" << res.morale[ 0 ] << ',' << res.morale[ 1 ]
			<< "],\"strengths\":[" << res.strengths[ 0 ] << ',' << res.strengths[ 1 ]
			<< "],\"terrain_label\":";
		if ( res.terrain_label.has_value() ) {
			out << '"' << TerrainLabelName( *res.terrain_label ) << '"';
		}
		else {
			out << "null";
		}
		out << '}';
		return out.str();
	}

	if ( algorithm == "interceptor_dispatch" ) {
		combat::InterceptorDispatchInput req{};
		req.flat = ReadInt( input, 0, 1 ) != 0;
		req.target[ 0 ] = ReadInt( input, 0, 15 );
		req.target[ 1 ] = ReadInt( input, 0, 7 );
		const int unit_count = ReadInt( input, 0, 64 );
		req.units.reserve( static_cast< size_t >( unit_count ) );
		for ( int i = 0; i < unit_count; ++i ) {
			combat::InterceptorUnitInput u{};
			u.position[ 0 ] = ReadInt( input, 0, 15 );
			u.position[ 1 ] = ReadInt( input, 0, 7 );
			const auto site = ReadToken( input );
			if ( site == "base" ) u.site = combat::StationSite::Base;
			else if ( site == "airbase" )
				u.site = combat::StationSite::Airbase;
			else if ( site == "open_ocean" )
				u.site = combat::StationSite::OpenOcean;
			else
				throw std::invalid_argument( "Unknown station site: " + site );
			u.owner = ReadInt( input, 1, 2 );
			u.triad = ParseTriad( ReadToken( input ) );
			u.air_superiority = ReadInt( input, 0, 1 ) != 0;
			u.carrier_deck = ReadInt( input, 0, 1 ) != 0;
			u.offense = ReadInt( input, 1, 16 );
			u.reactor = ReadInt( input, 1, 4 );
			u.damage = ReadInt( input, 0, 39 );
			u.state = ReadUint32( input, combat::INTERCEPTOR_ALLOWED_STATE_MASK );
			u.order = ReadInt( input, 0, 2 );
			req.units.push_back( u );
		}

		const auto res = combat::EvaluateInterceptorDispatch( req );
		out << "{\"dispatched\":" << res.dispatched
			<< ",\"lift\":{\"position\":[" << res.lift.position[ 0 ] << ',' << res.lift.position[ 1 ]
			<< "],\"vehicle\":" << res.lift.vehicle << "},\"tiles\":[";
		for ( size_t i = 0; i < res.tiles.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& t = res.tiles[ i ];
			out << "{\"items\":" << t.items
				<< ",\"occupant\":" << t.occupant
				<< ",\"position\":[" << t.position[ 0 ] << ',' << t.position[ 1 ] << "]}";
		}
		out << "],\"units\":[";
		for ( size_t i = 0; i < res.units.size(); ++i ) {
			if ( i > 0 ) out << ',';
			const auto& u = res.units[ i ];
			out << "{\"damage\":" << u.damage
				<< ",\"next\":" << u.next
				<< ",\"order\":" << u.order
				<< ",\"position\":[" << u.position[ 0 ] << ',' << u.position[ 1 ]
				<< "],\"previous\":" << u.previous
				<< ",\"state\":" << u.state << '}';
		}
		out << "]}";
		return out.str();
	}

	throw std::invalid_argument( "Unknown combat algorithm: " + algorithm );
}

}// namespace

int main() {
	try {
		std::string line;
		while ( std::getline( std::cin, line ) ) {
			std::istringstream input( line );
			const auto result = EvaluateLine( input );
			std::string extra;
			if ( input >> extra ) {
				throw std::invalid_argument( "Trailing candidate combat input" );
			}
			std::cout << result << '\n';
		}
		if ( !std::cin.eof() ) {
			throw std::invalid_argument( "Cannot read candidate combat input" );
		}
	}
	catch ( const std::exception& error ) {
		std::cerr << error.what() << '\n';
		return 1;
	}
	return 0;
}
