#include "MapFile.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <fstream>
#include <mutex>

#include "config/Config.h"
#include "engine/Engine.h"
#include "game/backend/Game.h"
#include "game/backend/State.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tiles.h"
#include "game/backend/persistence/BrowserStorage.h"
#include "game/backend/persistence/SavedWorld.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/String.h"
#include "resource/ResourceManager.h"
#include "util/FinallyGuard.h"

namespace game::backend::editor {
namespace fs = std::filesystem;
namespace {
fs::path Directory() { return fs::path( g_engine->GetConfig()->GetPrefix() ) / "maps"; }

std::string Lower( std::string input ) {
	for ( auto& c : input ) { c = static_cast< char >( std::tolower( static_cast< unsigned char >( c ) ) ); }
	return input;
}
std::string Filename( std::string name ) {
	if ( name.empty() || name.front() == '.' || name.back() == ' ' || name.find_first_of( "/\\:*?\"<>|" ) != std::string::npos || std::ranges::any_of( name, []( unsigned char c ) { return c < 32 || c == 127; } ) ) {
		throw std::runtime_error( "Enter a map filename without a directory" );
	}
	if ( !fs::path( name ).has_extension() ) { name += ".MP"; }
	if ( Lower( fs::path( name ).extension().string() ) != ".mp" ) { throw std::runtime_error( "Expected a .MP map filename" ); }
	return name;
}

// Inverse of the supported fields of map::smac::Parse. The original format
// quantizes height into 50-m contours, and stores coast class independently.
std::vector< uint8_t > Encode( const map::tile::Tiles& terrain ) {
	const auto width = terrain.GetWidth(), height = terrain.GetHeight();
	if ( width < 2 || height < 2 || width > 4096 || height > 4096 || ( width & 1 ) || ( height & 1 ) ) { throw std::runtime_error( "Unsupported map dimensions" ); }
	const uint32_t count = width / 2 * height;
	const uint32_t aw = ( width + 4 ) / 5, ah = ( height + 4 ) / 5, abstract = ( aw + 1 ) / 2 * ah;
	constexpr size_t header = 15, offset = header + 0xaa4, record = 44;
	std::vector< uint8_t > bytes( offset + size_t( count ) * record + abstract );
	constexpr std::array< uint8_t, 11 > signature = { 'T', 'E', 'R', 'R', 'A', 'N', 'M', 'A', 'P', 0, 0x1a };
	std::ranges::copy( signature, bytes.begin() );
	const auto word = [ & ]( size_t pos, uint32_t v ) { for ( int shift = 0; shift < 32; shift += 8 ) { bytes[pos++] = uint8_t( v >> shift ); } };
	word( 11, 5 );
	word( header, width );
	word( header + 4, height );
	word( header + 12, terrain.climate.sea_level );
	word( header + 20, count );
	word( header + 0xa24, aw );
	word( header + 0xa28, ah );
	word( header + 0xa2c, abstract );
	constexpr std::array< uint32_t, 13 > enhancement_bits{ 0x4, 0x8, 0x200000, 0x8000, 0x80000, 0x40, 0x10, 0x400000, 0x800000, 0x1000000, 0x80000000, 0x800, 0x40000 };
	constexpr std::array< uint32_t, 16 > landmark_bits{ 0, 0, 0, 4, 8, 0x400, 0, 2, 0x100, 1, 0x8000, 0, 0, 0, 0x40, 0x10 };
	for ( uint32_t y = 0; y < height; ++y ) {
		for ( uint32_t x = y & 1; x < width; x += 2 ) {
			const auto& tile = terrain.AtConst( x, y );
			const size_t pos = offset + size_t( y * ( width / 2 ) + x / 2 ) * record;
			const auto contour = 60 + ecology::RelativeContour( *tile.elevation.center );
			const int band = tile.is_water_tile ? std::clamp< int64_t >( contour / 20, 0, 2 ) : std::clamp< int64_t >( contour / 20, 3, 7 );
			bytes[ pos ] = uint8_t( ( band << 5 ) | ( ( std::clamp< int >( tile.moisture, 1, 3 ) - 1 ) << 3 ) );
			bytes[ pos + 1 ] = uint8_t( std::clamp< int64_t >( contour + terrain.climate.sea_level, 0, 255 ) );
			bytes[ pos + 5 ] = uint8_t( ( std::clamp< int >( tile.rockiness, 1, 3 ) - 1 ) << 6 );
			uint32_t items = 0, landmarks = 0;
			if ( tile.features & 1 ) { items |= 0x80; }
			if ( tile.features & 2 ) { items |= 0x2000; }
			if ( tile.features & 4 ) { items |= 0x20; }
			if ( tile.features & 64 ) { items |= 0x10000000; }
			if ( tile.bonus ) { items |= 0x20000400 | ( tile.bonus == 2 ? 0x10000 : tile.bonus == 3 ? 0x20000
																									: 0 ); }
			for ( size_t b = 0; b < enhancement_bits.size(); ++b ) {
				if ( tile.terraforming & ( 1u << b ) ) { items |= enhancement_bits[ b ]; }
			}
			for ( size_t b = 0; b < landmark_bits.size(); ++b ) {
				if ( tile.features & ( 1u << b ) ) { landmarks |= landmark_bits[ b ]; }
			}
			word( pos + 8, items );
			word( pos + 12, landmarks );
		}
	}
	return bytes;
}

std::string Save( const map::tile::Tiles& tiles, const std::string& input, bool replace ) {
	static std::mutex writes;
	std::lock_guard lock( writes );
	const auto name = Filename( input );
	auto dir = Directory();
	fs::create_directories( dir );
	auto dest = dir / name;
	for ( const auto& file : fs::directory_iterator( dir ) ) {
		if ( Lower( file.path().filename().string() ) == Lower( name ) ) {
			dest = file.path();
			break;
		}
	}
	if ( !replace && fs::exists( dest ) ) { throw std::runtime_error( "Map already exists" ); }
	const auto bytes = Encode( tiles );
	fs::path staging;
	for ( size_t i = 0;; ++i ) {
		staging = dir / ( ".map-writing-" + std::to_string( i ) );
		if ( fs::create_directory( staging ) ) { break; }
	}
	const auto temp = staging / "map";
	util::FinallyGuard cleanup( [ & ]() { std::error_code ec; fs::remove(temp,ec); fs::remove(staging,ec); } );
	std::ofstream out;
	out.exceptions( std::ios::badbit | std::ios::failbit );
	out.open( temp, std::ios::binary );
	out.write( reinterpret_cast< const char* >( bytes.data() ), bytes.size() );
	out.close();
	fs::rename( temp, dest );
	persistence::SyncStorage();
	return dest.filename().string();
}
}// namespace
std::map< std::string, fs::path > MapFiles() {
	std::map< std::string, fs::path > paths;
	if ( auto* rm = g_engine->GetResourceManager() ) {
		for ( const auto& [ name, path ] : rm->GetMapFiles() ) { paths[ Lower( name ) ] = path; }
	}
	const auto dir = Directory();
	if ( fs::is_directory( dir ) ) {
		for ( const auto& file : fs::directory_iterator( dir ) ) {
			if ( file.is_regular_file() && Lower( file.path().extension().string() ) == ".mp" ) { paths[ Lower( file.path().filename().string() ) ] = file.path(); }
		}
	}
	std::map< std::string, fs::path > names;
	for ( const auto& [ _, path ] : paths ) { names[ path.filename().string() ] = path; }
	return names;
}
}// namespace game::backend::editor

