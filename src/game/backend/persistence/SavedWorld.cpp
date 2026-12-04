#include "SavedWorld.h"
#include "BrowserStorage.h"

#if defined( __EMSCRIPTEN__ ) && defined( __EMSCRIPTEN_PTHREADS__ )
#include <atomic>
#include <emscripten/emscripten.h>
#include <emscripten/threading.h>
#endif

#include "config/Config.h"
#include "engine/Engine.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/Random.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tiles.h"
#include "game/backend/resource/ResourceManager.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/technology/Serialization.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/Float.h"
#include "gse/value/Int.h"
#include "gse/value/Null.h"
#include "gse/value/String.h"
#include "gse/value/Undefined.h"
#include "util/FinallyGuard.h"

#include <algorithm>
#include <bit>
#include <fstream>
#include <limits>
#include <mutex>

namespace game::backend::persistence {
namespace fs = std::filesystem;
namespace {
constexpr std::string_view LEGACY = "GLSMAC world save v1\n";
constexpr std::string_view MAGIC = "GLSMAC world save v2\n";
constexpr auto SLOT1 = "Alpha Centauri Autosave 1.SAV";
constexpr auto SLOT2 = "Alpha Centauri Autosave 2.SAV";
constexpr std::array sections{
	&SavedWorld::difficulty, &SavedWorld::state, &SavedWorld::local_settings, &SavedWorld::slots, &SavedWorld::terrain,
	&SavedWorld::resources, &SavedWorld::units, &SavedWorld::bases, &SavedWorld::technologies, &SavedWorld::research };
constexpr std::array extension_sections{ &SavedWorld::leader, &SavedWorld::diplomacy, &SavedWorld::council,
										 &SavedWorld::shared_tiles, &SavedWorld::scenario_settings, &SavedWorld::victory };
std::recursive_mutex files;
std::string Extension( SavedWorld::Kind kind ) { return kind == SavedWorld::Kind::Scenario ? ".SC" : ".SAV"; }

class StagingDirectory {
public:
	explicit StagingDirectory( const fs::path& directory ) {
		fs::create_directories( directory );
		for ( size_t i = 0;; ++i ) {
			path = directory / ( ".writing-" + std::to_string( i ) );
			if ( fs::create_directory( path ) ) { break; }
		}
	}
	~StagingDirectory() {
		std::error_code ignored;
		fs::remove_all( path, ignored );
	}
	fs::path path;
};
bool IsCampaignMarker( std::string_view key ) {
	constexpr std::array names{ "resume_unit", "resume_tile_x", "resume_tile_y", "replay_history", "combat_encounter", "combat_odds", "first_battle", "probe_operation",
								"computer_production_next_receipt", "starvation_request_token", "technologies_initialized" };
	constexpr std::array prefixes{ "eliminated_", "stockpile_income_", "military_losses_", "battle_spotted_", "probe_thefts_", "computer_battle_turn_",
								   "colony_order_", "computer_production_turn_", "editor_tech_", "joint_attack_counter_" };
	return std::ranges::find( names, key ) != names.end() || std::ranges::any_of( prefixes, [ & ]( auto prefix ) { return key.starts_with( prefix ); } );
}
void WriteCampaignValue( types::Buffer& bytes, gse::Value* value, unsigned int depth = 0 ) {
	if ( !value || depth > 64 ) { throw std::runtime_error( "Invalid campaign state nesting" ); }
	// GSE array elements and object fields can still refer to the source
	// expression. Persist the current data without saving an object handle.
	if ( value->type == gse::VT_ARRAYREF || value->type == gse::VT_OBJECTREF || value->type == gse::VT_VALUEREF ) {
		WriteCampaignValue( bytes, value->Deref(), depth + 1 );
		return;
	}
	if ( value->type == gse::VT_ARRAY ) {
		const auto& values = static_cast< gse::value::Array* >( value )->value;
		bytes.WriteInt( value->type );
		bytes.WriteInt( values.size() );
		for ( auto* item : values ) { WriteCampaignValue( bytes, item, depth + 1 ); }
	}
	else if ( value->type == gse::VT_OBJECT ) {
		auto* object = static_cast< gse::value::Object* >( value );
		if ( !object->object_class.empty() || object->wrapobj || object->wrapsetter ) { throw std::runtime_error( "Expected plain campaign data" ); }
		bytes.WriteInt( value->type );
		bytes.WriteString( "" );
		bytes.WriteInt( object->value.size() );
		for ( const auto& [ key, item ] : object->value ) {
			bytes.WriteString( key );
			WriteCampaignValue( bytes, item, depth + 1 );
		}
	}
	else { gse::Value::Serialize( &bytes, value ); }
}
size_t ReadCount( types::Buffer& bytes ) {
	const auto count = bytes.ReadInt();
	if ( count < 0 || count > ( bytes.lenw - bytes.lenr ) / 14 ) { throw std::runtime_error( "Invalid campaign state count" ); }
	return static_cast< size_t >( count );
}
gse::Value* ReadCampaignValue( GSE_CALLABLE, types::Buffer& bytes, unsigned int depth = 0 ) {
	if ( depth > 64 ) { throw std::runtime_error( "Campaign state nested too deeply" ); }
	switch ( bytes.ReadInt() ) {
		case gse::VT_UNDEFINED:
			return VALUE( gse::value::Undefined );
		case gse::VT_NULL:
			return VALUE( gse::value::Null );
		case gse::VT_BOOL:
			return VALUE( gse::value::Bool, , bytes.ReadBool() );
		case gse::VT_INT:
			return VALUE( gse::value::Int, , bytes.ReadInt() );
		case gse::VT_FLOAT:
			return VALUE( gse::value::Float, , bytes.ReadFloat() );
		case gse::VT_STRING:
			return VALUE( gse::value::String, , bytes.ReadString() );
		case gse::VT_ARRAY: {
			const auto count = ReadCount( bytes );
			gse::value::array_elements_t values;
			values.reserve( count );
			for ( size_t i = 0; i < count; ++i ) { values.push_back( ReadCampaignValue( GSE_CALL, bytes, depth + 1 ) ); }
			return VALUE( gse::value::Array, , values );
		}
		case gse::VT_OBJECT: {
			if ( !bytes.ReadString().empty() ) { throw std::runtime_error( "Expected plain campaign data" ); }
			const auto count = ReadCount( bytes );
			gse::value::object_properties_t fields;
			for ( size_t i = 0; i < count; ++i ) {
				const auto name = bytes.ReadString();
				if ( !fields.emplace( name, ReadCampaignValue( GSE_CALL, bytes, depth + 1 ) ).second ) {
					throw std::runtime_error( "Duplicate campaign state field" );
				}
			}
			return VALUEEXT( gse::value::Object, GSE_CALL, fields );
		}
		default:
			throw std::runtime_error( "Invalid campaign state value" );
	}
}
void WriteWord( std::ostream& out, uint32_t value ) {
	for ( unsigned int i = 0; i < 4; ++i ) { out.put( static_cast< char >( value >> ( 8 * i ) ) ); }
}
uint32_t ReadWord( std::istream& in ) {
	uint32_t value = 0;
	for ( unsigned int i = 0; i < 4; ++i ) { value |= static_cast< uint32_t >( in.get() ) << ( 8 * i ); }
	return value;
}
}// namespace

void SyncStorage() {
#if defined( __EMSCRIPTEN__ ) && defined( __EMSCRIPTEN_PTHREADS__ )
	// Node fixture workers use MEMFS. Browser application main runs on a worker
	// and can wait while IndexedDB's callbacks run on the browser thread.
	// clang-format off
	const bool mounted = MAIN_THREAD_EM_ASM_INT( {
		if ( typeof indexedDB === 'undefined' || !Module[ 'FS' ] || !Module[ 'IDBFS' ] ) return 0;
		try {
			return Module[ 'FS' ].lookupPath( '/persist' ).node.mount.type === Module[ 'IDBFS' ];
		}
		catch ( error ) {
			return 0;
		}
	} );
	// clang-format on
	if ( !mounted ) { return; }
	if ( emscripten_is_main_browser_thread() ) { throw std::runtime_error( "Save must be issued on the game worker" ); }
	std::atomic< int32_t > status = 0;
	MAIN_THREAD_ASYNC_EM_ASM( {
		const address = $0 >> 2;
		const finish = (error) => {
			Atomics.store(HEAP32, address, error ? -1 : 1);
			Atomics.notify(HEAP32, address);
		};
		try { Module['FS'].syncfs(false, finish); } catch (error) { finish(error); } }, &status );
	while ( status.load( std::memory_order_acquire ) == 0 ) {
		emscripten_futex_wait( &status, 0, std::numeric_limits< double >::infinity() );
	}
	if ( status.load() < 0 ) { throw std::runtime_error( "Could not commit files to browser storage" ); }
#endif
}

std::string SavedWorld::Filename( std::string name, Kind kind ) {
	if ( name.empty() || name.front() == '.' || name.back() == ' ' || name.find_first_of( "/\\:*?\"<>|" ) != std::string::npos || std::any_of( name.begin(), name.end(), []( unsigned char c ) { return c < 32 || c == 127; } ) ) {
		throw std::runtime_error( "Enter a save filename without a directory" );
	}
	auto extension = fs::path( name ).extension().string();
	const auto expected = Extension( kind );
	if ( extension.empty() ) { name += expected; }
	else {
		for ( auto& c : extension ) {
			if ( c >= 'a' && c <= 'z' ) { c -= 'a' - 'A'; }
		}
		if ( extension != expected ) { throw std::runtime_error( "Expected file extension " + expected ); }
	}
	return name;
}

fs::path SavedWorld::Directory( Kind kind ) {
	const fs::path prefix( g_engine->GetConfig()->GetPrefix() );
	if ( kind == Kind::Scenario ) { return prefix / "scenarios"; }
	return kind == Kind::Automatic ? prefix / "saves" / "auto" : prefix / "saves";
}

std::vector< std::string > SavedWorld::List( Kind kind ) {
	std::lock_guard guard( files );
	std::vector< std::string > result;
	const auto directory = Directory( kind );
	if ( fs::is_directory( directory ) ) {
		for ( const auto& file : fs::directory_iterator( directory ) ) {
			const auto name = file.path().filename().string();
			if ( file.is_regular_file() ) {
				try {
					if ( Filename( name, kind ) == name ) { result.push_back( name ); }
				}
				catch ( const std::runtime_error& ) { /* Unrelated file. */
				}
			}
		}
	}
	std::sort( result.begin(), result.end() );
	return result;
}
bool SavedWorld::Exists( const fs::path& directory, const std::string& filename ) {
	return fs::is_regular_file( directory / Filename( filename ) );
}

std::vector< std::string > SavedWorld::HotseatFiles() {
	std::vector< std::string > names;
	const auto directory = Directory();
	for ( const auto& name : List( Kind::Manual ) ) {
		try {
			if ( Read( directory, name ).IsHotseat() ) { names.push_back( name ); }
		}
		catch ( const std::exception& ) { /* Skip invalid or unrelated files. */
		}
	}
	return names;
}

SavedWorld SavedWorld::Capture( Game& game ) {
	std::lock_guard guard( game.m_startup_mutex );
	if ( !game.IsRunning() || !game.m_state || ( !game.m_state->HasOfflineSinglePlayerRoster() && !game.m_state->HasOfflineHotseatRoster() && !( game.m_state->IsHotseat() && game.m_hotseat_covered ) ) || game.IsOpeningPending() || game.GetTurnId() == 0 || game.GetTurnId() > std::numeric_limits< uint32_t >::max() - 2100 ) {
		throw std::runtime_error( "Saving requires a running local game" );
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
		saved.recipient = identity[ 4 ] + " " + player->GetPlayerName() + " of the " + identity[ 2 ];
		saved.seat = game.GetSlotNum();
		saved.seat_passwords = game.m_hotseat_passwords;
		const auto* flag = game.CustomGet( "technologies_initialized" );
		saved.technologies_initialized = flag && flag->type == gse::VT_BOOL && static_cast< const gse::value::Bool* >( flag )->value;
		types::Buffer affairs;
		affairs.WriteString( game.m_diplomacy.Serialize().ToString() );
		affairs.WriteString( game.m_council.Serialize().ToString() );
		game.m_relationships.Write( affairs );
		saved.foreign_affairs = affairs.ToString();
	}
	saved.turn = game.GetTurnId();
	saved.random = game.GetRandom()->GetState();
	saved.difficulty = game.GetPlayer()->GetDifficultyLevel();
	const auto identity = game.GetPlayer()->GetFaction()->GetIdentity();
	const auto& name = identity[ 0 ].empty() ? game.GetPlayer()->GetPlayerName() : identity[ 0 ];
	saved.leader = ( identity[ 4 ].empty() ? "" : identity[ 4 ] + " " ) + name + " of the " + ( identity[ 2 ].empty() ? identity[ 1 ] : identity[ 2 ] );
	if ( const auto* offset = game.CustomGet( "scenario_year_offset" ) ) {
		if ( offset->type != gse::VT_INT ) { throw std::runtime_error( "Invalid scenario mission year" ); }
		const auto n = static_cast< const gse::value::Int* >( offset )->value;
		if ( n < INT32_MIN || n > INT32_MAX ) { throw std::runtime_error( "Invalid scenario mission year" ); }
		saved.year_offset = int32_t( n );
	}
	saved.diplomacy = game.m_diplomacy.Serialize().ToString();
	saved.council = game.m_council.Serialize().ToString();
	types::Buffer shared;
	game.m_relationships.Write( shared );
	saved.shared_tiles = shared.ToString();
	if ( auto* settings = game.CustomGet( "scenario_settings" ) ) {
		types::Buffer bytes;
		WriteCampaignValue( bytes, settings );
		saved.scenario_settings = bytes.ToString();
	}
	saved.campaign = game.SaveCampaignMarkers();
	saved.victory = game.m_victory.Serialize().ToString();
	if ( game.m_state->HasOfflineHotseatRoster() ) { saved.hotseat = game.m_hotseat.Serialize(); }
	saved.autosave = game.m_autosave;
	saved.auto_end_turn = game.m_auto_end_turn;
	saved.state = game.m_state->Serialize().ToString();
	saved.local_settings = game.m_state->m_settings.local.Serialize().ToString();
	saved.slots = game.m_state->m_slots->Serialize().ToString();
	saved.terrain = game.m_map->GetTilesPtr()->Serialize().ToString();
	types::Buffer resources, units, bases, technologies;
	game.m_rm->Serialize( resources );
	game.m_um->Serialize( units );
	game.m_bm->Serialize( bases );
	technology::SerializeTable( game.m_technologies, technologies );
	saved.resources = resources.ToString();
	saved.units = units.ToString();
	saved.bases = bases.ToString();
	saved.technologies = technologies.ToString();
	saved.research = game.m_research.Serialize().ToString();
	return saved;
}

void SavedWorld::Write( const fs::path& directory, const std::string& filename, bool overwrite, Kind kind ) const {
	const auto destination = directory / Filename( filename, kind );
	std::lock_guard guard( files );
	fs::create_directories( directory );
	if ( !overwrite && fs::exists( destination ) ) { throw std::runtime_error( "Save already exists" ); }

	{
		StagingDirectory staging( directory );
		const auto temporary = staging.path / "world";
		WriteTemporaryFile( temporary );
		fs::rename( temporary, destination );
	}
	SyncStorage();
}

void SavedWorld::WriteTemporaryFile( const fs::path& temporary ) const {
	std::ofstream out;
	out.exceptions( std::ios::badbit | std::ios::failbit );
	out.open( temporary, std::ios::binary );
	out.write( MAGIC.data(), MAGIC.size() );
	WriteWord( out, turn );
	WriteWord( out, random.a );
	WriteWord( out, random.b );
	WriteWord( out, random.c );
	WriteWord( out, random.d );
	for ( bool done : completed ) { out.put( done ? 1 : 0 ); }
	auto write_section = [ & ]( auto member ) {
		const auto& section = this->*member;
		if ( section.size() > std::numeric_limits< uint32_t >::max() ) { throw std::runtime_error( "Saved game section exceeds format capacity" ); }
		WriteWord( out, section.size() );
		out.write( section.data(), section.size() );
	};
	for ( auto member : sections ) { write_section( member ); }
	for ( auto member : extension_sections ) { write_section( member ); }
	out.put( autosave );
	out.put( auto_end_turn );
	WriteWord( out, std::bit_cast< uint32_t >( year_offset ) );
	write_section( &SavedWorld::hotseat );
	write_section( &SavedWorld::edition );
	write_section( &SavedWorld::campaign );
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
}

SavedWorld SavedWorld::Read( const fs::path& directory, const std::string& filename, Kind kind ) {
	const auto path = directory / Filename( filename, kind );
	std::lock_guard guard( files );
	std::ifstream in;
	in.exceptions( std::ios::failbit | std::ios::badbit );
	in.open( path, std::ios::binary | std::ios::ate );
	const auto end = in.tellg();
	in.seekg( 0 );
	std::string magic( MAGIC.size(), '\0' );
	in.read( magic.data(), magic.size() );
	if ( magic != MAGIC && magic != LEGACY ) { throw std::runtime_error( "Unsupported saved game format" ); }
	SavedWorld world;
	world.turn = ReadWord( in );
	if ( !world.turn || world.turn > std::numeric_limits< uint32_t >::max() - 2100 ) { throw std::runtime_error( "Invalid saved game turn" ); }
	world.random = { ReadWord( in ), ReadWord( in ), ReadWord( in ), ReadWord( in ) };
	for ( auto& done : world.completed ) {
		const int bit = in.get();
		if ( bit != 0 && bit != 1 ) { throw std::runtime_error( "Invalid saved turn state" ); }
		done = bit != 0;
	}
	auto read_section = [ & ]( auto member, bool optional ) {
		const auto size = ReadWord( in );
		if ( ( !size && !optional ) || static_cast< uint64_t >( end - in.tellg() ) < size ) { throw std::runtime_error( "Invalid saved game section length" ); }
		auto& section = world.*member;
		section.resize( size );
		in.read( section.data(), size );
	};
	for ( auto member : sections ) { read_section( member, false ); }
	if ( magic == MAGIC ) {
		for ( auto member : extension_sections ) { read_section( member, true ); }
		const auto autosave = in.get(), auto_end = in.get();
		if ( autosave > 1 || auto_end > 1 ) { throw std::runtime_error( "Invalid save preferences" ); }
		world.autosave = autosave;
		world.auto_end_turn = auto_end;
		world.year_offset = std::bit_cast< int32_t >( ReadWord( in ) );
		if ( in.tellg() != end ) { read_section( &SavedWorld::hotseat, true ); }
		if ( in.tellg() != end ) { read_section( &SavedWorld::edition, false ); }
		if ( in.tellg() != end ) { read_section( &SavedWorld::campaign, false ); }
		world.RequireCompatible( "candidate" );
	}
	if ( in.tellg() != end ) {
		world.seat = ReadWord( in );
		const auto length = ReadWord( in );
		if ( world.seat > 1 || !length || length > 255 ) { throw std::runtime_error( "Invalid Hotseat recipient" ); }
		world.recipient.resize( length );
		in.read( world.recipient.data(), length );
		for ( auto& verifier : world.seat_passwords ) {
			const auto size = ReadWord( in );
			if ( size != 0 && size != 48 ) { throw std::runtime_error( "Invalid Hotseat protection" ); }
			verifier.resize( size );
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
void SavedWorld::RotateAutosaves( const fs::path& directory ) const {
	std::lock_guard guard( files );
	fs::create_directories( directory );
	const auto first = directory / SLOT1, second = directory / SLOT2;
	{
		StagingDirectory staging( directory );
		const auto newest = staging.path / "world", previous = staging.path / "previous";
		WriteTemporaryFile( newest );
		if ( fs::exists( first ) ) {
			// A full disk while staging must leave both visible generations intact.
			fs::copy_file( first, previous );
			const auto backup = staging.path / "backup";
			const bool had_second = fs::exists( second );
			if ( had_second ) { fs::copy_file( second, backup ); }
			fs::rename( previous, second );
			try {
				fs::rename( newest, first );
			}
			catch ( ... ) {
				if ( had_second ) { fs::rename( backup, second ); }
				else { fs::remove( second ); }
				throw;
			}
		}
		else { fs::rename( newest, first ); }
	}
	SyncStorage();
}

void SavedWorld::RequireCompatible( const std::string& target ) const {
	const auto recognized = []( const std::string& e ) { return e == "classic" || e == "crossfire" || e == "candidate"; };
	if ( !recognized( edition ) || !recognized( target ) ) { throw std::runtime_error( "Unknown save edition" ); }
	if ( edition == "crossfire" && target == "classic" ) { throw std::runtime_error( "ERROR READING FILE" ); }
}

void SavedWorld::ValidateForLoad( GSE_CALLABLE, Game& current ) const {
	std::lock_guard lock( current.m_startup_mutex );
	// Decode with the same managers before discarding the running session.
	// Only the two entity counters are process-wide; restore them on every exit.
	const auto original_base_id = base::Base::GetNextId(), original_unit_id = unit::Unit::GetNextId();
	util::FinallyGuard counters( [ & ]() {
		base::Base::SetNextId( original_base_id );
		unit::Unit::SetNextId( original_unit_id );
	} );
	Game receiving;
	State roster( gc_space, ctx, nullptr, false, false );
	receiving.Start();
	util::FinallyGuard stop( [ & ]() { roster.UnsetGame(); receiving.Stop(); } );
	roster.SetGame( &receiving );
	receiving.SetState( &roster );
	RestoreRoster( roster );
	RestoreSeat( receiving );
	types::Buffer tile_data( terrain );
	receiving.m_map = map::Map::LoadWorldTerrain( &receiving, tile_data, false ).release();
	if ( !receiving.m_map ) { throw std::runtime_error( "Invalid saved terrain" ); }
	resource::ResourceManager resources( &receiving, false );
	unit::UnitManager units( &receiving, false );
	base::BaseManager bases( &receiving, false );
	receiving.m_rm = &resources;
	receiving.m_um = &units;
	receiving.m_bm = &bases;
	receiving.m_game_state = Game::GS_RUNNING;
	RestoreActors( GSE_CALL, receiving );
	RestoreProgress( GSE_CALL, receiving );
}

void SavedWorld::RestoreRoster( State& target ) const {
	if ( target.m_slots->GetCount() || !target.m_players.empty() ) { throw std::runtime_error( "Load needs an empty receiving roster" ); }
	target.Deserialize( state );
	target.m_settings.local.Deserialize( local_settings );
	types::Buffer roster( slots );
	if ( roster.ReadInt() != technology::Research::PLAYERS ) { throw std::runtime_error( "Invalid saved faction count" ); }
	target.m_slots->Resize( technology::Research::PLAYERS );
	for ( auto& slot : target.m_slots->GetSlots() ) {
		slot.Deserialize( roster.ReadString() );
		if ( slot.GetState() != slot::Slot::SS_PLAYER ) { throw std::runtime_error( "Missing saved player" ); }
		auto* player = slot.GetPlayer();
		target.AddPlayer( player );
		if ( !player->GetFaction() ) { throw std::runtime_error( "Missing saved player faction" ); }
		target.m_single_player_factions.emplace_back( player->GetFaction() );
		if ( completed.at( slot.GetIndex() ) ) { player->CompleteTurn(); }
	}
	if ( roster.lenr != roster.lenw ) { throw std::runtime_error( "Invalid saved faction roster" ); }
	if ( !recipient.empty() ) {
		if ( !target.IsHotseat() || !hotseat.empty() ) { throw std::runtime_error( "Invalid Hotseat archive" ); }
		for ( const auto& slot : target.m_slots->GetSlots() ) {
			const auto* player = slot.GetPlayer();
			if ( player->GetRole() != ( slot.GetIndex() < 2 ? Player::PR_SINGLE : Player::PR_COMPUTER ) ) { throw std::runtime_error( "Invalid Hotseat roster" ); }
		}
		const auto* player = target.m_slots->GetSlot( seat ).GetPlayer();
		const auto& identity = player->GetFaction()->GetIdentity();
		if ( player->IsTurnCompleted() || identity[ 4 ] + " " + player->GetPlayerName() + " of the " + identity[ 2 ] != recipient ) { throw std::runtime_error( "Invalid saved turn recipient" ); }
		target.AddCIDSlot( 0, 0 );
		return;
	}
	const bool local_seats = target.HasOfflineHotseatRoster();
	if ( ( target.m_settings.local.network_type == settings::LocalSettings::NT_HOTSEAT ) != local_seats || ( !local_seats && !target.HasOfflineSinglePlayerRoster() ) || local_seats != !hotseat.empty() ) {
		throw std::runtime_error( "Invalid saved local roster or missing Hotseat recipient" );
	}
	target.AddCIDSlot( 0, 0 );
}

void SavedWorld::RestoreSeat( Game& game ) const {
	if ( !recipient.empty() ) {
		game.m_hotseat_passwords = seat_passwords;
		game.SetHotseatRecipient( seat );
	}
	else if ( !hotseat.empty() ) {
		game.m_hotseat.Deserialize( hotseat );
		game.RestoreHotseatSeat();
	}
	else {
		game.m_slot_num = 0;
		game.m_slot = &game.m_state->m_slots->GetSlot( 0 );
		game.m_player = game.m_slot->GetPlayer();
	}
}

void SavedWorld::RestoreActors( GSE_CALLABLE, Game& game ) const {
	types::Buffer resource_data( resources ), unit_data( units ), base_data( bases ), tech_data( technologies );
	game.m_current_turn.AdvanceTurn( turn );
	game.m_has_started_turn = true;
	game.m_rm->Deserialize( resource_data );
	technology::DeserializeTable( game.m_technologies, tech_data );
	game.m_research.Deserialize( research );
	game.m_um->Deserialize( GSE_CALL, unit_data );
	game.m_bm->Deserialize( GSE_CALL, base_data );
}

void SavedWorld::RestoreProgress( GSE_CALLABLE, Game& game ) const {
	// Spawn updates reveal tiles, so restore the saved knowledge after materializing all actors.
	const auto width = game.m_map->GetWidth(), height = game.m_map->GetHeight();
	if ( diplomacy.empty() && !foreign_affairs.empty() ) {
		types::Buffer affairs( foreign_affairs );
		game.m_diplomacy.Deserialize( affairs.ReadString(), width, height );
		game.m_council.Deserialize( affairs.ReadString() );
		if ( affairs.lenr != affairs.lenw ) {
			const auto version = affairs.ReadString();
			game.m_relationships = social::Relationships::Read( affairs, version, width / 2 * height, game.m_diplomacy.state );
		}
		if ( affairs.lenr != affairs.lenw ) { throw std::runtime_error( "Trailing Hotseat diplomatic data" ); }
	}
	if ( !diplomacy.empty() ) { game.m_diplomacy.Deserialize( diplomacy, width, height ); }
	if ( !council.empty() ) { game.m_council.Deserialize( council ); }
	if ( !shared_tiles.empty() ) {
		types::Buffer bytes( shared_tiles );
		const auto version = bytes.ReadString();
		game.m_relationships = social::Relationships::Read( bytes, version, width / 2 * height, game.m_diplomacy.state );
		if ( bytes.lenw != bytes.lenr ) { throw std::runtime_error( "Invalid saved shared tiles" ); }
	}
	if ( !scenario_settings.empty() ) {
		types::Buffer bytes( scenario_settings );
		game.CustomSet( "scenario_settings", ReadCampaignValue( GSE_CALL, bytes ) );
		if ( bytes.lenr != bytes.lenw ) { throw std::runtime_error( "Invalid scenario settings" ); }
	}
	if ( year_offset ) { game.CustomSet( "scenario_year_offset", VALUE( gse::value::Int, , year_offset ) ); }
	if ( !victory.empty() ) { game.m_victory.Deserialize( victory ); }
	game.ClearCampaignMarkers();
	if ( campaign.empty() ) {
		if ( recipient.empty() || technologies_initialized ) { game.CustomSet( "technologies_initialized", VALUE( gse::value::Bool, , true ) ); }
	}
	else {
		types::Buffer bytes( campaign );
		const auto count = ReadCount( bytes );
		for ( size_t i = 0; i < count; ++i ) {
			const auto key = bytes.ReadString();
			if ( !IsCampaignMarker( key ) || game.CustomHas( key ) ) { throw std::runtime_error( "Invalid saved campaign marker" ); }
			game.CustomSet( key, ReadCampaignValue( GSE_CALL, bytes ) );
		}
		if ( bytes.lenr != bytes.lenw ) { throw std::runtime_error( "Invalid saved campaign state" ); }
	}
	game.m_autosave = autosave;
	game.m_auto_end_turn = auto_end_turn;
	game.GetRandom()->SetState( random );
}
}// namespace game::backend::persistence

namespace game::backend {
std::string Game::SaveCampaignMarkers() {
	std::lock_guard guard( m_globals_mutex );
	std::map< std::string, gse::Value* > markers;
	for ( const auto& [ key, value ] : m_globals ) {
		if ( persistence::IsCampaignMarker( key ) ) { markers.emplace( key, value ); }
	}
	types::Buffer bytes;
	bytes.WriteInt( markers.size() );
	for ( const auto& [ key, value ] : markers ) {
		bytes.WriteString( key );
		persistence::WriteCampaignValue( bytes, value );
	}
	return bytes.ToString();
}
void Game::ClearCampaignMarkers() {
	std::lock_guard guard( m_globals_mutex );
	std::erase_if( m_globals, []( const auto& entry ) { return persistence::IsCampaignMarker( entry.first ); } );
}
void Game::RestoreSavedSelection() {
	if ( !m_state->HasOfflineSinglePlayerRoster() ) { return; }
	const auto read = [ this ]( const char* key ) -> int64_t {
		auto* value = CustomGet( key );
		return value && value->type == gse::VT_INT ? static_cast< gse::value::Int* >( value )->value : -1;
	};
	const auto id = read( "resume_unit" );
	if ( id > 0 ) {
		auto* unit = m_um->GetUnit( id );
		if ( unit && unit->m_owner == m_slot ) {
			// Publish the unit before asking its new frontend manager to select it.
			m_um->PushUpdates();
			FrontendRequest fr( FrontendRequest::FR_UNIT_SELECT );
			fr.data.unit_select.unit_id = id;
			AddFrontendRequest( fr );
			return;
		}
	}
	const auto x = read( "resume_tile_x" ), y = read( "resume_tile_y" );
	if ( x >= 0 && y >= 0 && uint64_t( x ) < m_map->GetWidth() && uint64_t( y ) < m_map->GetHeight() && ( x & 1 ) == ( y & 1 ) ) {
		FrontendRequest fr( FrontendRequest::FR_TILE_SELECT );
		fr.data.tile_select.x = x;
		fr.data.tile_select.y = y;
		fr.data.tile_select.center = true;
		AddFrontendRequest( fr );
	}
}

void Game::BindPersistence( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	using Archive = persistence::SavedWorld;
	using Kind = Archive::Kind;
	properties.insert( {
		{ "save_game", NATIVE_CALL( this ) {
			N_EXPECT_ARGS_MIN_MAX( 1, 3 ); N_GETVALUE( name, 0, String );
			bool overwrite = false;
			if ( arguments.size() >= 2 ) {
		N_GETVALUE( confirmed, 1, Bool );
		overwrite = confirmed; }
			try {
		const auto filename = persistence::SavedWorld::Filename( name );
		auto archive = Archive::Capture( *this );
		if ( arguments.size() == 3 ) {
			N_GETVALUE( edition, 2, String );
			archive.edition = edition;
		}
		archive.RequireCompatible( "candidate" );
		archive.Write( Archive::Directory(), filename, overwrite );
		return VALUE( gse::value::String, , filename );
			} catch ( const std::exception& e ) {
		GSE_ERROR( gse::EC.GAME_ERROR, e.what() ); }
} )
}// namespace game::backend
,
	{ "has_save", NATIVE_CALL(){ N_EXPECT_ARGS( 1 );
N_GETVALUE( name, 0, String );
try {
	return VALUE( gse::value::Bool, , persistence::SavedWorld::Exists( persistence::SavedWorld::Directory(), name ) );
}
catch ( const std::exception& e ) {
	GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
}
} )
}
,
	{ "inspect_save", NATIVE_CALL(){ N_EXPECT_ARGS_MIN_MAX( 1, 4 );
N_GETVALUE( name, 0, String );
auto kind = persistence::SavedWorld::Kind::Manual;
if ( arguments.size() >= 2 ) {
	N_GETVALUE( automatic, 1, Bool );
	if ( automatic ) { kind = persistence::SavedWorld::Kind::Automatic; }
}
try {
	const auto filename = persistence::SavedWorld::Filename( name );
	const auto archive = persistence::SavedWorld::Read( persistence::SavedWorld::Directory( kind ), filename );
	gse::value::object_properties_t summary{
		{ "filename", VALUE( gse::value::String, , filename ) },
		{ "difficulty", VALUE( gse::value::String, , archive.difficulty ) },
		{ "turn", VALUE( gse::value::Int, , archive.turn ) },
		{ "year", VALUE( gse::value::Int, , int64_t( archive.turn ) + 2100 + archive.year_offset ) },
	};
	if ( !archive.recipient.empty() ) { summary[ "leader" ] = VALUE( gse::value::String, , archive.recipient ); }
	if ( arguments.size() == 4 ) {
		N_GETVALUE( target, 3, String );
		archive.RequireCompatible( target );
	}
	if ( arguments.size() >= 3 ) {
		N_GETVALUE( details, 2, Bool );
		if ( details ) {
			summary[ "leader" ] = VALUE( gse::value::String, , archive.leader.empty() ? ( archive.recipient.empty() ? filename : archive.recipient ) : archive.leader );
			summary[ "hotseat" ] = VALUE( gse::value::Bool, , archive.IsHotseat() );
			if ( archive.IsHotseat() && !archive.scenario_settings.empty() ) {
				summary[ "scenario_handoff" ] = VALUE( gse::value::Bool, , true );
			}
			summary[ "edition" ] = VALUE( gse::value::String, , archive.edition );
		}
	}
	return VALUEEXT( gse::value::Object, GSE_CALL, summary );
}
catch ( const std::exception& e ) {
	GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
}
} )
}
,
	{ "save_scenario", NATIVE_CALL( this ){ N_EXPECT_ARGS_MIN_MAX( 1, 2 );
N_GETVALUE( name, 0, String );
bool replace = false;
if ( arguments.size() == 2 ) {
	N_GETVALUE( overwrite, 1, Bool );
	replace = overwrite;
}
try {
	const auto filename = Archive::Filename( name, Kind::Scenario );
	Archive::Capture( *this ).Write( Archive::Directory( Kind::Scenario ), filename, replace, Kind::Scenario );
	return VALUE( gse::value::String, , filename );
}
catch ( const std::exception& e ) {
	GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
}
} )
}
,
	{ "get_autosave", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
return VALUE( gse::value::Bool, , m_autosave );
} )
}
,
	{ "set_autosave", NATIVE_CALL( this ){ N_EXPECT_ARGS( 1 );
N_GETVALUE( enabled, 0, Bool );
if ( !m_state || !m_state->HasOfflineSinglePlayerRoster() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Autosave requires a local single-player game" ); }
m_autosave = enabled;
return VALUE( gse::value::Undefined );
} )
}
,
} );
for ( const auto collection : { Kind::Manual, Kind::Scenario } ) {
	properties[ collection == Kind::Scenario ? "list_scenarios" : "list_saves" ] = NATIVE_CALL( collection ) {
		const auto maximum = collection == Kind::Scenario ? 0u : 1u;
		N_EXPECT_ARGS_MAX( maximum );
		auto kind = collection;
		if ( !arguments.empty() ) {
			N_GETVALUE( automatic, 0, Bool );
			if ( automatic ) { kind = Kind::Automatic; }
		}
		try {
			gse::value::array_elements_t names;
			for ( const auto& filename : Archive::List( kind ) ) { names.push_back( VALUE( gse::value::String, , filename ) ); }
			return VALUE( gse::value::Array, , names );
		}
		catch ( const std::exception& e ) {
			GSE_ERROR( gse::EC.GAME_ERROR, e.what() );
		}
	} );
}
}
}
