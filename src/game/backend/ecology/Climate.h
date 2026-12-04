#pragma once

#include <algorithm>
#include <cstdint>
#include <stdexcept>

namespace game::backend::ecology {

// Sea level counts 50-metre steps relative to the original shoreline.
struct Climate {
	int64_t sea_level = 0;
	int64_t pending = 0;
	int64_t progress = 0;
	int64_t increment = 1;
	int64_t threshold = 20;
	int64_t sunspots = 0;
	int64_t last_turn = -1;

	bool operator==( const Climate& ) const = default;

	void Validate() const {
		if ( sea_level < INT32_MIN || sea_level > INT32_MAX || pending < -1 || pending > 1 || threshold < 1 || threshold > INT32_MAX || progress < 0 || progress >= threshold || increment < 1 || increment > INT32_MAX || sunspots < 0 || sunspots > INT32_MAX || last_turn < -1 || ( pending < 0 && sea_level == INT32_MIN ) || ( pending > 0 && sea_level == INT32_MAX ) ) {
			throw std::runtime_error( "Invalid planetary climate schedule" );
		}
	}

	// A snapshot may resume the same turn. Only a later turn advances the clocks.
	int Advance( const int64_t turn ) {
		if ( turn <= last_turn || ( !pending && !sunspots ) ) { return 0; }
		last_turn = turn;
		if ( sunspots > 0 ) { --sunspots; }
		if ( !pending ) { return 0; }
		progress += increment;
		if ( progress < threshold ) { return 0; }
		const int direction = static_cast< int >( pending );
		sea_level += direction;
		progress = 0;
		pending = 0;
		return direction;
	}
};

// Recover the contour relative to the old shoreline from a gameplay center.
// A negative depth belongs to the lower contour even for depths under 50 m.
constexpr int64_t RelativeContour( int64_t elevation ) {
	return elevation / 50 - ( elevation % 50 < 0 ? 1 : 0 );
}

// Both the map importer and climate updates use the same sub-contour offset.
constexpr int64_t DisplayElevation( int64_t contour, int64_t band, int64_t sea_level, int64_t x, int64_t y ) {
	return 50 * ( contour - 60 - sea_level ) + ( contour - sea_level <= band * 20 ? 10 : ( ( x * 113 + y * 217 + sea_level * 301 ) % 50 + 50 ) % 50 );
}

}// namespace game::backend::ecology
