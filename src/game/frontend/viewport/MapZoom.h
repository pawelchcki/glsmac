#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <optional>
#include <string_view>
#include <utility>

namespace game::frontend::viewport {

inline std::pair< std::size_t, std::size_t > WorldMapTile( float u, float v, std::size_t width, std::size_t height ) {
	const auto x = static_cast< std::size_t >( std::clamp( u * width, 0.0f, float( width - 1 ) ) );
	auto y = static_cast< std::size_t >( std::clamp( v * height, 0.0f, float( height - 1 ) ) );
	if ( ( x ^ y ) & 1 ) { y = y + 1 < height ? y + 1 : y - 1; }
	return { x, y };
}

// Scroll two tile pitches per step, wrapping longitude and retaining row parity at a pole.
inline std::pair< int, int > EdgeTarget( int x, int y, int dx, int dy, int width, int height ) {
	const int last = height - 1 - ( ( height - 1 - y ) & 1 );
	return { ( ( x + dx * 4 ) % width + width ) % width, std::clamp( y + dy * 4, y & 1, last ) };
}

// Number of half-tile steps from the viewport origin to its target.
inline std::pair< int, int > ViewSteps( int width, int height, int pitch ) {
	const int y = std::max( 0, height - 192 ) * 2 / pitch + 1;
	int x = width / pitch + 1;
	x += ( x ^ y ) & 1;
	return { x, y };
}

inline std::array< float, 4 > OverviewFrame( int width, int height, int pitch, int world_width, int world_height,
											 float target_x, float target_y ) {
	const auto [ columns, rows ] = ViewSteps( width, height, pitch );
	return { target_x - float( columns ) / world_width, target_y - float( rows ) / world_height,
			 ( std::ceil( 2.0f * width / pitch ) + 1 ) / world_width, 2.0f * rows / world_height };
}

// The map texture includes the two-pixel lower HUD rail. Wrapped X bounds
// are retained here so the painter can split a frame at the world seam.
inline std::array< int, 4 > FramePixels( int width, int height, float left, float top, float span_x, float span_y ) {
	// Normalized tile coordinates can round one ULP below an integral pixel.
	constexpr float pixel_epsilon = 0.0001f;
	const int x = int( std::floor( left * ( width + 1 ) - 1 + pixel_epsilon ) );
	const int y = int( std::floor( top * ( height + 1 ) - 1 + pixel_epsilon ) );
	return { x, std::max( 0, y ), x + int( std::round( span_x * ( width + 1 ) ) ),
			 std::min( height - 2, y + int( std::round( span_y * ( height + 1 ) ) ) ) };
}

// Relative zoom traverses even factors. The clean traces measure -14, -6,
// -2, 0, 2 and 16. The other entries interpolate on the eight-pixel grid.
class MapZoom {
public:
	bool Apply( std::string_view command ) {
		if ( command == "in" ) { m_level = std::min( 16, m_level + 2 ); }
		else if ( command == "out" ) { m_level = std::max( -14, m_level - 2 ); }
		else if ( command == "standard_in" ) { m_level = 0; }
		else if ( command == "standard_out" ) { m_level = -6; }
		else if ( command == "full_in" ) { m_level = 16; }
		else if ( command == "full_out" ) { m_level = -14; }
		else { return false; }
		return true;
	}

	int Pitch() const {
		constexpr std::array pitches{ 8, 24, 40, 48, 64, 72, 88, 96, 112, 128, 136, 152, 160, 176, 184, 200 };
		return pitches[ ( m_level + 14 ) / 2 ];
	}

	bool Overview() const { return m_level == -14; }
	int Level() const { return m_level; }

	struct TileTarget {
		int x, y;
	};
	void Focus( int x, int y ) { m_target = TileTarget{ x, y }; }
	void ClearTarget() { m_target.reset(); }
	const std::optional< TileTarget >& Target() const { return m_target; }

	struct CameraLayout {
		int left_tile, top_tile, origin_x, origin_y;
		float anchor_x, anchor_y;
	};

	CameraLayout Layout( int width, int height, int world_width, int world_height ) const {
		const int dx = Pitch() / 2;
		const int dy = Pitch() / 4;
		if ( Overview() && world_width > 0 && world_height > 0 ) {
			// A full-world view keeps its own projection origin while unit focus
			// stays at the zoom target. Longitude starts one pitch west of the
			// seam; latitude starts two pitches below the pole.
			const int west = world_width >= 2 ? -2 : 0;
			const int north = std::min( 4, std::max( 0, world_height - 1 ) & ~1 );
			const int x = ( width - world_width * dx ) / 2;
			const int y = ( height - 216 - ( world_height - 1 ) * dy ) / 2;
			// The renderer centers its single mesh on the mean tile coordinate.
			// Its GPU tile-ID pass uses this same camera matrix.
			return { ( world_width + west ) % world_width, north, x, y,
					 x + ( ( world_width - 1 ) / 2.0f - west ) * dx,
					 y + ( ( world_height - 1 ) / 2.0f - north ) * dy };
		}
		const auto [ columns, rows ] = ViewSteps( width, height, Pitch() );
		const auto target = m_target.value_or( TileTarget{} );
		return { target.x - columns, target.y - rows, 0, 0, float( columns * dx ), float( rows * dy ) };
	}

private:
	int m_level = 0;
	std::optional< TileTarget > m_target;
};

}// namespace game::frontend::viewport
