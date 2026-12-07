#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

namespace game::backend::ai {

// ============================================================================
// Shared map terrain & bonus enums for colony / former / governor rules
// ============================================================================

enum class StrategyTerrain : uint8_t {
	Arid = 0,
	Moist,
	Rainy,
	Rolling,
	Rocky,
	River,
	Farm,
	Mine,
	Solar,
	Forest,
	Monolith,
	Borehole,
	Fungus,
	SeaFungus,
	Ocean,
	Shelf,
	Kelp,
	Platform,
	Tidal,
};

enum class StrategyBonus : uint8_t {
	None = 0,
	Nutrient = 1,
	Mineral = 2,
	Energy = 3,
};

enum class ColonyBasePattern : uint8_t {
	None = 0,
	Near,
	Outer,
	Two,
	Far,
};

[[nodiscard]] constexpr bool IsStrategyWaterTerrain( const StrategyTerrain t ) noexcept {
	switch ( t ) {
		case StrategyTerrain::Ocean:
		case StrategyTerrain::Shelf:
		case StrategyTerrain::Kelp:
		case StrategyTerrain::Platform:
		case StrategyTerrain::Tidal:
		case StrategyTerrain::SeaFungus:
			return true;
		default:
			return false;
	}
}

namespace detail {

inline constexpr std::array< std::array< int, 2 >, 49 > kRadius49Offsets = { {
	{ 0, 0 },
	{ 1, -1 },
	{ 2, 0 },
	{ 1, 1 },
	{ 0, 2 },
	{ -1, 1 },
	{ -2, 0 },
	{ -1, -1 },
	{ 0, -2 },
	{ 2, -2 },
	{ 2, 2 },
	{ -2, 2 },
	{ -2, -2 },
	{ 1, -3 },
	{ 3, -1 },
	{ 3, 1 },
	{ 1, 3 },
	{ -1, 3 },
	{ -3, 1 },
	{ -3, -1 },
	{ -1, -3 },
	{ 4, 0 },
	{ -4, 0 },
	{ 0, 4 },
	{ 0, -4 },
	{ 3, -3 },
	{ 3, 3 },
	{ -3, 3 },
	{ -3, -3 },
	{ 4, -2 },
	{ 4, 2 },
	{ -4, 2 },
	{ -4, -2 },
	{ 2, -4 },
	{ 2, 4 },
	{ -2, 4 },
	{ -2, -4 },
	{ 5, -1 },
	{ 5, 1 },
	{ 1, 5 },
	{ -1, 5 },
	{ -5, 1 },
	{ -5, -1 },
	{ -1, -5 },
	{ 1, -5 },
	{ 4, -4 },
	{ 4, 4 },
	{ -4, 4 },
	{ -4, -4 },
} };

[[nodiscard]] constexpr bool MapInBounds( int& x, const int y, const int width, const int height, const bool wrapped ) noexcept {
	if ( y < 0 || y >= height ) {
		return false;
	}
	if ( wrapped ) {
		x %= width;
		if ( x < 0 ) {
			x += width;
		}
		return true;
	}
	return x >= 0 && x < width;
}

[[nodiscard]] constexpr bool HasSeedResourceBonus( const int x, const int y, const uint32_t seed ) noexcept {
	if ( seed == 0 ) {
		return false;
	}
	const int diagonal = ( x + y ) >> 1;
	const int difference = x - diagonal;
	const int pattern = ( diagonal & 3 ) + 4 * ( difference & 3 );
	const int expected = static_cast< int >( ( seed - 5u * static_cast< uint32_t >( diagonal >> 2 ) - 3u * static_cast< uint32_t >( difference >> 2 ) ) & 15u );
	return pattern == expected;
}

[[nodiscard]] constexpr int FloorDiv4( const int v ) noexcept {
	return ( v >= 0 ) ? ( v / 4 ) : ( ( v - 3 ) / 4 );
}

[[nodiscard]] constexpr int FloorDiv2( const int v ) noexcept {
	return ( v >= 0 ) ? ( v / 2 ) : ( ( v - 1 ) / 2 );
}

}// namespace detail

// ============================================================================
// Colony site scoring (`ai.strategy_colony_site.v1`)
// ============================================================================

struct ColonySiteInput {
	int x = 12;
	int y = 8;
	int map_width = 24;
	int map_height = 16;
	bool wrapped = false;
	bool water_mode = false;
	StrategyTerrain background = StrategyTerrain::Moist;
	StrategyTerrain ring = StrategyTerrain::Rainy;
	StrategyTerrain terrain = StrategyTerrain::Arid;
	StrategyBonus bonus = StrategyBonus::None;
	StrategyBonus ring_bonus = StrategyBonus::None;
	ColonyBasePattern bases = ColonyBasePattern::None;
	uint32_t seed = 0;
	int turn = 1;
};

[[nodiscard]] inline int EvaluateColonySite( const ColonySiteInput& input ) noexcept {
	if ( input.terrain == StrategyTerrain::Rocky || input.terrain == StrategyTerrain::Mine || input.terrain == StrategyTerrain::Monolith || input.terrain == StrategyTerrain::Fungus || input.terrain == StrategyTerrain::SeaFungus ) {
		return 0;
	}

	const int w = input.map_width;
	const int h = input.map_height;
	const int total_cells = w * h;
	std::vector< StrategyTerrain > terr( static_cast< size_t >( total_cells ), input.background );
	std::vector< StrategyBonus > bon( static_cast< size_t >( total_cells ), StrategyBonus::None );
	std::vector< uint8_t > has_base( static_cast< size_t >( total_cells ), 0 );

	auto idx = [ w ]( const int x, const int y ) noexcept -> size_t {
		return static_cast< size_t >( y * w + x );
	};

	{
		int cx = input.x;
		if ( detail::MapInBounds( cx, input.y, w, h, input.wrapped ) ) {
			terr[ idx( cx, input.y ) ] = input.terrain;
			bon[ idx( cx, input.y ) ] = input.bonus;
		}
	}
	for ( size_t i = 1; i <= 8; ++i ) {
		int nx = input.x + detail::kRadius49Offsets[ i ][ 0 ];
		const int ny = input.y + detail::kRadius49Offsets[ i ][ 1 ];
		if ( detail::MapInBounds( nx, ny, w, h, input.wrapped ) ) {
			terr[ idx( nx, ny ) ] = input.ring;
			bon[ idx( nx, ny ) ] = input.ring_bonus;
		}
	}

	int water_total = 0;
	for ( int y = 0; y < h; ++y ) {
		for ( int x = 0; x < w; ++x ) {
			if ( ( ( x + y ) & 1 ) == 0 && IsStrategyWaterTerrain( terr[ idx( x, y ) ] ) ) {
				++water_total;
			}
		}
	}

	auto place_base = [ & ]( const int dx, const int dy ) noexcept {
		int nx = input.x + dx;
		const int ny = input.y + dy;
		if ( detail::MapInBounds( nx, ny, w, h, input.wrapped ) ) {
			has_base[ idx( nx, ny ) ] = 1;
		}
	};
	switch ( input.bases ) {
		case ColonyBasePattern::Near:
			place_base( 2, 0 );
			break;
		case ColonyBasePattern::Outer:
			place_base( 4, 2 );
			break;
		case ColonyBasePattern::Two:
			place_base( 2, 0 );
			place_base( 4, 2 );
			break;
		case ColonyBasePattern::Far:
			place_base( 8, 0 );
			break;
		case ColonyBasePattern::None:
			break;
	}

	int n_for = 0;
	int n_riv = 0;
	int n_min = 0;
	int n_fun = 0;
	int n_water_ring = 0;
	int n_bonus_land = 0;
	int n_bonus_water = 0;
	bool coastal_ocean = false;

	for ( size_t i = 0; i < 21; ++i ) {
		int nx = input.x + detail::kRadius49Offsets[ i ][ 0 ];
		const int ny = input.y + detail::kRadius49Offsets[ i ][ 1 ];
		if ( !detail::MapInBounds( nx, ny, w, h, input.wrapped ) ) {
			continue;
		}
		const StrategyTerrain t = terr[ idx( nx, ny ) ];
		const StrategyBonus b = ( has_base[ idx( nx, ny ) ] != 0 ) ? StrategyBonus::None : bon[ idx( nx, ny ) ];
		const bool is_water = IsStrategyWaterTerrain( t );
		if ( is_water && i <= 8 && water_total >= 20 ) {
			coastal_ocean = true;
		}
		if ( i == 0 ) {
			if ( t == StrategyTerrain::River ) {
				++n_riv;
			}
		}
		else {
			if ( is_water ) {
				n_water_ring += ( t == StrategyTerrain::Ocean ) ? 2 : 1;
			}
			else {
				if ( t == StrategyTerrain::Forest || t == StrategyTerrain::Monolith || t == StrategyTerrain::Rolling || t == StrategyTerrain::Solar ) {
					++n_for;
				}
				else if ( t == StrategyTerrain::River ) {
					++n_riv;
				}
				else if ( t == StrategyTerrain::Mine || t == StrategyTerrain::Rocky ) {
					++n_min;
				}
				else if ( t == StrategyTerrain::Fungus && input.turn > 150 ) {
					++n_fun;
				}
			}
			if ( t != StrategyTerrain::Fungus && t != StrategyTerrain::SeaFungus && t != StrategyTerrain::Ocean && ( b != StrategyBonus::None || detail::HasSeedResourceBonus( nx, ny, input.seed ) ) ) {
				if ( is_water ) {
					++n_bonus_water;
				}
				else {
					++n_bonus_land;
				}
			}
		}
	}

	int outer_bases = 0;
	for ( size_t i = 21; i < 49; ++i ) {
		int nx = input.x + detail::kRadius49Offsets[ i ][ 0 ];
		const int ny = input.y + detail::kRadius49Offsets[ i ][ 1 ];
		if ( detail::MapInBounds( nx, ny, w, h, input.wrapped ) && has_base[ idx( nx, ny ) ] != 0 ) {
			++outer_bases;
		}
	}

	const bool center_water = IsStrategyWaterTerrain( input.terrain );
	const int center_good = ( input.terrain == StrategyTerrain::Rolling || input.terrain == StrategyTerrain::Forest || input.terrain == StrategyTerrain::Solar )
		? 1
		: 0;
	const int center_bonus = ( !center_water && input.bonus != StrategyBonus::None ) ? 1 : 0;
	const int center_platform_pen = ( input.water_mode && input.terrain == StrategyTerrain::Platform ) ? 1 : 0;
	const int water_cnt = n_water_ring + ( center_water ? 1 : 0 );

	const int good = 6 - 3 * center_good - 4 * center_bonus - 4 * center_platform_pen + 3 * n_for + 8 * n_bonus_land + 4 * n_bonus_water;
	int val = detail::FloorDiv4( good ) + ( n_riv / 4 ) - ( n_min / 4 ) - ( n_fun / 3 );

	if ( coastal_ocean ) {
		if ( !input.water_mode ) {
			val += detail::FloorDiv2( 10 - water_cnt );
		}
		else {
			val += detail::FloorDiv2( water_cnt - 5 );
		}
	}
	else {
		val += input.water_mode ? ( water_cnt / 2 ) : -( water_cnt / 2 );
	}

	if ( outer_bases > 0 ) {
		val -= outer_bases * ( ( center_water != input.water_mode ) ? 2 : 1 );
	}

	return std::clamp( val, 1, 15 );
}

// ============================================================================
// Former terraforming order (`ai.strategy_former_order.v1`)
// ============================================================================

struct FormerOrderInput {
	int faction = 1;
	int turn = 50;
	bool base_context = true;
	bool land_option = false;
	uint32_t base_flags = 0;
	int surplus = 0;
	int fungus_food = 0;
	uint32_t known_mask = 0;
	StrategyTerrain terrain = StrategyTerrain::Rolling;
	StrategyBonus bonus = StrategyBonus::None;
	std::vector< StrategyTerrain > nearby_sea;
};

[[nodiscard]] inline int EvaluateFormerOrder( const FormerOrderInput& input ) noexcept {
	const StrategyTerrain t = input.terrain;
	const uint32_t mask = input.known_mask;
	const bool bc = input.base_context;
	const bool lo = input.land_option;
	const uint32_t bf = bc ? input.base_flags : 0u;

	const bool has_farm = ( mask & 1u ) != 0;
	const bool has_enrich = ( mask & 2u ) != 0;
	const bool has_mine = ( mask & 4u ) != 0;
	const bool has_solar = ( mask & 8u ) != 0;
	const bool has_forest = ( mask & 16u ) != 0;
	const bool has_rmfung = ( mask & 32u ) != 0;
	const bool has_plfung = ( mask & 64u ) != 0;
	const bool has_raise = ( mask & 128u ) != 0;

	const bool want_eng = ( bf & 1u ) != 0;
	const bool want_min = ( bf & 2u ) != 0;
	const bool want_nut = ( bf & 4u ) != 0;

	switch ( t ) {
		case StrategyTerrain::Borehole:
		case StrategyTerrain::Forest:
		case StrategyTerrain::Mine:
		case StrategyTerrain::Monolith:
			return 0;

		case StrategyTerrain::Fungus:
		case StrategyTerrain::SeaFungus:
			return has_rmfung ? 14 : 0;

		case StrategyTerrain::Ocean:
			return has_raise ? 20 : 0;

		case StrategyTerrain::Platform:
		case StrategyTerrain::Tidal:
			return has_enrich ? 4 : 0;

		case StrategyTerrain::Shelf:
			if ( has_farm ) return 4;
			if ( bc ) {
				if ( want_min && has_mine ) return 6;
				if ( want_eng && has_solar ) return 7;
				if ( has_mine ) return 6;
				if ( has_solar ) return 7;
			}
			return 0;

		case StrategyTerrain::Kelp: {
			if ( bc ) {
				if ( want_min && has_mine ) return 6;
				if ( want_eng && has_solar ) return 7;
				int tidal_cnt = 0;
				int platform_cnt = 0;
				for ( const StrategyTerrain s : input.nearby_sea ) {
					if ( s == StrategyTerrain::Tidal ) ++tidal_cnt;
					else if ( s == StrategyTerrain::Platform )
						++platform_cnt;
				}
				if ( input.surplus >= 2 && tidal_cnt > platform_cnt && has_mine ) return 6;
				if ( has_solar ) return 7;
				if ( want_nut && has_enrich ) return 4;
				if ( has_mine ) return 6;
			}
			if ( has_enrich ) return 4;
			return 0;
		}

		case StrategyTerrain::Solar:
			return has_farm ? 4 : 0;

		case StrategyTerrain::Farm:
			if ( has_plfung && input.fungus_food >= 6 ) return 15;
			if ( want_nut && has_enrich ) return 4;
			if ( want_min && has_mine ) return 6;
			if ( want_eng && has_solar ) return 7;
			if ( bc || lo ) {
				if ( input.bonus == StrategyBonus::Mineral && has_mine ) return 6;
				if ( has_solar ) return 7;
				if ( has_mine ) return 6;
			}
			if ( has_enrich ) return 4;
			return 0;

		case StrategyTerrain::Rocky:
			if ( want_eng && !want_min && has_solar ) return 7;
			if ( has_mine ) return 6;
			if ( lo && has_solar ) return 7;
			return 0;

		case StrategyTerrain::Rolling:
			if ( has_farm ) return 4;
			if ( input.turn > 50 && want_min && has_mine ) return 6;
			if ( has_solar ) return 7;
			return 0;

		case StrategyTerrain::Rainy:
			if ( want_nut && has_farm ) return 4;
			if ( want_min ) {
				if ( has_forest && ( input.turn <= 50 || !has_mine ) ) return 8;
				if ( has_mine ) return 6;
			}
			if ( lo && has_solar ) return 7;
			if ( has_farm ) return 4;
			return 0;

		case StrategyTerrain::Arid:
		case StrategyTerrain::Moist:
		case StrategyTerrain::River:
			if ( has_plfung && ( input.fungus_food >= 5 || ( t == StrategyTerrain::Arid && input.fungus_food >= 4 ) ) ) return 15;
			if ( has_forest ) return 8;
			if ( has_farm ) return 4;
			if ( ( want_min || input.bonus == StrategyBonus::Mineral ) && has_mine ) return 6;
			if ( ( lo || want_eng ) && has_solar ) return 7;
			return 0;
	}
	return 0;
}

// ============================================================================
// Fleet upgrade decision & effects (`ai_strategy.fleet_upgrade.v1`)
// ============================================================================

struct FleetUpgradeInput {
	int faction = 1;
	int credits = 0;
	int human_credits = 100;
	int human_rank = 3;
	int difficulty = 3;
	int tech = 0;
	int power = 0;
	int count = 0;
	int morale = 3;
	int rows = 0;
	bool prototyped = true;
	bool defender = false;
	bool source_trained = false;
	bool target_trained = false;
	bool nano_factory = false;
	bool source_predefined = false;
};

struct FleetUpgradeVehicle {
	int owner = 1;
	int design = 0;
	int morale = 0;
};

struct FleetUpgradeResult {
	bool accepted = false;
	std::array< int, 2 > credits = { 0, 0 };
	std::array< int, 2 > design_flags = { 5, 5 };
	std::array< std::array< int, 2 >, 2 > unit_counts = { { { 0, 1 }, { 1, 0 } } };
	std::array< std::array< int, 4 >, 2 > queues = {};
	std::vector< FleetUpgradeVehicle > vehicles;
};

[[nodiscard]] inline FleetUpgradeResult EvaluateFleetUpgrade( const FleetUpgradeInput& input ) {
	const int faction = input.faction;
	const int human = ( faction % 7 ) + 1;
	const int src_id = input.source_predefined ? 1 : ( 64 * faction + 1 );
	const int tgt_id = 64 * faction + 2;

	FleetUpgradeResult res{};
	res.credits = { input.credits, input.human_credits };
	res.design_flags = { 5, input.prototyped ? 5 : 1 };
	res.unit_counts = { { { input.count, 1 }, { 1, 0 } } };
	res.queues[ 0 ] = { src_id, -3, tgt_id, src_id };
	res.queues[ 1 ] = { src_id, -3, tgt_id, src_id };

	res.vehicles.reserve( static_cast< size_t >( std::max( 0, input.count ) + 2 ) );
	for ( int i = 0; i < input.count; ++i ) {
		res.vehicles.push_back( FleetUpgradeVehicle{ faction, src_id, input.morale } );
	}
	res.vehicles.push_back( FleetUpgradeVehicle{ faction, tgt_id, input.morale } );
	res.vehicles.push_back( FleetUpgradeVehicle{ human, src_id, input.morale } );

	if ( input.count <= 0 || input.rows <= 0 ) {
		return res;
	}

	int unit_cost = 0;
	if ( input.prototyped ) {
		unit_cost = ( input.nano_factory ? ( input.rows / 2 ) : input.rows ) * 10;
	}
	else {
		const int base_unproto = ( input.rows * input.rows - 2 * input.rows + 2 ) * 60;
		unit_cost = input.nano_factory ? ( base_unproto / 2 ) : base_unproto;
	}
	const int total_cost = input.count * unit_cost;
	if ( total_cost <= 0 ) {
		return res;
	}

	const int priority_flags = ( input.power != 0 ? 1 : 0 ) + ( input.tech != 0 ? 1 : 0 ) + ( input.defender ? 1 : 0 );
	const int budget = ( priority_flags == 0 )
		? ( ( input.credits / 8 ) + ( input.credits / 100 ) )
		: ( ( input.credits * std::min( 7, 1 + 2 * priority_flags + ( input.difficulty / 2 ) ) ) / 8 );

	if ( total_cost <= input.credits && total_cost <= budget ) {
		res.accepted = true;
		res.credits[ 0 ] -= total_cost;
		res.design_flags[ 1 ] |= 4;
		if ( !input.source_predefined ) {
			res.design_flags[ 0 ] &= ~1;
		}
		const int new_morale = std::clamp(
			input.morale + ( input.target_trained ? 1 : 0 ) - ( input.source_trained ? 1 : 0 ),
			0,
			6 );
		for ( auto& v : res.vehicles ) {
			if ( v.owner == faction && v.design == src_id ) {
				v.design = tgt_id;
				v.morale = new_morale;
			}
		}
		res.unit_counts[ 0 ][ 0 ] = 0;
		res.unit_counts[ 0 ][ 1 ] = 1 + input.count;
		for ( int& entry : res.queues[ 0 ] ) {
			if ( entry == src_id ) {
				entry = tgt_id;
			}
		}
	}
	return res;
}

}// namespace game::backend::ai
