#pragma once

#include <stdexcept>

namespace game::backend::combat {

// Tile terrain defense factor and display label for `combat.terrain_defense.v1`.
// Returns terrain defense in half-units (2 = 1.0x, 3 = 1.5x, 4 = 2.0x) and the
// resulting terrain display label slot state.
enum class CombatTriad {
	Land = 0,
	Sea = 1,
	Air = 2,
};

enum class TerrainSurface {
	Clear = 0,
	Forest = 1,
	Fungus = 2,
};

enum class TerrainFeature {
	None = 0,
	Base = 1,
	River = 2,
	Bunker = 3,
	Sensor = 4,
};

enum class TerrainLabel {
	Unchanged = 0,
	Rocky = 1,
	Forest = 2,
	Fungus = 3,
};

struct TerrainUnitProfile {
	CombatTriad triad = CombatTriad::Land;
	bool is_native = false;
	int faction = 0;// 0 = wild/Planet, 1..7 = player factions
};

struct TerrainDefenseInput {
	int altitude = 3; // 0..2 ocean, 3..7 land
	int rockiness = 0;// 0 flat, 1 rolling, 2 rocky
	TerrainSurface surface = TerrainSurface::Clear;
	TerrainFeature feature = TerrainFeature::None;
	TerrainUnitProfile defender{};
	bool has_attacker = false;
	TerrainUnitProfile attacker{};
	int pholus_owner = -1;// -1 unbuilt, or 1..7 owning faction
};

struct TerrainDefenseOutput {
	int factor_half_units = 2;
	TerrainLabel terrain_label = TerrainLabel::Unchanged;
};

inline TerrainDefenseOutput EvaluateTerrainDefense( const TerrainDefenseInput& input ) {
	if ( input.altitude < 0 || input.altitude > 7 || input.rockiness < 0 || input.rockiness > 2 ) {
		throw std::out_of_range( "Invalid terrain altitude or rockiness" );
	}
	if ( input.pholus_owner != -1 && ( input.pholus_owner < 1 || input.pholus_owner > 7 ) ) {
		throw std::out_of_range( "Invalid Pholus Mutagen owner" );
	}

	const bool is_land = input.altitude >= 3;
	if ( !is_land || input.feature == TerrainFeature::Base ) {
		return TerrainDefenseOutput{ 2, TerrainLabel::Unchanged };
	}

	if ( input.surface == TerrainSurface::Fungus ) {
		const bool attacker_owns_pholus =
			input.has_attacker && input.pholus_owner > 0 && input.pholus_owner == input.attacker.faction;
		if ( input.has_attacker && ( input.attacker.is_native || attacker_owns_pholus ) ) {
			return TerrainDefenseOutput{ 2, TerrainLabel::Unchanged };
		}
		if ( input.rockiness < 2 ) {
			const bool defender_owns_pholus =
				input.pholus_owner > 0 && input.pholus_owner == input.defender.faction;
			const int factor = ( input.defender.is_native || defender_owns_pholus ) ? 4 : 3;
			return TerrainDefenseOutput{ factor, TerrainLabel::Fungus };
		}
	}

	if ( input.surface == TerrainSurface::Forest && input.rockiness < 2 ) {
		if ( !input.has_attacker || input.attacker.triad == CombatTriad::Land ) {
			return TerrainDefenseOutput{ 3, TerrainLabel::Forest };
		}
	}

	return TerrainDefenseOutput{ input.rockiness == 2 ? 3 : 2, TerrainLabel::Rocky };
}

}// namespace game::backend::combat
