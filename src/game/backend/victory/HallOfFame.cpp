#include "HallOfFame.h"

#include "config/Config.h"
#include "engine/Engine.h"
#include "game/backend/persistence/BrowserStorage.h"
#include "gse/Exception.h"
#include "gse/callable/Native.h"
#include "gse/value/Array.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"
#include "gse/value/Undefined.h"
#include "util/FinallyGuard.h"
#include "util/UUID.h"

#include <filesystem>
#include <fstream>
#include <yaml-cpp/yaml.h>

namespace game::backend::victory {
namespace fs = std::filesystem;
namespace {
fs::path Directory() { return fs::path( g_engine->GetConfig()->GetPrefix() ) / "hall-of-fame"; }
constexpr const char* names[] = { "faction", "leader", "people", "difficulty", "ending" };
constexpr const char* numbers[] = { "year", "score", "rating", "population", "technologies", "projects", "energy" };

// Publish each completed game separately so simultaneous games cannot overwrite
// one another. Enumeration ignores unfinished writes.
void Publish( const YAML::Node& record ) {
	const auto dir = Directory();
	fs::create_directories( dir );
	const auto id = util::UUID::Generate();
	const auto draft = dir / ( id + ".tmp" );
	util::FinallyGuard cleanup( [ & ]() { std::error_code ignored; fs::remove( draft, ignored ); } );
	std::ofstream out;
	out.exceptions( std::ios::badbit | std::ios::failbit );
	out.open( draft );
	out << YAML::Dump( record );
	out.close();
	fs::rename( draft, dir / ( id + ".yml" ) );
	persistence::SyncStorage();
}
}// namespace

gse::Value* WrapHallOfFame( GSE_CALLABLE ) {
	const gse::value::object_properties_t methods = {
		{ "record", NATIVE_CALL(){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( fields, 0, Object );
	YAML::Node record;
	for ( const auto* key : names ) {
		N_GETPROP( text, fields, key, String );
		if ( text.size() > 1024 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Score record field is too long" ); }
		record[ key ] = text;
	}
	for ( const auto* key : numbers ) {
		N_GETPROP( number, fields, key, Int );
		record[ key ] = number;
	}
	try {
		Publish( record );
	}
	catch ( const std::exception& e ) {
		GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
	}
	return VALUE( gse::value::Undefined );
} )
}// namespace game::backend::victory
,
	{ "list", NATIVE_CALL(){ N_EXPECT_ARGS( 0 );
gse::value::array_elements_t records;
try {
	const auto dir = Directory();
	if ( fs::exists( dir ) ) {
		for ( const auto& file : fs::directory_iterator( dir ) ) {
			if ( file.path().extension() != ".yml" || !file.is_regular_file() ) { continue; }
			const auto row = YAML::LoadFile( file.path().string() );
			gse::value::object_properties_t fields;
			for ( const auto* key : names ) { fields[ key ] = VALUE( gse::value::String, , row[ key ].as< std::string >() ); }
			for ( const auto* key : numbers ) { fields[ key ] = VALUE( gse::value::Int, , row[ key ].as< int64_t >() ); }
			records.push_back( VALUE( gse::value::Object, , ctx, si, ep, fields ) );
		}
	}
}
catch ( const std::exception& e ) {
	GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
}
return VALUE( gse::value::Array, , records );
} )
}
,
}
;
return VALUEEXT( gse::value::Object, GSE_CALL, methods );
}
}
