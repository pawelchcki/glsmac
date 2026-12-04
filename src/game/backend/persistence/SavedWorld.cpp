#include "SavedWorld.h"

#include "config/Config.h"
#include "engine/Engine.h"
#include "game/backend/Game.h"
#include "game/backend/faction/Faction.h"
#include "gse/value/Bool.h"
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

std::vector<std::string> SavedWorld::HotseatFiles() {
	std::vector<std::string> names;
	const auto directory = Directory();
	if ( !fs::exists( directory ) ) { return names; }
	for ( const auto& entry : fs::directory_iterator(directory) ) {
		if ( !entry.is_regular_file() ) { continue; }
		const auto name = entry.path().filename().string();
		try {
			if ( Filename(name) == name && !Read(directory, name).recipient.empty() ) { names.push_back(name); }
		} catch ( const std::exception& ) { /* Skip invalid or unrelated files. */ }
	}
	std::sort(names.begin(), names.end());
	return names;
}

SavedWorld SavedWorld::Capture( Game& game ) {
	std::lock_guard guard( game.m_startup_mutex );
	if ( !game.IsRunning() || !game.m_state || !( game.m_state->HasOfflineSinglePlayerRoster() || ( game.m_state->IsHotseat() && game.m_hotseat_covered ) ) || game.IsOpeningPending() ||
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
	if ( game.m_state->IsHotseat() ) {
		if ( game.GetPlayer()->IsTurnCompleted() ) { throw std::runtime_error( "Wait for the next local turn" ); }
		const auto* player = game.GetPlayer();
		const auto& identity = player->GetFaction()->GetIdentity();
		saved.recipient = identity[4] + " " + player->GetPlayerName() + " of the " + identity[2];
		saved.seat = game.GetSlotNum();
		saved.seat_passwords = game.m_hotseat_passwords;
		const auto* flag = game.CustomGet( "technologies_initialized" );
		saved.technologies_initialized = flag && flag->type == gse::VT_BOOL && static_cast<const gse::value::Bool*>(flag)->value;
		types::Buffer affairs;
		affairs.WriteString( game.m_diplomacy.Serialize().ToString() );
		affairs.WriteString( game.m_council.Serialize().ToString() );
		game.m_relationships.Write( affairs );
		saved.foreign_affairs = affairs.ToString();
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
	if ( !recipient.empty() ) {
		WriteWord( out, seat );
		WriteWord( out, recipient.size() );
		out.write( recipient.data(), recipient.size() );
		for ( const auto& verifier : seat_passwords ) {
			WriteWord( out, verifier.size() );
			out.write( verifier.data(), verifier.size() );
		}
		out.put( technologies_initialized ? 1 : 0 );
		WriteWord( out, foreign_affairs.size() );
		out.write( foreign_affairs.data(), foreign_affairs.size() );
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
	if ( in.tellg() != end ) {
		world.seat = ReadWord( in );
		const auto length = ReadWord( in );
		if ( world.seat > 1 || !length || length > 255 ) { throw std::runtime_error( "Invalid Hotseat recipient" ); }
		world.recipient.resize(length);
		in.read( world.recipient.data(), length );
		for ( auto& verifier : world.seat_passwords ) {
			const auto size = ReadWord( in );
			if ( size != 0 && size != 48 ) { throw std::runtime_error( "Invalid Hotseat protection" ); }
			verifier.resize(size);
			in.read( verifier.data(), size );
		}
		const auto initialized = in.get();
		if ( initialized != 0 && initialized != 1 ) { throw std::runtime_error( "Invalid Hotseat technology state" ); }
		world.technologies_initialized = initialized != 0;
		const auto size = ReadWord( in );
		if ( size == 0 || size != end - in.tellg() ) { throw std::runtime_error( "Invalid Hotseat diplomacy section" ); }
		world.foreign_affairs.resize( size );
		in.read( world.foreign_affairs.data(), size );
	}
	return world;
}
}
