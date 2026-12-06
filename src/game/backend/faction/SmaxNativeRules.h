#pragma once

#include <algorithm>
#include <array>
#include <cstdint>

namespace game::backend::faction {

// ============================================================================
// Wild native lifecycle, Fungal Tower grade, and artillery eligibility
// (`smax_expansion.native.v1`)
// ============================================================================

constexpr int kProtoLocustsOfChiron = 10;
constexpr int kProtoSporeLauncher = 15;
constexpr int kProtoFungalTower = 19;

constexpr uint32_t kVehicleStateMonolithUpgraded = 0x100u;
constexpr uint16_t kVehicleFlagsLifecycleMask = 0x18u;
constexpr uint32_t kAbilityHeavyArtillery = 32768u;

struct WildNativeLifecycleInput {
	int prototype = 8;
	int turn = 0;
	uint32_t vehicle_state = 0;
	uint16_t vehicle_flags = 0;
	int opponent = 0;
	int major_atrocities = 0;
	int tectonic_detonations = 0;
};

inline int EvaluateWildNativeLifecycle( const WildNativeLifecycleInput& input ) {
	int grade = 0;
	if ( input.turn >= 330 ) {
		grade = 6;
	}
	else if ( input.turn >= 250 ) {
		grade = 4;
	}
	else if ( input.turn >= 170 ) {
		grade = 3;
	}
	else if ( input.turn >= 90 ) {
		grade = 2;
	}
	else if ( input.turn >= 45 ) {
		grade = 1;
	}

	if ( input.prototype == kProtoLocustsOfChiron ) {
		++grade;
	}
	if ( ( input.vehicle_state & kVehicleStateMonolithUpgraded ) != 0u ) {
		++grade;
	}
	grade += static_cast< int >( ( input.vehicle_flags & kVehicleFlagsLifecycleMask ) >> 3u );

	if ( input.opponent > 0 ) {
		if ( input.major_atrocities > 0 ) {
			++grade;
		}
		if ( input.tectonic_detonations > 0 ) {
			++grade;
		}
	}
	return std::clamp( grade, 0, 6 );
}

struct FungalTowerLifecycleInput {
	int x = 4;
	int y = 4;
	bool flat = true;
	uint32_t fungus_tiles = 0;
	uint32_t upper_tiles = 0;
	int lower_altitude = 1;
	int upper_altitude = 2;
};

inline int EvaluateFungalTowerLifecycle( const FungalTowerLifecycleInput& input ) {
	static constexpr std::array< std::pair< int, int >, 8 > kNeighborOffsets = { {
		{ 1, -1 },
		{ 2, 0 },
		{ 1, 1 },
		{ 0, 2 },
		{ -1, 1 },
		{ -2, 0 },
		{ -1, -1 },
		{ 0, -2 },
	} };

	int qualifying_neighbors = 0;
	for ( const auto& [ dx, dy ] : kNeighborOffsets ) {
		int nx = input.x + dx;
		const int ny = input.y + dy;
		if ( !input.flat ) {
			nx = ( ( nx % 8 ) + 8 ) % 8;
		}
		if ( nx < 0 || nx >= 8 || ny < 0 || ny >= 8 ) {
			continue;
		}
		const unsigned bit = static_cast< unsigned >( 4 * ny + ( nx / 2 ) );
		const uint32_t mask = 1u << bit;
		const int altitude = ( ( input.upper_tiles & mask ) != 0u ) ? input.upper_altitude : input.lower_altitude;
		if ( altitude >= 2 && ( input.fungus_tiles & mask ) != 0u ) {
			++qualifying_neighbors;
		}
	}
	return std::clamp( qualifying_neighbors - 2, 0, 6 );
}

struct NativeArtilleryInput {
	int prototype = 2;
	int triad = 0;// 0 land, 1 sea, 2 air
	int weapon_rating = 0;
	int armor_rating = 0;
	uint32_t ability_bits = 0;
};

struct NativeArtilleryResult {
	int excluding_sea = 0;
	int including_sea = 0;
};

inline int CanPrototypeUseArtillery( const NativeArtilleryInput& input, const bool allow_sea ) {
	if ( input.triad == 2 ) {
		return 0;
	}
	if ( input.triad == 1 && !allow_sea ) {
		return 0;
	}
	if ( input.prototype != kProtoSporeLauncher ) {
		if ( input.weapon_rating <= 0 || input.armor_rating < 0 ) {
			return 0;
		}
	}
	if ( input.triad == 1 ) {
		return 1;
	}
	return ( input.ability_bits & kAbilityHeavyArtillery ) != 0u ? 1 : 0;
}

inline NativeArtilleryResult EvaluateNativeArtilleryEligibility( const NativeArtilleryInput& input ) {
	return NativeArtilleryResult{
		.excluding_sea = CanPrototypeUseArtillery( input, false ),
		.including_sea = CanPrototypeUseArtillery( input, true ),
	};
}

}// namespace game::backend::faction
