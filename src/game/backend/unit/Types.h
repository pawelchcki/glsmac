#pragma once

#include <string>
#include <cstdint>

namespace game {
namespace backend {
namespace unit {

// Separate actor owner for unaligned Planet life. Never an index into player slots.
inline constexpr uint32_t PLANET_OWNER = 0x7fffffffu;

enum def_type_t {
	DT_STATIC,
};

enum movement_type_t {
	MT_IMMOVABLE,
	MT_LAND,
	MT_WATER,
	MT_AIR
};

enum class order_t : uint8_t {
	NO_ORDERS = 0,
	HOLD = 1,
	TERRAFORM = 2,
	// Append new orders: prior candidate snapshots retain their numeric values.
	SENTRY = 3,
	AUTOMATE = 4,
	CONVOY_NUTRIENTS = 5,
	CONVOY_MINERALS = 6,
	CONVOY_ENERGY = 7,
};

inline bool IsConvoy( const order_t order ) {
	return order >= order_t::CONVOY_NUTRIENTS && order <= order_t::CONVOY_ENERGY;
}

typedef float movement_t;

typedef float health_t;

// must be hardcoded for now because unit badge sprites are
typedef int64_t morale_t; // used in value::Ptr
static constexpr morale_t MORALE_MIN = 0;
static constexpr morale_t MORALE_MAX = 6;

struct sprite_render_info_t {
	std::string file;
	uint32_t x;
	uint32_t y;
	uint32_t w;
	uint32_t h;
	uint32_t cx;
	uint32_t cy;
	uint32_t morale_based_xshift;
};

}
}
}
