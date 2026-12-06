#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <span>
#include <vector>

namespace game {
namespace backend {
namespace map {

enum class ZocRelation : int {
	None = 0,
	Pact = 1,
	Treaty = 2,
	Vendetta = 3,
};

struct ZocVehicle {
	bool invisible = false;
	uint8_t visible_to = 0;
};

struct ZocOccupant {
	int x = 0;
	int y = 0;
	int altitude = 3;
	int owner = 0;
	bool has_base = false;
	std::vector< ZocVehicle > stack;
};

struct ZocQueryInput {
	int width = 12;
	int height = 8;
	bool flat = false;
	bool multiplayer = false;
	int x = 0;
	int y = 0;
	int altitude = 3;
	std::optional< int > base_owner;
	int observer = 1;
	std::array< ZocRelation, 8 > relations = {};
};

struct ZocResult {
	int zoc_any = 0;
	int zoc_veh = 0;
	int zoc_sea = 0;
	int zoc_move = 0;
};

inline bool IsZocVehicleVisible( const ZocVehicle& vehicle, int observer, bool multiplayer ) {
	if ( ( vehicle.visible_to & static_cast< uint8_t >( 1u << observer ) ) != 0u ) {
		return true;
	}
	return !multiplayer && !vehicle.invisible;
}

inline ZocResult EvaluateZoneOfControl(
	const ZocQueryInput& input,
	std::span< const ZocOccupant > occupants ) {
	// Clockwise staggered neighbor offsets starting from NE.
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

	const bool query_ocean = input.altitude < 3;
	ZocResult result;

	for ( const auto& [ dx, dy ] : kNeighborOffsets ) {
		int nx = input.x + dx;
		const int ny = input.y + dy;
		if ( ny < 0 || ny >= input.height ) {
			continue;
		}
		if ( input.flat ) {
			if ( nx < 0 || nx >= input.width ) {
				continue;
			}
		}
		else {
			nx %= input.width;
			if ( nx < 0 ) {
				nx += input.width;
			}
		}

		const ZocOccupant* found = nullptr;
		for ( const auto& occ : occupants ) {
			if ( occ.x == nx && occ.y == ny ) {
				found = &occ;
				break;
			}
		}
		if ( found == nullptr ) {
			continue;
		}

		const int owner = found->owner;
		if ( owner < 0 || owner >= 8 ) {
			continue;
		}
		if ( owner == input.observer || input.relations[ static_cast< size_t >( owner ) ] == ZocRelation::Pact ) {
			continue;
		}

		const bool has_veh = !found->stack.empty();
		if ( result.zoc_any == 0 && ( found->has_base || has_veh ) ) {
			result.zoc_any = owner + 1;
		}

		if ( has_veh ) {
			result.zoc_veh = std::max( result.zoc_veh, owner + 1 );

			const bool neighbor_ocean = found->altitude < 3;
			if ( neighbor_ocean == query_ocean ) {
				bool any_visible = false;
				for ( const auto& vehicle : found->stack ) {
					if ( IsZocVehicleVisible( vehicle, input.observer, input.multiplayer ) ) {
						any_visible = true;
						break;
					}
				}
				if ( any_visible ) {
					if ( result.zoc_sea == 0 ) {
						result.zoc_sea = owner + 1;
					}
					if ( result.zoc_move == 0 && !input.base_owner.has_value() ) {
						result.zoc_move = owner + 1;
					}
				}
			}
		}
	}

	return result;
}

}
}
}// namespace game::backend::map
