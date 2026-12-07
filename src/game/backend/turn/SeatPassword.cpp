#include "SeatPassword.h"

#include <array>
#include <bit>
#include <cstdint>
#include <random>
#include <stdexcept>

namespace game::backend::turn {
namespace {

// With a 16-byte salt and at most 64 password bytes the SHA3-256 input
// always fits in a single 136-byte rate block (FIPS 202).
std::string Digest( std::string_view input ) {
	using Lane = uint64_t;
	std::array< Lane, 25 > a{};
	auto absorb = [ & ]( size_t i, uint8_t c ) { a[ i / 8 ] ^= Lane( c ) << ( 8 * ( i % 8 ) ); };
	for ( size_t i = 0; i < input.size(); ++i ) { absorb( i, input[ i ] ); }
	absorb( input.size(), 0x06 );
	absorb( 135, 0x80 );
	uint8_t lfsr = 1;
	for ( int round = 0; round < 24; ++round ) {
		std::array< Lane, 5 > parity{};
		for ( int x = 0; x < 5; ++x ) {
			for ( int y = 0; y < 5; ++y ) { parity[ x ] ^= a[ x + 5 * y ]; }
		}
		for ( int x = 0; x < 5; ++x ) {
			const auto d = parity[ ( x + 4 ) % 5 ] ^ std::rotl( parity[ ( x + 1 ) % 5 ], 1 );
			for ( int y = 0; y < 5; ++y ) { a[ x + 5 * y ] ^= d; }
		}
		int x = 1, y = 0;
		Lane previous = a[ 1 ];
		for ( int t = 0; t < 24; ++t ) {
			const int next_y = ( 2 * x + 3 * y ) % 5;
			x = y;
			y = next_y;
			const Lane old = a[ x + 5 * y ];
			a[ x + 5 * y ] = std::rotl( previous, ( t + 1 ) * ( t + 2 ) / 2 );
			previous = old;
		}
		const auto b = a;
		for ( int i = 0; i < 25; ++i ) {
			const int row = i - i % 5;
			a[ i ] ^= ~b[ row + ( i + 1 ) % 5 ] & b[ row + ( i + 2 ) % 5 ];
		}
		for ( int j = 0; j < 7; ++j ) {
			if ( lfsr & 1 ) { a[ 0 ] ^= Lane( 1 ) << ( ( 1 << j ) - 1 ); }
			lfsr = uint8_t( lfsr << 1 ) ^ ( ( lfsr & 128 ) ? 0x71 : 0 );
		}
	}
	std::string bytes( 32, '\0' );
	for ( size_t i = 0; i < bytes.size(); ++i ) { bytes[ i ] = static_cast< char >( a[ i / 8 ] >> ( 8 * ( i % 8 ) ) ); }
	return bytes;
}

std::string Verifier( std::string_view salt, std::string_view password ) {
	std::string digest = Digest( std::string( salt ) + std::string( password ) );
	for ( int count = 1; count < 4096; ++count ) { digest = Digest( digest ); }
	return digest;
}
}// namespace

std::string SetSeatPassword( std::string_view password ) {
	if ( password.empty() ) { return {}; }
	if ( password.size() > 64 ) { throw std::invalid_argument( "Seat password exceeds the input limit" ); }
	std::string salt( 16, '\0' );
	std::random_device random;
	for ( auto& byte : salt ) { byte = static_cast< char >( random() ); }
	return salt + Verifier( salt, password );
}

bool CheckSeatPassword( std::string_view password, std::string_view record ) {
	if ( password.size() > 64 || record.size() != 48 ) { return false; }
	return Verifier( record.substr( 0, 16 ), password ) == record.substr( 16 );
}
}// namespace game::backend::turn
