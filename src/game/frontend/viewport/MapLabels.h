#pragma once

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <string_view>

namespace game::frontend::viewport {

// Half-open pixel rectangles relative to the projected tile center. The map
// uses two sizes of condensed lettering; magnifying terrain past standard
// zoom does not continue magnifying its captions.
using PixelBox = std::array< int, 4 >;

inline int MapLetterAdvance( char letter, bool small ) {
	switch ( std::toupper( static_cast< unsigned char >( letter ) ) ) {
		case 'I':
		case ' ':
			return 3;
		case '\'':
		case ':':
		case '.':
		case ',':
			return small ? 2 : 3;
		case '(':
		case ')':
			return small ? 3 : 4;
		case 'F':
		case 'E':
		case 'R':
			return small ? 5 : 6;
		case 'M':
		case 'W':
			return small ? 7 : 8;
		default:
			return small ? 6 : 7;
	}
}

inline PixelBox CaptionBox( int pitch, std::string_view text, bool production ) {
	if ( pitch <= 8 || text.empty() ) { return {}; }
	const bool small = pitch <= 64;
	int width = -1;// No inter-letter gap after the last glyph.
	for ( const char c : text ) { width += MapLetterAdvance( c, small ); }
	const int left = -( width + 1 ) / 2 + ( small ? 0 : 1 );
	const int top = 1 + 3 * pitch / 16 + ( production ? ( small ? 11 : 14 ) : 0 );
	return { left, top, left + width, top + ( small ? 9 : 11 ) };
}

// The lit Scout contracts at the smaller map pitches. Each measured sample
// defines a local sprite hotspot and extent, independent of camera or tile.
inline PixelBox ScoutHighlightBox( int pitch ) {
	if ( pitch <= 8 ) { return {}; }
	struct Sample {
		int pitch;
		PixelBox box;
	};
	constexpr Sample samples[] = {
		{ 8, {} },
		{ 64, { -8, -27, 1, -13 } },
		{ 88, { -11, -37, 2, -13 } },
		{ 96, { -9, -39, 4, -12 } },
		{ 112, { -13, -46, 2, -15 } },
		{ 200, { -22, -83, 5, -27 } },
	};
	for ( size_t i = 1; i < std::size( samples ); ++i ) {
		const auto& hi = samples[ i ];
		const auto& lo = samples[ i - 1 ];
		if ( pitch <= hi.pitch ) {
			PixelBox out;
			for ( size_t edge = 0; edge < out.size(); ++edge ) {
				out[ edge ] = lo.box[ edge ] + std::lround( float( pitch - lo.pitch ) * ( hi.box[ edge ] - lo.box[ edge ] ) / ( hi.pitch - lo.pitch ) );
			}
			return out;
		}
	}
	return samples[ std::size( samples ) - 1 ].box;
}

}// namespace game::frontend::viewport
