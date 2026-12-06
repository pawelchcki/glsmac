#pragma once

#include <algorithm>
#include <cstdint>
#include <span>
#include <vector>

namespace game {
namespace backend {
namespace diplomacy {

inline constexpr uint32_t kDiplStatusPact = 0x1u;
inline constexpr uint32_t kDiplStatusTreaty = 0x2u;
inline constexpr uint32_t kDiplStatusTruce = 0x4u;
inline constexpr uint32_t kDiplStatusCommlink = 0x8u;
inline constexpr uint32_t kDiplStatusVendetta = 0x10u;
inline constexpr uint32_t kDiplStatusSurrendered = 0x02000000u;

struct FrictionCheckpoint {
	int friction = 0;
	int cached = 0;
	int mood = 0;
	int patience = 0;
	int reverse_patience = 0;
};

struct FrictionSequenceInput {
	int owner = 1;
	int partner = 2;
	int cache_owner = -1;
	int cache_partner = -1;
	int friction = 0;
	int cached = 0;
	uint32_t status = 0;
	uint32_t reverse_status = 0;
};

inline int ComputeMoodIndex( int cached_friction ) {
	if ( cached_friction <= 0 ) {
		return 0;
	}
	if ( cached_friction <= 2 ) {
		return 1;
	}
	if ( cached_friction <= 4 ) {
		return 2;
	}
	if ( cached_friction <= 8 ) {
		return 3;
	}
	if ( cached_friction <= 12 ) {
		return 4;
	}
	if ( cached_friction <= 15 ) {
		return 5;
	}
	if ( cached_friction <= 17 ) {
		return 6;
	}
	if ( cached_friction <= 19 ) {
		return 7;
	}
	return 8;
}

inline int ComputePatienceThreshold( uint32_t status, int cached_friction ) {
	if ( ( status & kDiplStatusVendetta ) != 0u ) {
		return 1;
	}
	if ( ( status & kDiplStatusPact ) != 0u ) {
		return ( ( status & kDiplStatusSurrendered ) != 0u ) ? 500 : 6;
	}
	const int base = ( ( status & kDiplStatusTreaty ) != 0u ) ? 4 : 3;
	return base - ( cached_friction + 3 ) / 8;
}

inline std::vector< FrictionCheckpoint > EvaluateFrictionSequence(
	const FrictionSequenceInput& input,
	std::span< const int > deltas ) {
	int friction = input.friction;
	int cached = input.cached;
	const bool cache_matches = input.cache_owner == input.owner && input.cache_partner == input.partner;

	std::vector< FrictionCheckpoint > checkpoints;
	checkpoints.reserve( deltas.size() );
	for ( const int delta : deltas ) {
		friction = std::clamp( friction + delta, 0, 20 );
		if ( cache_matches ) {
			cached += delta;
		}
		checkpoints.push_back( {
			friction,
			cached,
			ComputeMoodIndex( cached ),
			ComputePatienceThreshold( input.status, cached ),
			ComputePatienceThreshold( input.reverse_status, cached ),
		} );
	}
	return checkpoints;
}

}
}
}// namespace game::backend::diplomacy
