#pragma once

#include <cstdint>

namespace game {
namespace backend {
namespace map {

inline constexpr uint32_t kItemBitBonusResource = 0x00000400u;
inline constexpr uint32_t kItemBitMonolith = 0x00002000u;
inline constexpr uint32_t kItemBitEnergyResource = 0x00010000u;
inline constexpr uint32_t kItemBitMineralResource = 0x00020000u;
inline constexpr uint32_t kItemBitPodRemoved = 0x00100000u;
inline constexpr uint32_t kItemBitSpecialPodA = 0x04000000u;
inline constexpr uint32_t kItemBitSpecialPodB = 0x08000000u;
inline constexpr uint32_t kItemBitSupplyPod = 0x10000000u;
inline constexpr uint32_t kItemBitForcedBonusType = 0x20000000u;

// Default map-wide pod placement coefficients.
inline constexpr int32_t kDefaultPodCoeffA = 11;
inline constexpr int32_t kDefaultPodCoeffB = 61;

struct SeededBonusPodInput {
	int32_t x = 0;
	int32_t y = 0;
	int altitude = 0;
	uint32_t items = 0;
	uint32_t map_seed = 0;
	bool no_scattering = false;
};

struct SeededBonusPodResult {
	int bonus_type = 0;// 0=none, 1=nutrient, 2=mineral, 3=energy
	int pod_code = 0;  // 0=none, 1=ordinary supply pod, 2=special/bonus-grid pod
};

inline bool IsSeededBonusGridHit(
	const int32_t x,
	const int32_t y,
	const uint32_t map_seed ) {
	if ( map_seed == 0u ) {
		return false;
	}
	const int32_t diagonal = ( x + y ) / 2;
	const int32_t difference = x - diagonal;
	const int32_t pattern = ( diagonal & 3 ) + 4 * ( difference & 3 );
	const int64_t expected = ( static_cast< int64_t >( map_seed )
							   - 5 * static_cast< int64_t >( diagonal >> 2 )
							   - 3 * static_cast< int64_t >( difference >> 2 ) )
		& 15;
	return pattern == static_cast< int32_t >( expected );
}

inline bool IsSeededSupplyPodGridHit(
	const int32_t x,
	const int32_t y,
	const uint32_t map_seed ) {
	if ( map_seed == 0u ) {
		return false;
	}
	const int32_t diagonal = ( x + y ) / 2;
	const int32_t difference = x - diagonal;
	const int32_t pattern = ( diagonal & 3 ) + 4 * ( difference & 3 );
	const int64_t expected = ( static_cast< int64_t >( kDefaultPodCoeffA ) * ( diagonal / 4 )
							   + static_cast< int64_t >( kDefaultPodCoeffB ) * ( difference / 4 )
							   + static_cast< int64_t >( map_seed )
							   + 8 )
		& 31;
	return pattern == static_cast< int32_t >( expected );
}

inline int ClassifyTileBonus( const SeededBonusPodInput& input ) {
	if ( input.altitude < 2 ) {
		return 0;
	}
	const bool explicit_bonus = ( input.items & kItemBitBonusResource ) != 0u;
	if ( !explicit_bonus ) {
		if ( !IsSeededBonusGridHit( input.x, input.y, input.map_seed ) ) {
			return 0;
		}
		if ( input.altitude >= 3 && !input.no_scattering ) {
			return 0;
		}
	}

	const int32_t diagonal = ( input.x + input.y ) / 2;
	const int32_t difference = input.x - diagonal;
	const int32_t pattern = ( diagonal & 3 ) + 4 * ( difference & 3 );
	int32_t resource = ( input.altitude < 3 )
		? ( pattern % 3 + 1 )
		: ( ( pattern % 5 ) & 3 );
	if ( resource == 0 || ( input.items & kItemBitForcedBonusType ) != 0u ) {
		if ( ( input.items & kItemBitEnergyResource ) != 0u ) {
			resource = 3;
		}
		else if ( ( input.items & kItemBitMineralResource ) != 0u ) {
			resource = 2;
		}
		else {
			resource = 1;
		}
	}
	return static_cast< int >( resource );
}

inline int ClassifyTilePod( const SeededBonusPodInput& input ) {
	if ( ( input.items & ( kItemBitPodRemoved | kItemBitMonolith ) ) != 0u ) {
		return 0;
	}
	if ( input.no_scattering ) {
		return ( input.items & ( kItemBitSpecialPodA | kItemBitSpecialPodB ) ) != 0u ? 2 : 0;
	}
	if ( ( input.items & kItemBitSupplyPod ) != 0u ) {
		return 1;
	}
	if ( input.map_seed == 0u ) {
		return 0;
	}
	if ( input.altitude >= 3 && IsSeededBonusGridHit( input.x, input.y, input.map_seed ) ) {
		return 2;
	}
	if ( IsSeededSupplyPodGridHit( input.x, input.y, input.map_seed ) ) {
		return 1;
	}
	return 0;
}

inline SeededBonusPodResult EvaluateSeededBonusAndPod( const SeededBonusPodInput& input ) {
	return {
		ClassifyTileBonus( input ),
		ClassifyTilePod( input ),
	};
}

}
}
}// namespace game::backend::map
