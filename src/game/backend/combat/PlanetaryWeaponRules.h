#pragma once

#include "game/backend/combat/TacticalResolutionRules.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <map>
#include <optional>
#include <stdexcept>
#include <utility>
#include <vector>

namespace game::backend::combat {

// Planet Buster interception, blast radius search, major atrocity attribution,
// and crater terrain lowering for `combat.tactical_planetary.v1`.

constexpr std::array< std::array< int, 2 >, 81 > kSpiralOffsets = { {
	{ 0, 0 },
	// Ring 1 (8 tiles)
	{ 1, -1 },
	{ 2, 0 },
	{ 1, 1 },
	{ 0, 2 },
	{ -1, 1 },
	{ -2, 0 },
	{ -1, -1 },
	{ 0, -2 },
	// Ring 2 (16 tiles)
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
	// Ring 3 (24 tiles)
	{ 1, -5 },
	{ 2, -4 },
	{ 3, -3 },
	{ 4, -2 },
	{ 5, -1 },
	{ 5, 1 },
	{ 4, 2 },
	{ 3, 3 },
	{ 2, 4 },
	{ 1, 5 },
	{ -1, 5 },
	{ -2, 4 },
	{ -3, 3 },
	{ -4, 2 },
	{ -5, 1 },
	{ -5, -1 },
	{ -4, -2 },
	{ -3, -3 },
	{ -2, -4 },
	{ -1, -5 },
	{ 0, 6 },
	{ 6, 0 },
	{ 0, -6 },
	{ -6, 0 },
	// Ring 4 (32 tiles)
	{ 0, -8 },
	{ 1, -7 },
	{ 2, -6 },
	{ 3, -5 },
	{ 4, -4 },
	{ 5, -3 },
	{ 6, -2 },
	{ 7, -1 },
	{ 8, 0 },
	{ 7, 1 },
	{ 6, 2 },
	{ 5, 3 },
	{ 4, 4 },
	{ 3, 5 },
	{ 2, 6 },
	{ 1, 7 },
	{ 0, 8 },
	{ -1, 7 },
	{ -2, 6 },
	{ -3, 5 },
	{ -4, 4 },
	{ -5, 3 },
	{ -6, 2 },
	{ -7, 1 },
	{ -8, 0 },
	{ -7, -1 },
	{ -6, -2 },
	{ -5, -3 },
	{ -4, -4 },
	{ -3, -5 },
	{ -2, -6 },
	{ -1, -7 },
} };

constexpr int SpiralRingOfIndex( const int idx ) {
	if ( idx <= 0 ) return 0;
	if ( idx < 9 ) return 1;
	if ( idx < 25 ) return 2;
	if ( idx < 49 ) return 3;
	return 4;
}

enum class FlechettePlacement {
	Absent = 0,
	Target = 1,
	Neighbor = 2,
	Edge = 3,
	OtherSide = 4,
	Beyond = 5,
};

enum class InterceptionSource {
	Orbital = 0,
	Flechette = 1,
	OrbitalSacrifice = 2,
};

enum class BlastPlan {
	Buster = 0,
	Conventional = 1,
};

enum class BlastOccupant {
	Empty = 0,
	Vehicle = 1,
	Base = 2,
};

enum class BlastNextAction {
	SweepComplete = 0,
	StackKill = 1,
	BaseKill = 2,
};

struct InterceptionInput {
	int pods = 0;// >= 0
	int used = 0;// 0..pods
	FlechettePlacement flechette = FlechettePlacement::Absent;
	int owner = 2;// 1..3
	std::array< int, 2 > center = { 8, 8 };
	bool wrap = false;
	uint32_t seed = 0;
};

struct InterceptionAttempt {
	InterceptionSource source = InterceptionSource::Orbital;
	std::optional< int > remainder;
};

struct InterceptionOutput {
	std::vector< InterceptionAttempt > attempts;
	bool intercepted = false;
	int pods_after = 0;
	int used_after = 0;
	uint32_t rng_state = 0;
};

struct BlastInput {
	int reactor = 1;// 1..4
	BlastPlan plan = BlastPlan::Buster;
	std::array< int, 2 > center = { 8, 8 };
	bool wrap = false;
	BlastOccupant occupant = BlastOccupant::Empty;
	int owner = 1;// 1..3
	std::array< int, 2 > offset = { 0, 0 };
};

struct BlastOutput {
	int radius = 0;
	int search_positions = 1;
	std::vector< std::array< int, 2 > > tiles_visited;
	int base_victim = -1;
	int unit_victim = -1;
	BlastNextAction next_action = BlastNextAction::SweepComplete;
	std::optional< int > target_slot;
};

struct PlanetaryAtrocityInput {
	int base_owner = -1;// -1 or 1..7
	int unit_owner = -1;// -1 or 1..7
	int prior_major = 0;// >= 0
	bool repealed = false;
	int difficulty = 0;// 0..5
};

struct PlanetaryAtrocityOutput {
	std::array< int, 2 > dispatched_arguments = { 1, -1 };
	std::optional< AtrocityDiplomacySummary > diplomacy_after;
};

struct CraterInput {
	int level = 0;      // 0..6
	int surrounding = 0;// 0..6
	int steps = 0;      // 0..4
	std::array< int, 2 > center = { 6, 4 };
	bool wrap = false;
	uint32_t seed = 0;
};

struct CraterPassRecord {
	int level = 0;
	int contour = 0;
	uint32_t seed = 0;
};

struct CraterTileDelta {
	std::array< int, 2 > xy = { 0, 0 };
	std::optional< int > level;
	std::optional< int > contour;
	std::optional< int > rocky;
	std::optional< uint32_t > items;
	std::optional< std::array< uint32_t, 7 > > faction_items;
	std::optional< uint32_t > landmark;
};

struct CraterOutput {
	std::vector< CraterPassRecord > passes;
	std::vector< CraterTileDelta > changed_tiles;
	uint32_t map_flags = 0;
	int planet_busting_active = 1;
	uint32_t seed = 0;
};

inline InterceptionOutput EvaluateInterception( const InterceptionInput& input ) {
	if ( input.pods < 0 || input.used < 0 || input.owner < 1 || input.owner > 7 ) {
		throw std::out_of_range( "Invalid interception input" );
	}

	int pods = input.pods;
	int used = input.used;
	MsvcrtRng rng{ input.seed };
	InterceptionOutput out{};

	while ( used < pods ) {
		++used;
		const int rem = rng.NextBounded( 100 );
		out.attempts.push_back( InterceptionAttempt{
			.source = InterceptionSource::Orbital,
			.remainder = rem,
		} );
		if ( rem >= 50 ) {
			out.intercepted = true;
			break;
		}
	}

	if ( !out.intercepted && input.owner != 1 && input.flechette != FlechettePlacement::Absent ) {
		constexpr int kMapW = 16;
		constexpr int kMapH = 16;
		const int cx = input.center[ 0 ];
		const int cy = input.center[ 1 ];
		int bx = cx;
		int by = cy;
		switch ( input.flechette ) {
			case FlechettePlacement::Target:
				break;
			case FlechettePlacement::Neighbor:
				bx = ( cx + 1 ) % kMapW;
				by = cy + 1;
				break;
			case FlechettePlacement::Edge:
				bx = ( cx + 4 ) % kMapW;
				by = cy;
				break;
			case FlechettePlacement::OtherSide:
				bx = ( cx - 4 + kMapW ) % kMapW;
				by = cy;
				break;
			case FlechettePlacement::Beyond:
				bx = ( cx + 6 ) % kMapW;
				by = cy;
				break;
			case FlechettePlacement::Absent:
				break;
		}
		bool in_range = false;
		if ( by >= 0 && by < kMapH ) {
			int dx = std::abs( cx - bx );
			if ( input.wrap && dx > kMapW / 2 ) {
				dx = kMapW - dx;
			}
			const int dy = std::abs( cy - by );
			const int dist = ( dx + dy ) / 2;
			in_range = ( dist <= 2 );
		}
		if ( in_range ) {
			const int rem = rng.NextBounded( 100 );
			out.attempts.push_back( InterceptionAttempt{
				.source = InterceptionSource::Flechette,
				.remainder = rem,
			} );
			if ( rem < 50 ) {
				out.intercepted = true;
			}
		}
	}

	if ( !out.intercepted && pods > 0 ) {
		--pods;
		used = std::max( 0, used - 1 );
		out.attempts.push_back( InterceptionAttempt{
			.source = InterceptionSource::OrbitalSacrifice,
			.remainder = std::nullopt,
		} );
		out.intercepted = true;
	}

	out.pods_after = pods;
	out.used_after = used;
	out.rng_state = rng.state;
	return out;
}

inline BlastOutput EvaluateBlast( const BlastInput& input ) {
	constexpr int kMapW = 16;
	constexpr int kMapH = 16;
	if ( input.reactor < 1 || input.reactor > 4 || input.center[ 0 ] < 0 || input.center[ 0 ] >= kMapW || input.center[ 1 ] < 0 || input.center[ 1 ] >= kMapH || ( input.center[ 0 ] % 2 ) != ( input.center[ 1 ] % 2 ) || input.owner < 1 || input.owner > 7 ) {
		throw std::out_of_range( "Invalid blast input" );
	}

	BlastOutput out{};
	if ( input.plan == BlastPlan::Conventional ) {
		out.radius = 0;
		out.search_positions = 1;
	}
	else {
		out.radius = input.reactor;
		const int side = 2 * out.radius + 1;
		out.search_positions = side * side;
	}

	std::optional< std::array< int, 2 > > occ_pos;
	if ( input.occupant != BlastOccupant::Empty ) {
		int px = ( input.center[ 0 ] + input.offset[ 0 ] ) % kMapW;
		if ( px < 0 ) px += kMapW;
		const int py = input.center[ 1 ] + input.offset[ 1 ];
		if ( py >= 0 && py < kMapH ) {
			occ_pos = std::array< int, 2 >{ px, py };
		}
	}

	for ( int idx = 0; idx < out.search_positions; ++idx ) {
		int tx = input.center[ 0 ] + kSpiralOffsets[ static_cast< size_t >( idx ) ][ 0 ];
		const int ty = input.center[ 1 ] + kSpiralOffsets[ static_cast< size_t >( idx ) ][ 1 ];
		if ( input.wrap ) {
			tx %= kMapW;
			if ( tx < 0 ) tx += kMapW;
		}
		if ( tx >= 0 && tx < kMapW && ty >= 0 && ty < kMapH ) {
			out.tiles_visited.push_back( { tx, ty } );
			if ( occ_pos.has_value() && ( *occ_pos )[ 0 ] == tx && ( *occ_pos )[ 1 ] == ty ) {
				if ( input.occupant == BlastOccupant::Base ) {
					if ( input.owner != 1 ) {
						out.base_victim = input.owner;
					}
					out.next_action = BlastNextAction::BaseKill;
					out.target_slot = 0;
				}
				else {
					if ( input.owner != 1 ) {
						out.unit_victim = input.owner;
					}
					out.next_action = BlastNextAction::StackKill;
					out.target_slot = 0;
				}
				break;
			}
		}
	}

	return out;
}

inline PlanetaryAtrocityOutput EvaluatePlanetaryAtrocity( const PlanetaryAtrocityInput& input ) {
	if ( ( input.base_owner != -1 && ( input.base_owner < 1 || input.base_owner > 7 ) ) || ( input.unit_owner != -1 && ( input.unit_owner < 1 || input.unit_owner > 7 ) ) || input.prior_major < 0 || input.difficulty < 0 || input.difficulty > 5 ) {
		throw std::out_of_range( "Invalid planetary atrocity input" );
	}

	const int recipient = ( input.base_owner >= 0 ) ? input.base_owner : input.unit_owner;
	PlanetaryAtrocityOutput out{};
	out.dispatched_arguments = { 1, recipient };
	if ( recipient != -1 ) {
		out.diplomacy_after = AtrocityDiplomacySummary{
			.atrocities = 0,
			.blemishes = input.repealed ? 0 : 6,
			.major_atrocities = input.repealed ? input.prior_major : ( input.prior_major + 1 ),
			.notice_turns_slot = -1,
			.reputation = input.repealed ? 0 : 6,
			.sanctions = 0,
			.victim_agenda = 4,
			.victim_player_flags = 0u,
			.victim_status = 0xC0020u,
		};
	}
	return out;
}

inline CraterOutput EvaluateCrater( const CraterInput& input ) {
	constexpr int kMapW = 12;
	constexpr int kMapH = 8;
	if ( input.level < 0 || input.level > 6 || input.surrounding < 0 || input.surrounding > 6 || input.steps < 0 || input.steps > 4 || input.center[ 0 ] < 0 || input.center[ 0 ] >= kMapW || input.center[ 1 ] < 0 || input.center[ 1 ] >= kMapH || ( input.center[ 0 ] % 2 ) != ( input.center[ 1 ] % 2 ) ) {
		throw std::out_of_range( "Invalid crater input" );
	}

	struct Tile {
		int level = 0;
		int contour = 6;
		int rocky = 0;
		uint32_t items = 0;
		std::array< uint32_t, 7 > faction_items = { 0, 0, 0, 0, 0, 0, 0 };
		uint32_t landmark = 0;
	};

	const auto make_tile = []( const int lvl ) {
		const bool land = lvl >= 3;
		const uint32_t it = land ? 0x1010u : 0u;
		Tile t{};
		t.level = lvl;
		t.contour = lvl * 24 + 6;
		t.rocky = land ? 2 : 0;
		t.items = it;
		t.faction_items.fill( it );
		t.landmark = 0u;
		return t;
	};

	std::map< std::pair< int, int >, Tile > grid;
	std::map< std::pair< int, int >, Tile > init_grid;
	for ( int y = 0; y < kMapH; ++y ) {
		for ( int x = 0; x < kMapW; ++x ) {
			if ( ( x % 2 ) != ( y % 2 ) ) continue;
			const int lvl = ( x == input.center[ 0 ] && y == input.center[ 1 ] ) ? input.level : input.surrounding;
			const Tile t = make_tile( lvl );
			grid[ { x, y } ] = t;
			init_grid[ { x, y } ] = t;
		}
	}

	MsvcrtRng rng{ input.seed };
	uint32_t map_flags = 0u;

	const auto apply_lower_one = [ & ]( const int x, const int y ) {
		auto& t = grid.at( { x, y } );
		const int old_lvl = t.level;
		const int new_lvl = old_lvl - 1;
		t.level = new_lvl;
		map_flags |= 4u;
		if ( t.landmark != 0u ) {
			t.landmark |= 0xFF000000u;
		}
		if ( new_lvl < 3 ) {
			if ( old_lvl >= 3 ) {
				t.items = 0u;
				t.faction_items.fill( 0u );
			}
		}
		else if ( ( new_lvl == 3 || new_lvl == 4 ) && t.rocky > 0 ) {
			if ( rng.NextBounded( t.rocky + 1 ) != 0 ) {
				--t.rocky;
				t.landmark |= 0x400000u;
				map_flags |= 1u;
			}
		}
		t.contour = new_lvl * 24 + rng.NextBounded( 24 );
	};

	const auto lower_alt = [ & ]( const int cx, const int cy ) {
		if ( grid.at( { cx, cy } ).level <= 0 ) {
			return;
		}
		apply_lower_one( cx, cy );
		const int center_lvl = grid.at( { cx, cy } ).level;
		for ( int idx = 1; idx < 81; ++idx ) {
			const int ring = SpiralRingOfIndex( idx );
			int nx = cx + kSpiralOffsets[ static_cast< size_t >( idx ) ][ 0 ];
			const int ny = cy + kSpiralOffsets[ static_cast< size_t >( idx ) ][ 1 ];
			if ( input.wrap ) {
				nx %= kMapW;
				if ( nx < 0 ) nx += kMapW;
			}
			if ( nx >= 0 && nx < kMapW && ny >= 0 && ny < kMapH ) {
				while ( grid.at( { nx, ny } ).level > center_lvl + ring ) {
					apply_lower_one( nx, ny );
				}
			}
		}
	};

	CraterOutput out{};
	out.passes.reserve( static_cast< size_t >( input.steps ) );
	for ( int step = 0; step < input.steps; ++step ) {
		lower_alt( input.center[ 0 ], input.center[ 1 ] );
		const auto& ct = grid.at( { input.center[ 0 ], input.center[ 1 ] } );
		out.passes.push_back( CraterPassRecord{
			.level = ct.level,
			.contour = ct.contour,
			.seed = rng.state,
		} );
	}

	for ( int y = 0; y < kMapH; ++y ) {
		for ( int x = 0; x < kMapW; ++x ) {
			if ( ( x % 2 ) != ( y % 2 ) ) continue;
			const auto& t = grid.at( { x, y } );
			const auto& it = init_grid.at( { x, y } );
			CraterTileDelta delta{};
			delta.xy = { x, y };
			bool any = false;
			if ( t.contour != it.contour ) {
				delta.contour = t.contour;
				any = true;
			}
			if ( t.faction_items != it.faction_items ) {
				delta.faction_items = t.faction_items;
				any = true;
			}
			if ( t.items != it.items ) {
				delta.items = t.items;
				any = true;
			}
			if ( t.landmark != it.landmark ) {
				delta.landmark = t.landmark;
				any = true;
			}
			if ( t.level != it.level ) {
				delta.level = t.level;
				any = true;
			}
			if ( t.rocky != it.rocky ) {
				delta.rocky = t.rocky;
				any = true;
			}
			if ( any ) {
				out.changed_tiles.push_back( delta );
			}
		}
	}

	out.map_flags = map_flags;
	out.planet_busting_active = 1;
	out.seed = rng.state;
	return out;
}

}// namespace game::backend::combat
