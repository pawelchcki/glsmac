#pragma once

#include <array>
#include <charconv>
#include <cstdint>
#include <string_view>

namespace game::backend::unit {

// Workshop definition identity encodes the immutable recipe. Decode once on
// creation (including load) so older catalogs and fleet upgrades use it too.
struct Abilities {
	int chassis = -1;
	int weapon = -1;
	uint32_t mask = 0;
	bool Has( unsigned index ) const { return index < 32 && ( mask & ( 1u << index ) ); }

	static Abilities FromDefinition( std::string_view id ) {
		if ( id == "UnityScoutChopper" ) { return { 6, 0 }; }
		if ( id == "SeaEscapePod" ) { return { 3, 17 }; }
		if ( id == "UnityGunship" ) { return { 3, 0 }; }
		if ( !id.starts_with( "WORKSHOP_" ) ) { return {}; }
		const auto first = id.find( '/' );
		if ( first == id.npos ) { return {}; }
		id.remove_prefix( first + 1 );
		std::array< int, 6 > fields{};
		for ( auto& field : fields ) {
			const auto end = id.find( '/' );
			auto token = id.substr( 0, end );
			const auto [ ptr, error ] = std::from_chars( token.data(), token.data() + token.size(), field );
			if ( token.empty() || error != std::errc{} || ptr != token.data() + token.size() ) { return {}; }
			id.remove_prefix( end == id.npos ? id.size() : end + 1 );
		}
		if ( !id.empty() && id != "colony" ) { return {}; }
		Abilities result{ fields[ 0 ], fields[ 1 ] };
		for ( const int ability : { fields[ 4 ], fields[ 5 ] } ) {
			if ( ability < -1 || ability > 31 ) { return {}; }
			if ( ability >= 0 ) { result.mask |= 1u << ability; }
		}
		return result;
	}
};

}// namespace game::backend::unit
