#pragma once

#include "game/backend/combat/TerrainDefenseRules.h"

#include <algorithm>
#include <array>
#include <optional>
#include <stdexcept>
#include <vector>

namespace game::backend::combat {

// Artillery duel and bombardment strength computation for
// `combat.artillery_strengths.v1`.
enum class ArtilleryMode {
	Duel = 0,
	Bombardment = 1,
};

enum class SensorPlacement {
	None = 0,
	Target = 1,
	Near = 2,
	Distant = 3,
};

enum class ArtilleryModifierLabel {
	Altitude = 0,
	LandGuns = 1,
	Bunker = 2,
	OpenGround = 3,
	Sensor = 4,
};

struct ArtilleryModifier {
	ArtilleryModifierLabel label = ArtilleryModifierLabel::Altitude;
	int percent = 0;
};

struct ArtilleryUnit {
	CombatTriad triad = CombatTriad::Land;// Land or Sea
	int altitude = 3;                     // Land 3..7, Sea 0..2
	int weapon = 1;                       // 1..24
	int armor = 1;                        // 1..12
	int morale = 0;                       // 0..6
};

struct ArtilleryStrengthInput {
	ArtilleryMode mode = ArtilleryMode::Duel;
	ArtilleryUnit attacker{};
	ArtilleryUnit defender{};
	bool bunker = false;
	SensorPlacement sensor = SensorPlacement::None;
	int altitude_percent = 25; // 0..100
	int land_guns_percent = 50;// 0..100
	int sensor_percent = 25;   // 0..100
};

struct ArtilleryStrengthOutput {
	std::array< int, 2 > strengths = { 0, 0 };
	std::array< int, 2 > morale = { 0, 0 };
	std::vector< ArtilleryModifier > attacker_modifiers;
	std::vector< ArtilleryModifier > defender_modifiers;
	std::array< int, 2 > battle_state = { 0, 0 };
	std::optional< TerrainLabel > terrain_label;
};

inline void ValidateArtilleryUnit( const ArtilleryUnit& unit ) {
	if ( unit.triad != CombatTriad::Land && unit.triad != CombatTriad::Sea ) {
		throw std::out_of_range( "Artillery unit triad must be land or sea" );
	}
	if ( unit.triad == CombatTriad::Land && ( unit.altitude < 3 || unit.altitude > 7 ) ) {
		throw std::out_of_range( "Land artillery altitude must be in [3, 7]" );
	}
	if ( unit.triad == CombatTriad::Sea && ( unit.altitude < 0 || unit.altitude > 2 ) ) {
		throw std::out_of_range( "Sea artillery altitude must be in [0, 2]" );
	}
	if ( unit.weapon < 1 || unit.weapon > 24 || unit.armor < 1 || unit.armor > 12 || unit.morale < 0 || unit.morale > 6 ) {
		throw std::out_of_range( "Artillery unit stats out of range" );
	}
}

inline ArtilleryStrengthOutput EvaluateArtilleryStrengths( const ArtilleryStrengthInput& input ) {
	ValidateArtilleryUnit( input.attacker );
	ValidateArtilleryUnit( input.defender );
	if ( input.altitude_percent < 0 || input.altitude_percent > 100 || input.land_guns_percent < 0 || input.land_guns_percent > 100 || input.sensor_percent < 0 || input.sensor_percent > 100 ) {
		throw std::out_of_range( "Artillery rule percentage out of range" );
	}
	if ( input.mode == ArtilleryMode::Duel && ( input.bunker || input.sensor != SensorPlacement::None ) ) {
		throw std::invalid_argument( "Artillery duels forbid bunker and sensor inputs" );
	}

	ArtilleryStrengthOutput out{};
	const int attacker_morale = input.attacker.morale;
	const int defender_morale = std::max( 1, input.defender.morale );
	out.morale = { attacker_morale, defender_morale };

	int attacker_strength = input.attacker.weapon * 256 * ( attacker_morale + 6 ) / 8;
	const int defender_stat = ( input.mode == ArtilleryMode::Duel ) ? input.defender.weapon : input.defender.armor;
	int defender_strength = defender_stat * 256 * ( defender_morale + 6 ) / 8;

	const auto apply_modifier = []( int& strength, std::vector< ArtilleryModifier >& list,
									const ArtilleryModifierLabel label, const int percent ) {
		if ( percent != 0 ) {
			list.push_back( ArtilleryModifier{ label, percent } );
			strength = strength * ( 100 + percent ) / 100;
		}
	};

	if ( input.mode == ArtilleryMode::Duel ) {
		if ( input.attacker.triad == CombatTriad::Land && input.defender.triad == CombatTriad::Sea ) {
			apply_modifier( attacker_strength, out.attacker_modifiers, ArtilleryModifierLabel::LandGuns, input.land_guns_percent );
		}
		else if ( input.attacker.triad == CombatTriad::Sea && input.defender.triad == CombatTriad::Land ) {
			apply_modifier( defender_strength, out.defender_modifiers, ArtilleryModifierLabel::LandGuns, input.land_guns_percent );
		}
		else if ( input.attacker.altitude > input.defender.altitude ) {
			const int bonus = ( input.attacker.altitude - input.defender.altitude ) * input.altitude_percent;
			apply_modifier( attacker_strength, out.attacker_modifiers, ArtilleryModifierLabel::Altitude, bonus );
		}
		else if ( input.defender.altitude > input.attacker.altitude ) {
			const int bonus = ( input.defender.altitude - input.attacker.altitude ) * input.altitude_percent;
			apply_modifier( defender_strength, out.defender_modifiers, ArtilleryModifierLabel::Altitude, bonus );
		}
	}
	else {
		if ( input.attacker.altitude > input.defender.altitude ) {
			const int bonus = ( input.attacker.altitude - input.defender.altitude ) * input.altitude_percent;
			apply_modifier( attacker_strength, out.attacker_modifiers, ArtilleryModifierLabel::Altitude, bonus );
		}
		if ( input.defender.triad == CombatTriad::Land ) {
			const auto terrain = EvaluateTerrainDefense( TerrainDefenseInput{
				.altitude = input.defender.altitude,
				.rockiness = 0,
				.surface = TerrainSurface::Clear,
				.feature = input.bunker ? TerrainFeature::Bunker : TerrainFeature::None,
				.defender = TerrainUnitProfile{ CombatTriad::Land, false, 2 },
				.has_attacker = true,
				.attacker = TerrainUnitProfile{ input.attacker.triad, false, 1 },
				.pholus_owner = -1,
			} );
			out.terrain_label = terrain.terrain_label;

			if ( input.bunker ) {
				apply_modifier( defender_strength, out.defender_modifiers, ArtilleryModifierLabel::Bunker, 50 );
			}
			else {
				apply_modifier( defender_strength, out.defender_modifiers, ArtilleryModifierLabel::OpenGround, 50 );
			}

			const bool sensor_in_range =
				input.sensor == SensorPlacement::Target || input.sensor == SensorPlacement::Near;
			if ( sensor_in_range ) {
				apply_modifier( defender_strength, out.defender_modifiers, ArtilleryModifierLabel::Sensor, input.sensor_percent );
			}
		}
	}

	out.strengths = { attacker_strength, defender_strength };
	return out;
}

}// namespace game::backend::combat
