#include "SavedWorld.h"

#include "config/Config.h"
#include "engine/Engine.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/Random.h"
#include "game/backend/State.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tiles.h"
#include "game/backend/resource/ResourceManager.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/technology/Serialization.h"
#include "game/backend/unit/UnitManager.h"
#include "util/FinallyGuard.h"

#include <algorithm>
#include <fstream>
#include <limits>
#include <mutex>

namespace game::backend::persistence {
namespace fs = std::filesystem;
namespace {
constexpr std::string_view MAGIC = "GLSMAC world save v1\n";
constexpr std::array sections{
	&SavedWorld::difficulty, &SavedWorld::state, &SavedWorld::local_settings, &SavedWorld::slots, &SavedWorld::terrain,
	&SavedWorld::resources, &SavedWorld::units, &SavedWorld::bases, &SavedWorld::technologies, &SavedWorld::research
};
std::mutex files;

void WriteWord( std::ostream& out, uint32_t value ) {
	for ( unsigned int i = 0; i < 4; ++i ) { out.put( static_cast< char >( value >> ( 8 * i ) ) ); }
}
uint32_t ReadWord( std::istream& in ) {
	uint32_t value = 0;
	for ( unsigned int i = 0; i < 4; ++i ) { value |= static_cast< uint32_t >( in.get() ) << ( 8 * i ); }
	return value;
}
}

std::string SavedWorld::Filename( std::string name ) {
	if ( name.empty() || name.front() == '.' || name.back() == ' ' || name.find_first_of( "/\\:*?\"<>|" ) != std::string::npos ||
		std::any_of( name.begin(), name.end(), []( unsigned char c ){ return c < 32 || c == 127; } ) ) {
		throw std::runtime_error( "Enter a save filename without a directory" );
	}
	auto extension = fs::path( name ).extension().string();
	if ( extension.empty() ) { name += ".SAV"; }
	else {
		for ( auto& c : extension ) { if ( c >= 'A' && c <= 'Z' ) { c += 'a' - 'A'; } }
		if ( extension != ".sav" ) { throw std::runtime_error( "A saved game needs a .SAV extension" ); }
	}
	return name;
}

fs::path SavedWorld::Directory() { return fs::path( g_engine->GetConfig()->GetPrefix() ) / "saves"; }
bool SavedWorld::Exists( const fs::path& directory, const std::string& filename ) {
	return fs::is_regular_file( directory / Filename( filename ) );
}

SavedWorld SavedWorld::Capture( Game& game ) {
	std::lock_guard guard( game.m_startup_mutex );
	if ( !game.IsRunning() || !game.m_state || !game.m_state->HasOfflineSinglePlayerRoster() || game.IsOpeningPending() ||
		game.GetTurnId() == 0 || game.GetTurnId() > std::numeric_limits< uint32_t >::max() - 2100 ) {
		throw std::runtime_error( "Saving requires a running offline single-player game" );
	}
	std::lock_guard pending( game.m_pending_events_mutex );
	if ( !game.m_pending_events.empty() || !game.m_processing_event_batches.empty() || game.m_rw_counter ) {
		throw std::runtime_error( "Wait for pending actions before saving" );
	}
	SavedWorld saved;
	for ( const auto& slot : game.m_state->m_slots->GetSlots() ) {
		if ( game.m_um->HasPendingMovement( slot.GetIndex() ) ) { throw std::runtime_error( "Wait for moving units before saving" ); }
		saved.completed.at( slot.GetIndex() ) = slot.GetPlayer()->IsTurnCompleted();
	}
	saved.turn = game.GetTurnId();
	saved.random = game.GetRandom()->GetState();
	saved.difficulty = game.GetPlayer()->GetDifficultyLevel();
	saved.state = game.m_state->Serialize().ToString();
	saved.local_settings = game.m_state->m_settings.local.Serialize().ToString();
	saved.slots = game.m_state->m_slots->Serialize().ToString();
	saved.terrain = game.m_map->GetTilesPtr()->Serialize().ToString();
	types::Buffer resources, units, bases, technologies;
	game.m_rm->Serialize( resources ); game.m_um->Serialize( units ); game.m_bm->Serialize( bases );
	technology::SerializeTable( game.m_technologies, technologies );
	saved.resources = resources.ToString(); saved.units = units.ToString(); saved.bases = bases.ToString();
	saved.technologies = technologies.ToString(); saved.research = game.m_research.Serialize().ToString();
	return saved;
}

void SavedWorld::Write( const fs::path& directory, const std::string& filename, bool overwrite ) const {
	const auto destination = directory / Filename( filename );
	std::lock_guard guard( files );
	fs::create_directories( directory );
	if ( !overwrite && fs::exists( destination ) ) { throw std::runtime_error( "Save already exists" ); }

	// A temporary directory reserves a unique name even across processes.
	fs::path staging;
	for ( unsigned int i = 0; ; ++i ) {
		staging = directory / ( ".writing-" + std::to_string( i ) );
		if ( fs::create_directory( staging ) ) { break; }
	}
	const auto temporary = staging / "world";
	util::FinallyGuard cleanup( [&](){
		std::error_code ignored;
		fs::remove( temporary, ignored ); fs::remove( staging, ignored );
	} );
	std::ofstream out;
	out.exceptions( std::ios::badbit | std::ios::failbit );
	out.open( temporary, std::ios::binary );
	out.write( MAGIC.data(), MAGIC.size() );
	WriteWord( out, turn ); WriteWord( out, random.a ); WriteWord( out, random.b ); WriteWord( out, random.c ); WriteWord( out, random.d );
	for ( bool done : completed ) { out.put( done ? 1 : 0 ); }
	for ( auto member : sections ) {
		const auto& section = this->*member;
		if ( section.size() > std::numeric_limits< uint32_t >::max() ) { throw std::runtime_error( "Saved game section exceeds format capacity" ); }
		WriteWord( out, section.size() ); out.write( section.data(), section.size() );
	}
	out.close();
	fs::rename( temporary, destination );
}

SavedWorld SavedWorld::Read( const fs::path& directory, const std::string& filename ) {
	const auto path = directory / Filename( filename );
	std::lock_guard guard( files );
	std::ifstream in;
	in.exceptions( std::ios::failbit | std::ios::badbit );
	in.open( path, std::ios::binary | std::ios::ate );
	const auto end = in.tellg(); in.seekg( 0 );
	std::string magic( MAGIC.size(), '\0' );
	in.read( magic.data(), magic.size() );
	if ( magic != MAGIC ) { throw std::runtime_error( "Unsupported saved game format" ); }
	SavedWorld world;
	world.turn = ReadWord( in );
	if ( !world.turn || world.turn > std::numeric_limits< uint32_t >::max() - 2100 ) { throw std::runtime_error( "Invalid saved game turn" ); }
	world.random = { ReadWord( in ), ReadWord( in ), ReadWord( in ), ReadWord( in ) };
	for ( auto& done : world.completed ) {
		const int bit = in.get();
		if ( bit != 0 && bit != 1 ) { throw std::runtime_error( "Invalid saved turn state" ); }
		done = bit != 0;
	}
	for ( auto member : sections ) {
		const auto size = ReadWord( in );
		if ( !size || static_cast< uint64_t >( end - in.tellg() ) < size ) { throw std::runtime_error( "Invalid saved game section length" ); }
		auto& section = world.*member;
		section.resize( size ); in.read( section.data(), size );
	}
	if ( in.tellg() != end ) { throw std::runtime_error( "Unexpected data after saved game" ); }
	return world;
}
}