namespace game::backend {
persistence::SavedWorld persistence::SavedWorld::WithMap( Game& game, const std::string& path ) {
	std::lock_guard lock( game.m_startup_mutex );
	auto saved = Capture( game );
	map::Map terrain( &game, false );
	if ( terrain.LoadFromFile( path ) != map::Map::EC_NONE ) { throw std::runtime_error( "Could not read the selected map" ); }
	saved.terrain = terrain.GetTilesPtr()->Serialize().ToString();
	types::Buffer units, bases;
	game.m_um->Serialize( units, false );
	game.m_bm->Serialize( bases, false );
	saved.units = units.ToString();
	saved.bases = bases.ToString();
	auto diplomacy = game.m_diplomacy;
	diplomacy.knowledge = {};
	saved.diplomacy = diplomacy.Serialize().ToString();
	saved.shared_tiles.clear();
	saved.campaign.clear();
	saved.victory.clear();
	return saved;
}
void Game::BindEditorMaps( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	properties.insert({
		{ "editor_maps", NATIVE_CALL() {
			N_EXPECT_ARGS(0); gse::value::array_elements_t names;
			try {
		for ( const auto& [ name, _ ] : editor::MapFiles() ) { names.push_back( VALUE( gse::value::String, , name ) ); } }
			catch ( const std::exception& e ) {
		GSE_ERROR( gse::EC.GAME_ERROR, e.what() ); }
			return VALUE(gse::value::Array,,names);
})
}// namespace game::backend
,
	{ "save_editor_map", NATIVE_CALL( this ){ N_EXPECT_ARGS( 2 );
N_GETVALUE( name, 0, String );
N_GETVALUE( replace, 1, Bool );
std::lock_guard lock( m_startup_mutex );
if ( !IsRunning() || !m_state || !m_state->HasOfflineSinglePlayerRoster() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Map editing requires a local single-player world" ); }
try {
	const auto filename = editor::Save( *m_map->GetTilesPtr(), name, replace );
	return VALUE( gse::value::String, , filename );
}
catch ( const std::exception& e ) {
	GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
}
})
}
,
});
}
}
