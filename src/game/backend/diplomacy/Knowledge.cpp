#include "World.h"
#include <cstdlib>
#include <stdexcept>

namespace game::backend::diplomacy {

unsigned Knowledge::Mask( int x, int y, int width, int height ) const {
	if ( x < 0 || y < 0 || x >= width || y >= height || ( x ^ y ) % 2 ) {
		throw std::invalid_argument( "Invalid map knowledge coordinate" );
	}
	return masks.empty() ? 0 : static_cast< unsigned char >( masks.at( size_t( y ) * ( width / 2 ) + x / 2 ) );
}

void Knowledge::CollectKnownTiles( int owner, std::set< int64_t >& tiles ) const {
	for ( size_t index = 0; index < masks.size(); ++index ) {
		if ( static_cast< unsigned char >( masks[ index ] ) & ( 2u << owner ) ) { tiles.insert( index ); }
	}
}

void Knowledge::SeeTile( int owner, int x, int y, int width, int height ) {
	if ( masks.empty() ) { masks.resize( size_t( width / 2 ) * height ); }
	masks.at( size_t( y ) * ( width / 2 ) + x / 2 ) |= 2u << owner;
}

void Knowledge::Reveal( int owner, int x, int y, int width, int height, bool city, bool radar ) {
	if ( owner < 0 || owner >= 7 || width < 2 || width % 2 || height < 1 ) { return; }
	const int radius = radar ? 4 : ( city ? 3 : 2 );
	for ( int dy = -radius; dy <= radius; ++dy ) {
		const int row = y + dy;
		if ( row < 0 || row >= height ) { continue; }
		for ( int dx = -radius; dx <= radius; ++dx ) {
			if ( ( dx + dy ) % 2 || std::abs( dx ) + std::abs( dy ) > ( city || radar ? 4 : 2 ) ) { continue; }
			const auto col = ( ( x + dx ) % width + width ) % width;
			SeeTile( owner, col, row, width, height );
		}
	}
}

void Knowledge::Exchange( int a, int b ) {
	const unsigned pair = ( 2u << a ) | ( 2u << b );
	for ( char& mask : masks ) {
		if ( static_cast< unsigned char >( mask ) & pair ) { mask |= pair; }
	}
	// The recipient first learns the sender, then sends its updated map back.
	traded[ b ] |= traded[ a ] | ( 2u << a );
	traded[ a ] |= traded[ b ] | ( 2u << b );
}

types::Buffer Knowledge::Serialize() const {
	types::Buffer out;
	out.WriteString( masks );
	for ( auto mask : traded ) { out.WriteInt( mask ); }
	return out;
}

void Knowledge::Deserialize( types::Buffer data, int width, int height ) {
	Knowledge next;
	next.masks = data.ReadString();
	if ( !next.masks.empty() && next.masks.size() != size_t( width / 2 ) * height ) {
		throw std::invalid_argument( "Diplomatic map knowledge does not match world dimensions" );
	}
	for ( unsigned& mask : next.traded ) {
		const auto value = data.ReadInt();
		if ( value < 0 || value > 254 || value % 2 ) { throw std::invalid_argument( "Invalid traded map mask" ); }
		mask = value;
	}
	if ( data.lenr != data.lenw ) { throw std::invalid_argument( "Trailing map knowledge" ); }
	*this = std::move( next );
}

}// namespace game::backend::diplomacy
