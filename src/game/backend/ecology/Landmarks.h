#pragma once

#include <algorithm>
#include <map>
#include <stdexcept>
#include <string>

#include "types/Buffer.h"

namespace game::backend::ecology {

// Player-authored labels are independent of tile feature bits and elevation.
class Landmarks {
public:
	static bool ValidName( const std::string& name ) {
		return name.size() <= 128 && std::none_of( name.begin(), name.end(), []( unsigned char c ) { return c < 32 || c >= 127; } );
	}

	std::string Get( int64_t index ) const {
		auto it = names.find( index );
		return it == names.end() ? std::string{} : it->second;
	}

	void Replace( int64_t index, const std::string& previous, const std::string& next ) {
		if ( !ValidName( next ) || Get( index ) != previous ) { throw std::invalid_argument( "Invalid or stale landmark name" ); }
		if ( next.empty() ) { names.erase( index ); }
		else { names.insert_or_assign( index, next ); }
	}

	void Write( types::Buffer& buffer ) const {
		if ( names.empty() ) { return; }
		buffer.WriteString( "landmarks-v1" );
		buffer.WriteInt( names.size() );
		for ( const auto& [ index, name ] : names ) {
			buffer.WriteInt( index );
			buffer.WriteString( name );
		}
	}

	void Read( types::Buffer& buffer, int64_t tile_count ) {
		const int64_t count = buffer.ReadInt();
		if ( count < 0 || count > tile_count ) { throw std::runtime_error( "Invalid map landmark count" ); }
		decltype( names ) restored;
		for ( int64_t i = 0; i < count; ++i ) {
			const auto index = buffer.ReadInt();
			const auto name = buffer.ReadString();
			if ( index < 0 || index >= tile_count || name.empty() || !ValidName( name ) || !restored.emplace( index, name ).second ) {
				throw std::runtime_error( "Invalid map landmark record" );
			}
		}
		names.swap( restored );
	}

private:
	std::map< int64_t, std::string > names;
};

}// namespace game::backend::ecology
