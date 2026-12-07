#include "ProductionFixture.h"
#include "game/backend/editor/MapFile.h"
#include "game/backend/editor/ScenarioTerrain.h"
#include "game/frontend/unit/SelectionController.h"
#include "gse/value/Null.h"

#include "config/Config.h"
#include "engine/Engine.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/Random.h"
#include "game/backend/State.h"
#include "game/backend/TileTarget.h"
#include "game/backend/animation/AnimationManager.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/base/FacilityDef.h"
#include "game/backend/base/PopDef.h"
#include "game/backend/base/production/Custom.h"
#include "game/backend/base/production/Facility.h"
#include "game/backend/base/production/Unit.h"
#include "game/backend/connection/Connection.h"
#include "game/backend/editor/DogpileTerrain.h"
#include "game/backend/event/Event.h"
#include "game/backend/event/EventHandler.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/faction/FactionManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/MapState.h"
#include "game/backend/map/module/Finalize.h"
#include "game/backend/map/tile/TileManager.h"
#include "game/backend/map/tile/Tiles.h"
#include "game/backend/persistence/SavedWorld.h"
#include "game/backend/resource/Resource.h"
#include "game/backend/resource/ResourceManager.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/technology/Serialization.h"
#include "game/backend/turn/Dogpile.h"
#include "game/backend/unit/MoraleSet.h"
#include "game/backend/unit/SpriteRender.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gc/Space.h"
#include "gse/callable/Native.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/Callable.h"
#include "gse/value/Float.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"
#include "gse/value/Undefined.h"
#include "types/mesh/Data.h"
#include "types/mesh/Render.h"
#include "util/FS.h"
#include "util/FinallyGuard.h"
#include <atomic>
#include <cstdio>
#include <exception>
#include <memory>
#include <set>
#include <stdexcept>

namespace gse::tests::mocks {
namespace backend = game::backend;

// No socket setup is supplied. The actual Connection outgoing queue/codec is
// inspected to exercise publish ordering and wrapper lifetime at that boundary.
class ProbeConnection : public backend::connection::Connection {
public:
	ProbeConnection( bool client = false ) : Connection( nullptr, client ? network::CM_CLIENT : network::CM_SERVER, nullptr ) {}
	void UpdateSlot( const size_t, backend::slot::Slot*, const bool ) override {}
	void SendMessage( const std::string& ) override {}
protected:
	void SendGameEvents( const game_events_t& ) override {}
};

// Only native lifecycle, map coordinates, event authorization and event-loop
// delivery are supplied. The actual managers, wrappers and codecs are used.
struct ProductionFixture : gc::Object {
	backend::Game game;
	backend::State* state = nullptr;
	std::unique_ptr< backend::Player > owner;
	std::unique_ptr< backend::Player > local_player;
	backend::base::Base* base = nullptr;
	bool destroying = false;
	bool stopped = false;
	int64_t updates = 0;
	size_t colony_id = 0;
	game::frontend::unit::SelectionController selection;
	std::unique_ptr< ProbeConnection > transport;
	bool declared_world = false;
	bool isolated_player = false;

	ProductionFixture( GSE_CALLABLE, bool defaults = true, bool selection_world = false, const std::string& initial_base_name = "Fixture Base", size_t fixture_map_size = 4, size_t startup_map_height = 0, const std::vector< std::string >& land_names = {} ) : gc::Object( nullptr ) {
		game.Start();
		{
			// FixtureObject roots the native graph explicitly. Native managers are
			// fixture-owned; script values continue to use the interpreter space.
			state = new backend::State( gc_space, ctx, nullptr, false );
			state->SetGame( &game );
			game.SetState( state );
			game.m_bm = new backend::base::BaseManager( &game, false );
			game.m_map = new backend::map::Map( &game, false );
			backend::map::tile::Tiles tiles( nullptr, fixture_map_size, startup_map_height ? startup_map_height : fixture_map_size );
			tiles.Clear();
			auto terrain = tiles.Serialize();
			if ( game.m_map->LoadFromBuffer( terrain ) != backend::map::Map::EC_NONE ) { THROW( "fixture terrain failed" ); }
			if ( startup_map_height ) {
				// Empty participant/entity graph. The caller configures native factions
				// and invokes State's actual single-player initializer before startup.
				game.m_tm = new backend::map::tile::TileManager( &game, false );
				game.m_rm = new backend::resource::ResourceManager( &game, false );
				game.m_um = new backend::unit::UnitManager( &game, false );
				game.m_game_state = backend::Game::GS_RUNNING;
				game.m_current_turn.AdvanceTurn( 1 );
				return;
			}
			state->GetFM()->Add( new backend::faction::Faction( "SYNTHETIC", "Synthetic" ) );
			// Declared fixture input is installed before any player or city exists.
			state->GetFM()->Get( "SYNTHETIC" )->m_base_names.land = land_names;
			owner = std::make_unique< backend::Player >( "Fixture", backend::Player::PR_SINGLE, state->GetFM()->Get( "SYNTHETIC" ), "Citizen" );
			state->m_slots->Resize( 2 );
			state->m_slots->GetSlot( 1 ).SetPlayer( owner.get(), 0, "" );
			game.m_current_turn.AdvanceTurn( 1 );
			if ( defaults ) {
				const backend::base::RenderInfo render = { "synthetic.pcx", 0, 0, 1, 1 };
				game.m_bm->DefineFacility( new backend::base::FacilityDef( "HEADQUARTERS", "Headquarters", "Existing facility", 0, render ) );
				game.m_bm->DefineFacility( new backend::base::FacilityDef( "RECYCLING_TANKS", "Recycling Tanks", "Synthetic facility", 32, render ) );
				for ( const auto& id : { "HEADQUARTERS", "RECYCLING_TANKS" } ) {
					owner->AddProductionChoice( GSE_CALL, id, {
						{ "type", VALUE( value::String,, "facility" ) }, { "id", VALUE( value::String,, id ) },
					} );
				}
				owner->AddProductionChoice( GSE_CALL, "STOCKPILE_ENERGY", {
					{ "type", VALUE( value::String,, "custom" ) },
					{ "render", VALUEEXT( value::Object, GSE_CALL, {
						{ "type", VALUE( value::String,, "sprite" ) }, { "file", VALUE( value::String,, "synthetic.pcx" ) },
						{ "x", VALUE( value::Int,, 0 ) }, { "y", VALUE( value::Int,, 0 ) },
						{ "w", VALUE( value::Int,, 1 ) }, { "h", VALUE( value::Int,, 1 ) },
					} ) },
				} );
				base = new backend::base::Base( &game, 1, owner->GetSlot(), owner->GetFaction(), game.m_map->GetTile( selection_world ? 2 : 0, selection_world ? 2 : 0 ), initial_base_name, { { "HEADQUARTERS", game.m_bm->GetFacilityDef( "HEADQUARTERS" ) } }, {} );
				game.m_bm->m_bases.emplace( base->m_id, base );
			}
		}
	}
	~ProductionFixture() override {
		destroying = true;
		Retire();
	}
	void GetReachableObjects( std::unordered_set< gc::Object* >& objects ) override {
		gc::Object::GetReachableObjects( objects );
		if ( destroying || stopped ) { return; }
		game.GetReachableObjects( objects );
		if ( state ) { state->GetReachableObjects( objects ); }
	}
	void Retire() {
		if ( stopped ) { return; }
		auto* bm = game.m_bm;
		auto* um = game.m_um;
		auto* tm = game.m_tm;
		auto* rm = game.m_rm;
		if ( um ) { um->Clear(); }
		bm->Clear();
		state->m_connection = nullptr;
		transport.reset();
		state->UnsetGame();
		game.Stop();
		owner.reset();
		local_player.reset();
		stopped = true;
		delete bm;
		delete um;
		delete tm;
		delete rm;
		delete state;
		state = nullptr;
	}
	backend::slot::Slot* InitializeSinglePlayer( GSE_CALLABLE, const std::string& faction_id, const std::string& difficulty = "Citizen", const bool isolated = false, const bool random_faction = false, const std::vector< backend::faction::Faction* >& roster = {}, const bool random_human = false, const backend::faction::Faction::identity_t* identity = nullptr ) {
		if ( state->m_slots->GetCount() || !game.m_bm->GetBases().empty() || !game.m_um->GetUnits().empty() ) {
			GSE_ERROR( EC.INVALID_CALL, "Single-player initialization requires an empty world" );
		}
		auto* faction = random_faction ? nullptr : state->GetFM()->Get( faction_id );
		if ( !faction && !random_faction ) { GSE_ERROR( EC.INVALID_CALL, "Unknown startup faction" ); }
		const auto difficulty_value = state->m_settings.global.rules.m_difficulty_levels.GetValue( GSE_CALL, difficulty );
		state->m_settings.global.Initialize();
		state->m_settings.global.difficulty_level = difficulty_value;
		state->m_settings.global.map.SelectWorldSize( game.m_map->GetWidth(), game.m_map->GetHeight(), 2 );
		isolated_player = isolated;
		if ( isolated ) {
			// Explicit test-only single-participant world for bounded mechanics.
			// Ordinary startup below always executes the production full roster.
			state->m_slots->Resize( 7 );
			auto* player = new backend::Player( "Player", backend::Player::PR_SINGLE, faction, difficulty );
			state->AddPlayer( player );
			state->AddCIDSlot( 0, 0 );
			auto& slot = state->m_slots->GetSlot( 0 );
			slot.SetPlayer( player, 0, "" );
			slot.SetPlayerFlag( backend::slot::PF_READY );
		}
		else {
			const auto error = state->GetSinglePlayerMapError();
			if ( !error.empty() ) { GSE_ERROR( EC.GAME_ERROR, error ); }
			state->AddSinglePlayerSlot( faction, identity != nullptr, roster, random_human, identity );
		}
		game.m_slot_num = 0;
		game.m_slot = &state->m_slots->GetSlot( 0 );
		game.m_player = game.m_slot->GetPlayer();
		return game.m_slot;
	}
	void DrainStartupEvents( GSE_CALLABLE ) {
		for ( size_t drain = 0; !game.m_pending_events.empty(); ++drain ) {
			if ( drain >= 1000 ) { GSE_ERROR( EC.INVALID_CALL, "Startup event queue did not settle" ); }
			Process();
		}
	}
	std::string StartupMapError() const { return game.GetStartupMapError(); }
	bool ProbeQueuedInitFailure() {
		// The declared fixture retains its native manager ownership separately
		// while actual failure teardown detaches them from the live game graph.
		auto* bm = game.m_bm; auto* um = game.m_um;
		auto* tm = game.m_tm; auto* rm = game.m_rm;
		bool owned_error = false;
		std::exception_ptr failure;
		std::thread backend( [ & ](){
			try {
				game.QueueStartupInitialize();
				game.QueueStartupConfigure();
				game.InitFailed( "Declared native startup failure after owner drain" );
				backend::MT_Request request = {}; request.op = backend::OP_GET_MAP_DATA;
				common::mt_flag_t cancelled = false;
				auto response = game.ProcessRequest( request, cancelled );
				owned_error = response.result == backend::R_ERROR && response.data.error.error_text && *response.data.error.error_text == "Declared native startup failure after owner drain";
				game.DestroyResponse( response );
			}
			catch ( ... ) { failure = std::current_exception(); }
		} );
		backend.join();
		// Deliver only after the native failure has already returned its response.
		// The real queued callbacks must reject the failed epoch.
		state->m_gc_space->ProcessAccumulations();
		const bool stale_rejected = !game.m_state && !game.m_tm && !game.m_rm && !game.m_um && !game.m_bm && !game.m_am && game.m_game_state == backend::Game::GS_NONE;
		// Restore only fixture-owned teardown handles after the assertion boundary.
		game.m_bm = bm; game.m_um = um; game.m_tm = tm; game.m_rm = rm;
		if ( failure ) { std::rethrow_exception( failure ); }
		return owned_error && stale_rejected;
	}

	bool ParticipantCodecInvariant() {
		if ( state->GetCidSlots().size() != 1 || state->GetCidSlots().at( 0 ) != 0 ) { return false; }
		for ( auto& slot : state->m_slots->GetSlots() ) {
			if ( slot.GetState() != backend::slot::Slot::SS_PLAYER ) { continue; }
			auto* player = slot.GetPlayer();
			backend::Player decoded( player->Serialize() );
			const auto* decoded_faction = decoded.GetFaction();
			const bool matches = decoded.m_social == player->m_social && decoded.GetEnergyCredits() == player->GetEnergyCredits() && decoded_faction && decoded_faction->m_social_profile == player->GetFaction()->m_social_profile && decoded.GetRole() == player->GetRole() && decoded_faction->m_id == player->GetFaction()->m_id && decoded.GetPlayerName() == player->GetPlayerName() && decoded.GetDifficultyLevel() == player->GetDifficultyLevel() && !decoded.IsConnected() && !player->IsConnected();
			delete decoded_faction;
			if ( !matches ) { return false; }
		}
		return true;
	}
	void InitializeDeclaredPlayers( GSE_CALLABLE, const std::vector< Value* >& ids, const std::string& difficulty ) {
		if ( state->m_slots->GetCount() || ids.empty() || ids.size() > 7 || !game.m_bm->GetBases().empty() || !game.m_um->GetUnits().empty() ) {
			GSE_ERROR( EC.INVALID_CALL, "Declared participants require an empty world and one to seven factions" );
		}
		std::vector< backend::faction::Faction* > factions;
		std::set< std::string > seen;
		for ( auto* id : ids ) {
			if ( id->type != VT_STRING ) { GSE_ERROR( EC.INVALID_CALL, "Declared faction must be a string" ); }
			const auto& name = static_cast< value::String* >( id )->value;
			auto* faction = state->GetFM()->Get( name );
			if ( !faction || !seen.insert( name ).second ) { GSE_ERROR( EC.INVALID_CALL, "Unknown or duplicate declared faction" ); }
			factions.push_back( faction );
		}
		const auto selected = state->m_settings.global.rules.m_difficulty_levels.GetValue( GSE_CALL, difficulty );
		state->m_settings.global.Initialize();
		state->m_settings.global.difficulty_level = selected;
		state->m_settings.global.map.SelectWorldSize( game.m_map->GetWidth(), game.m_map->GetHeight(), 2 );
		state->m_slots->Resize( 7 );
		for ( size_t index = 0; index < factions.size(); ++index ) {
			auto* player = new backend::Player( index ? factions[index]->m_name : "Player", index ? backend::Player::PR_COMPUTER : backend::Player::PR_SINGLE, factions[index], difficulty );
			state->AddPlayer( player );
			auto& slot = state->m_slots->GetSlot( index );
			slot.SetPlayer( player, 0, "" );
			slot.SetPlayerFlag( backend::slot::PF_READY );
		}
		state->AddCIDSlot( 0, 0 );
		game.m_slot_num = 0; game.m_slot = &state->m_slots->GetSlot( 0 ); game.m_player = game.m_slot->GetPlayer();
		declared_world = true;
	}
	void ConfigureDeclaredWorld( GSE_CALLABLE ) {
		if ( !declared_world || game.m_game_state != backend::Game::GS_NONE || !game.m_player || !game.m_bm->GetBases().empty() || !game.m_um->GetUnits().empty() ) {
			GSE_ERROR( EC.INVALID_CALL, "Declared world requires declared participants and an unstarted empty world" );
		}
		state->TriggerObject( &game, "configure", ARGS_F( this ) { { "game", game.Wrap( GSE_CALL ) } }; } );
		game.m_game_state = backend::Game::GS_STARTING;
		game.InitComplete( GSE_CALL );
		if ( !game.IsRunning() ) { GSE_ERROR( EC.INVALID_CALL, "Declared world configuration failed" ); }
		// Turn one is an authored initial condition. Do not run natural world
		// placement or FirstTurn income before the declared input snapshot.
		game.m_current_turn.AdvanceTurn( 1 );
		for ( auto& slot : state->m_slots->GetSlots() ) {
			if ( slot.GetState() == backend::slot::Slot::SS_PLAYER && slot.GetPlayer()->GetRole() == backend::Player::PR_COMPUTER ) { slot.GetPlayer()->CompleteTurn(); }
		}
		DrainStartupEvents( GSE_CALL );
	}
	void SetDeclaredResearch( GSE_CALLABLE, int64_t player, const std::vector< Value* >& owned, int64_t target, int64_t science ) {
		if ( !declared_world || game.GetTurnId() != 1 || player < 0 || player >= 7 || state->m_slots->GetSlot( player ).GetState() != backend::slot::Slot::SS_PLAYER || target < -1 || target >= 89 || science < 0 ) { GSE_ERROR( EC.INVALID_CALL, "Invalid declared research input" ); }
		std::set< int > technologies;
		for ( auto* id : owned ) {
			if ( id->type != VT_INT ) { GSE_ERROR( EC.INVALID_CALL, "Declared technology must be an integer" ); }
			const auto value = static_cast< value::Int* >( id )->value;
			if ( value < 0 || value >= 89 || !technologies.insert( int( value ) ).second ) { GSE_ERROR( EC.INVALID_CALL, "Invalid or duplicate declared technology" ); }
		}
		const uint8_t mask = uint8_t( 1u << ( player + 1 ) );
		for ( int id = 0; id < 89; ++id ) {
			auto row = game.GetTechnologyTable().Get( id );
			row.owners = uint8_t( ( row.owners & ~mask ) | ( technologies.count( id ) ? mask : 0 ) );
			game.GetTechnologyTable().Set( id, row );
		}
		auto research = game.m_research.Get( player ); research.target = target; research.science = science; research.income_turn = 1;
		game.m_research.Set( player, research );
	}
	void DeclareRelationship( int64_t from, int64_t to, const std::vector< Value* >& fields ) {
		if ( !declared_world || from < 0 || from > 6 || to < -1 || to > 6 || fields.size() != 6 ) {
			THROW( "Invalid declared diplomacy relationship" );
		}
		std::array< int64_t, 6 > values;
		for ( size_t i = 0; i < fields.size(); ++i ) {
			auto* value = fields[ i ]->Deref();
			if ( value->type != VT_INT ) { THROW( "Declared relationship requires six integers" ); }
			values[ i ] = static_cast< value::Int* >( value )->value;
		}
		if ( values[ 0 ] < 0 || values[ 0 ] > UINT32_MAX || values[ 1 ] < 0 || values[ 1 ] > UINT32_MAX || values[ 5 ] < -1 ) { THROW( "Invalid declared relationship value" ); }
		for ( size_t i = 2; i < 5; ++i ) {
			if ( values[ i ] < INT32_MIN || values[ i ] > INT32_MAX ) { THROW( "Invalid signed relationship field" ); }
		}
		game.GetDiplomacy().Set( from, to, { uint32_t( values[ 0 ] ), uint32_t( values[ 1 ] ), int32_t( values[ 2 ] ), int32_t( values[ 3 ] ), int32_t( values[ 4 ] ), values[ 5 ] } );
	}

	std::string DiplomacyFields( const std::string& kind ) {
		if ( !declared_world ) { THROW( "Diplomacy projection requires a declared world" ); }
		std::string result;
		auto append = [ & ]( int64_t n ) { if ( !result.empty() ) { result += ','; } result += std::to_string(n); };
		if ( kind == "map" ) {
			const auto width = game.GetMap()->GetWidth(), height = game.GetMap()->GetHeight();
			for ( size_t y = 0; y < height; ++y ) {
				for ( size_t x = y % 2; x < width; x += 2 ) { append( game.m_diplomacy.knowledge.Mask( x, y, width, height ) ); }
			}
			for ( const auto mask : game.m_diplomacy.knowledge.traded ) { append( mask ); }
		}
		else if ( kind == "relationships" || kind == "counter" ) {
			for ( int i = 0; i < 7; ++i ) {
				for ( int j = -1; j < 7; ++j ) {
					const auto& r = game.GetDiplomacy().Get( i, j );
					if ( kind == "counter" ) {
						append( r.native_counter );
						continue;
					}
					append( r.status );
					append( r.agenda );
					append( r.native_counter );
					append( r.friction );
					append( r.patience );
					append( r.last_spoke );
				}
			}
		}
		else if ( kind == "economy" ) {
			for ( int i = 0; i < 7; ++i ) {
				append( state->m_slots->GetSlot( i ).GetPlayer()->GetEnergyCredits() );
				for ( int tech = 0; tech < backend::technology::Table::COUNT; ++tech ) {
					if ( game.GetTechnologyTable().Get( tech ).owners & ( 2u << i ) ) { append( tech ); }
				}
				append( -1 );
			}
		}
		else { THROW( "Unknown diplomacy projection" ); }
		return result;
	}
	void PlaceDiplomaticUnit( GSE_CALLABLE, int64_t id, int64_t x, int64_t y ) {
		auto* unit = id >= 0 ? game.GetUM()->GetUnit( id ) : nullptr;
		if ( !game.IsRunning() || !unit || x < 0 || y < 0 || uint64_t( x ) >= game.GetMap()->GetWidth() || uint64_t( y ) >= game.GetMap()->GetHeight() || x % 2 != y % 2 ) { THROW( "Invalid declared unit position" ); }
		auto* tile = game.GetMap()->GetTile( x, y );
		if ( !tile->units.empty() ) { THROW( "Declared foreign placement requires an empty tile" ); }
		WithWrite( [ & ] { unit->SetTile( GSE_CALL, tile ); } );
	}
	void RoundtripDiplomacy() {
		auto& world = game.m_diplomacy;
		const auto before = world.Serialize().ToString();
		world.Deserialize( before, game.GetMap()->GetWidth(), game.GetMap()->GetHeight() );
		if ( world.Serialize().ToString() != before ) { THROW( "Diplomacy snapshot failed to roundtrip" ); }
	}
	void DeclareStockScenario( GSE_CALLABLE, const std::string& scenario ) {
		if ( game.m_game_state != backend::Game::GS_NONE || ( scenario != "explore" && scenario != "conquer" ) ) {
			GSE_ERROR( EC.INVALID_CALL, "Declare a stock scenario before startup" );
		}
		state->m_stock_scenario = scenario;
		const common::mt_flag_t canceled{ false };
		backend::editor::PrepareScenarioTerrain( *game.GetMap()->GetTilesPtr(), scenario, canceled );
	}
	void PrepareNaturalStartup( const std::string& terrain ) {
		backend::map::tile::moisture_t moisture;
		const bool aquifer_corridor = terrain == "aquifer-corridor";
		if ( aquifer_corridor && ( game.m_map->GetWidth() != 256 || game.m_map->GetHeight() != 136 ) ) { THROW( "Aquifer corridor input requires 256x136 tiles" ); }
		if ( terrain == "flat-arid" || aquifer_corridor ) { moisture = backend::map::tile::MOISTURE_ARID; }
		else if ( terrain == "flat-moist" ) { moisture = backend::map::tile::MOISTURE_MOIST; }
		else if ( terrain == "flat-rainy" ) { moisture = backend::map::tile::MOISTURE_RAINY; }
		else { THROW( "Unknown declared natural-startup terrain" ); }
		// Only declared map inputs change here. There are no participants, bases,
		// citizens, resource stores or starting units to copy into this world.
		if ( state->m_slots->GetCount() || !game.m_bm->GetBases().empty() || !game.m_um->GetUnits().empty() ) {
			THROW( "Natural-startup terrain requires an empty world" );
		}
		for ( size_t y = 0; y < game.m_map->GetHeight(); ++y ) {
			for ( size_t x = y % 2; x < game.m_map->GetWidth(); x += 2 ) {
				auto* tile = game.m_map->GetTile( x, y );
				tile->moisture = moisture;
				tile->rockiness = backend::map::tile::ROCKINESS_FLAT;
				tile->bonus = tile->features = tile->terraforming = 0;
				// Native lowland height; exact contour conversion is outside this contract.
				for ( auto* corner : tile->elevation.corners ) { *corner = 200; }
				if ( aquifer_corridor ) {
					// Authored input only: separated flat corridors, alternating
					// end connectors, high walls, and one sea square. Native
					// planning/validation supplies every route and action answer.
					int64_t center = 3500;
					if ( y >= 2 && y <= 130 && y % 4 == 2 && x >= 2 && x <= 252 ) { center = 0; }
					if ( y >= 4 && y <= 128 && y % 4 == 0 && x == ( ( ( y - 4 ) / 4 ) % 2 ? 2 : 252 ) ) { center = 0; }
					if ( x == 252 && y == 132 ) { center = -500; }
					tile->SetCanonicalElevation( center, center < 0, false );
				}
			}
		}
		for ( size_t y = 0; y < game.m_map->GetHeight(); ++y ) {
			for ( size_t x = y % 2; x < game.m_map->GetWidth(); x += 2 ) { game.m_map->GetTile( x, y )->Update(); }
		}
		game.m_current_turn.Reset();
		game.m_game_state = backend::Game::GS_NONE;
	}
	void RestartNaturalStartup( GSE_CALLABLE, const std::string& terrain ) {
		const auto width = game.m_map->GetWidth();
		const auto height = game.m_map->GetHeight();
		// Retire calls the actual Game::Stop/ResetGame lifecycle. Retain the
		// same native Game object, then supply only the new declared world.
		Retire();
		stopped = false;
		game.Start();
		state = new backend::State( gc_space, ctx, nullptr, false );
		state->SetGame( &game );
		game.SetState( state );
		game.m_bm = new backend::base::BaseManager( &game, false );
		game.m_map = new backend::map::Map( &game, false );
		backend::map::tile::Tiles tiles( nullptr, width, height );
		tiles.Clear();
		auto bytes = tiles.Serialize();
		if ( game.m_map->LoadFromBuffer( bytes ) != backend::map::Map::EC_NONE ) { THROW( "fixture restart terrain failed" ); }
		game.m_tm = new backend::map::tile::TileManager( &game, false );
		game.m_rm = new backend::resource::ResourceManager( &game, false );
		game.m_um = new backend::unit::UnitManager( &game, false );
		game.m_game_state = backend::Game::GS_RUNNING;
		game.m_current_turn.AdvanceTurn( 1 );
		PrepareNaturalStartup( terrain );
	}
	void InitializeHotseat( GSE_CALLABLE, const std::string& first, const std::string& second, bool dogpile = false ) {
		state->m_settings.local.game_mode = backend::settings::LocalSettings::GM_MULTIPLAYER;
		state->m_settings.local.network_type = backend::settings::LocalSettings::NT_HOTSEAT;
		state->m_settings.global.difficulty_level = state->m_settings.global.rules.m_difficulty_levels.GetValue( GSE_CALL, "Citizen" );
		if ( dogpile ) {
			backend::turn::StartDogpile( GSE_CALL, *state );
			for ( size_t y = 0; y < game.m_map->GetHeight(); ++y ) {
				for ( size_t x = y % 2; x < game.m_map->GetWidth(); x += 2 ) {
					backend::editor::PrepareDogpileTile( *game.m_map->GetTile( x, y ) );
				}
			}
		}
		else { state->AddHotseatPlayers( GSE_CALL, first, "Deirdre", second, "Yang" ); }
		game.m_slot_num = 0;
		game.m_slot = &state->m_slots->GetSlot( 0 );
		game.m_player = game.m_slot->GetPlayer();
	}
	void LoadHotseat( GSE_CALLABLE, const std::string& filename ) {
		using Archive = backend::persistence::SavedWorld;
		auto save = std::make_shared< Archive >( Archive::Read( Archive::Directory(), filename ) );
		if ( !save->IsHotseat() ) { THROW( "Choose a Hotseat game" ); }
		save->ValidateForLoad( GSE_CALL, game );
		game.StageSavedWorld( save );
		types::Buffer terrain( save->terrain );
		if ( game.m_map->LoadFromBuffer( terrain ) != backend::map::Map::EC_NONE ) { THROW( "Invalid saved terrain" ); }
		RunNaturalStartup( GSE_CALL );
	}
	void RunNaturalStartup( GSE_CALLABLE, const bool interactive_opening = false ) {
		if ( game.m_game_state != backend::Game::GS_NONE || !game.m_player ||
			!game.m_bm->GetBases().empty() || !game.m_um->GetUnits().empty() ) {
			GSE_ERROR( EC.INVALID_CALL, "Natural startup requires configured participants and an unstarted empty world" );
		}
		state->TriggerObject( &game, "configure", ARGS_F( this ) { { "game", game.Wrap( GSE_CALL ) } }; } );
		for ( const auto* name : { "spawn_base", "spawn_unit", "advance_turn", "process_base_growth", "add_base_pop" } ) {
			if ( !game.m_event_handlers.count( name ) ) { GSE_ERROR( EC.INVALID_CALL, "Natural startup handler is missing: " + std::string( name ) ); }
		}
		if ( !isolated_player ) { state->FinalizeSinglePlayerRoster(); }
		// The map is a declared input, so only rendering/map generation are
		// supplied. Execute the same native post-map lifecycle as Game::Iterate.
		game.m_game_state = backend::Game::GS_STARTING;
		game.m_opening_phase = interactive_opening ? backend::Game::OPENING_PREPARING : backend::Game::OPENING_NONE;
		game.m_auto_end_turn = interactive_opening; ++game.m_opening_session;
		if ( game.m_saved_world ) { game.m_saved_world->RestoreActors( GSE_CALL, game ); }
		else { state->TriggerObject( &game, "create_world", ARGS_F( this ) { { "game", game.Wrap( GSE_CALL ) } };
		} );
		}
		game.InitComplete( GSE_CALL );
		if ( !game.IsRunning() ) { GSE_ERROR( EC.INVALID_CALL, "Native natural startup did not reach the running state" ); }
		if ( game.m_saved_world ) {
			game.m_saved_world->RestoreProgress( GSE_CALL, game );
			game.m_saved_world.reset();
		}
		else if ( !interactive_opening ) { game.FirstTurn( GSE_CALL ); }
		DrainStartupEvents( GSE_CALL );
		game.UpdateOpening( GSE_CALL );
		game.CheckTurnComplete();
		Flush( GSE_CALL );
	}
	void OpeningTick( GSE_CALLABLE ) { game.UpdateOpening( GSE_CALL ); DrainStartupEvents( GSE_CALL ); game.UpdateOpening( GSE_CALL ); Flush( GSE_CALL ); }
	bool OpeningOwnerProbe( GSE_CALLABLE ) {
		auto* base = game.m_opening_base;
		if ( !base ) { GSE_ERROR( EC.INVALID_CALL, "Opening owner probe needs a pending Headquarters" ); }
		auto* original = base->m_owner; base->m_owner = &state->m_slots->GetSlot( 1 );
		const auto error = game.ValidateOpening( GSE_CALL, 0, game.m_opening_session, "name", base->m_id, base->m_name, "Synthetic New Name" );
		base->m_owner = original; return !error.empty();
	}
	void WithWrite( const std::function< void() >& callback ) { game.WithRW( callback ); }
	void EnableMovement( GSE_CALLABLE ) {
		if ( game.m_am ) { GSE_ERROR( EC.INVALID_CALL, "fixture movement already enabled" ); }
		game.m_am = new backend::animation::AnimationManager( &game );
	}
	void FinishUnitMove( GSE_CALLABLE, int64_t id ) {
		auto* unit = game.m_um ? game.m_um->GetUnit( id ) : nullptr;
		if ( !game.m_am || !unit || !unit->m_animation_id ) { GSE_ERROR( EC.INVALID_CALL, "fixture unit has no pending move" ); }
		const auto animation = unit->m_animation_id;
		WithWrite( [ & ]() { game.m_am->FinishAnimation( animation ); } );
	}
	void SetTurn( int64_t turn ) {
		if ( turn <= 0 ) { THROW( "invalid fixture turn" ); }
		game.m_current_turn.Reset();
		game.m_current_turn.AdvanceTurn( turn );
	}
	void Flush( GSE_CALLABLE ) {
		updates += game.m_bm->m_updated_bases.size();
		game.m_bm->TriggerUpdates( GSE_CALL );
	}
	void AddWorker( GSE_CALLABLE, int64_t variant ) {
		if ( variant < 0 || variant > 1 ) { GSE_ERROR( EC.INVALID_CALL, "fixture worker variant must be 0 or 1" ); }
		WithWrite( [ & ]() {
			auto* def = game.m_bm->GetPopDef( "WORKER" );
			if ( !def ) {
				const backend::base::RenderInfo render { "synthetic.pcx", 0, 0, 1, 1 };
				def = new backend::base::PopDef( "WORKER", "Worker", { render, render }, { render }, backend::base::PopDef::PF_TILE_WORKER );
				game.m_bm->DefinePop( def );
			}
			base->AddPop( backend::base::Pop( base, base->m_next_pop_id++, def, variant ) );
		} );
		Flush( GSE_CALL );
	}


	std::string MapSettingsSnapshot( const std::string& kind ) {
		const auto bytes = state->m_settings.global.map.Serialize().ToString();
		if ( kind == "current" ) { return bytes; }
		types::Buffer input( bytes );
		input.ReadInt(); input.ReadString(); input.ReadInt(); input.ReadInt();
		for ( size_t i = 0; i < 4; ++i ) { input.ReadFloat(); }
		const auto legacy = bytes.substr( 0, input.lenr );
		if ( kind == "legacy" ) { return legacy; }
		if ( kind == "trailing" ) { return bytes + "trailing"; }
		if ( kind == "invalid_level" ) { types::Buffer tail; tail.WriteInt( 5 ); return legacy + tail.ToString(); }
		THROW( "unknown fixture map settings snapshot kind" );
	}
	void RestoreMapSettings( const std::string& bytes ) {
		state->m_settings.global.map.Deserialize( types::Buffer( bytes ) );
	}
	Value* MapGridProbe( GSE_CALLABLE, const bool fix_poles = false ) {
		const auto& config = state->m_settings.global.map;
		if ( config.size_x < 4 || config.size_x > 512 || config.size_x % 2 || config.size_y < 2 || config.size_y > 256 ) {
			GSE_ERROR( EC.INVALID_CALL, "grid probe requires bounded configured dimensions" );
		}
		// These are actual production grids and the production native map-file
		// decoder. Rendering and terrain generation resources are not constructed.
		std::unique_ptr< backend::map::Map > source( new backend::map::Map( &game, false ) );
		source->m_tiles = new backend::map::tile::Tiles( source.get(), uint32_t( config.size_x ), uint32_t( config.size_y ) );
		source->m_tiles->Clear();
		bool polar_zero = true;
		bool rng_preserved = true;
		if ( fix_poles ) {
			std::atomic< bool > cancel{ false };
			const auto cells = source->m_tiles->GetVector( cancel );
			for ( auto* tile : cells ) { for ( auto* corner : tile->elevation.corners ) { *corner = 40; } }
			for ( auto* tile : cells ) { tile->Update(); }
			util::random::Random random( 17 ), expected( 17 );
			for ( int64_t x = 0; x < config.size_x; ++x ) { expected.GetBool(); }
			source->m_tiles->FixTopBottomRows( &random );
			rng_preserved = random.GetStateString() == expected.GetStateString();
			for ( const auto* tile : cells ) {
				if ( tile->coord.y == 0 ) { polar_zero = polar_zero && *tile->elevation.top == 0; }
				if ( tile->coord.y + 1 == uint64_t( config.size_y ) ) { polar_zero = polar_zero && *tile->elevation.bottom == 0; }
			}
		}
		const auto bytes = source->m_tiles->Serialize();
		std::unique_ptr< backend::map::Map > restored( new backend::map::Map( &game, false ) );
		auto input = bytes;
		if ( restored->LoadFromBuffer( input ) != backend::map::Map::EC_NONE ) {
			GSE_ERROR( EC.INVALID_CALL, "native configured grid snapshot did not decode" );
		}
		// Single-row input was implicitly rejected by the old even-height
		// check. Keep it invalid before linking, including in Release builds.
		auto records = bytes;
		records.ReadInt(); records.ReadInt();
		types::Buffer single_row;
		single_row.WriteInt( config.size_x ); single_row.WriteInt( 1 );
		for ( int64_t x = 0; x < config.size_x / 2; ++x ) { single_row.WriteString( records.ReadString() ); }
		std::unique_ptr< backend::map::Map > invalid( new backend::map::Map( &game, false ) );
		const bool rejects_single_row = invalid->LoadFromBuffer( single_row ) == backend::map::Map::EC_MAPFILE_FORMAT_ERROR;
		std::atomic< bool > cancel{ false };
		const auto cells = restored->m_tiles->GetVector( cancel );
		int64_t half_width = 0;
		bool links = true;
		for ( const auto* tile : cells ) {
			if ( tile->coord.y == 0 ) { ++half_width; }
			links = links && tile->E->W == tile && tile->W->E == tile &&
				tile->elevation.right == tile->E->elevation.left;
			if ( tile->coord.y >= 2 ) { links = links && tile->N->elevation.bottom == tile->elevation.top; }
			if ( tile->coord.y == 0 ) { links = links && tile->N == tile && tile->NW == tile && tile->NE == tile; }
			if ( tile->coord.y + 1 == restored->GetHeight() ) { links = links && tile->S == tile && tile->SW == tile && tile->SE == tile; }
		}
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "width", VALUE( value::Int,, restored->GetWidth() ) },
			{ "height", VALUE( value::Int,, restored->GetHeight() ) },
			{ "half_width", VALUE( value::Int,, half_width ) },
			{ "tile_count", VALUE( value::Int,, cells.size() ) },
			{ "links", VALUE( value::Bool,, links ) },
			{ "roundtrip", VALUE( value::Bool,, restored->m_tiles->Serialize().ToString() == bytes.ToString() ) },
			{ "rejects_single_row", VALUE( value::Bool,, rejects_single_row ) },
			{ "polar_zero", VALUE( value::Bool,, polar_zero ) },
			{ "rng_preserved", VALUE( value::Bool,, rng_preserved ) },
		} );
	}
	Value* GeneratedMapProbe( GSE_CALLABLE ) {
		const auto& settings = state->m_settings.global.map;
		if ( ( settings.type != backend::settings::MapSettings::MT_RANDOM && settings.type != backend::settings::MapSettings::MT_CUSTOM ) ||
			settings.size_x < 4 || settings.size_x > 128 || settings.size_x % 2 || settings.size_y < 2 || settings.size_y > 64 ) {
			GSE_ERROR( EC.INVALID_CALL, "generation probe requires bounded generated-map inputs" );
		}
		const auto before = settings.Serialize().ToString();
		const auto random_before = game.GetRandom()->GetStateString();
		const auto fixture_before = Snapshot();
		const auto map_before = game.m_map->m_tiles->Serialize().ToString();
		const auto requests_before = game.m_pending_frontend_requests->size();
		int64_t width = 0, height = 0, half_width = 0, tile_count = 0;
		bool links = true, roundtrip = false, requested_preserved = false, consumed_random = false;
		{
			// Exercise real terrain generation without replacing this fixture's
			// live map or consuming its RNG. A separate fixture owns generation's
			// loader requests and temporary native graph, including on exceptions.
			auto scratch = std::make_shared< ProductionFixture >( GSE_CALL, false );
			scratch->game.GetRandom()->SetSeed( 17 ); // Declared candidate-only terrain input.
			const auto generation_random_before = scratch->game.GetRandom()->GetStateString();
			backend::settings::MapSettings requested;
			requested.Deserialize( settings.Serialize() );
			std::unique_ptr< backend::map::Map > generated( new backend::map::Map( &scratch->game, false ) );
			std::atomic< bool > canceled{ false };
			const auto status = generated->Generate( &requested, canceled );
			if ( status != backend::map::Map::EC_NONE ) {
				GSE_ERROR( EC.INVALID_CALL, "native generation failed: " + backend::map::Map::GetErrorString( status ) );
			}
			const auto bytes = generated->m_tiles->Serialize();
			std::unique_ptr< backend::map::Map > restored( new backend::map::Map( &scratch->game, false ) );
			auto input = bytes;
			if ( restored->LoadFromBuffer( input ) != backend::map::Map::EC_NONE ) {
				GSE_ERROR( EC.INVALID_CALL, "generated native grid did not decode" );
			}
			const auto cells = restored->m_tiles->GetVector( canceled );
			width = restored->GetWidth(); height = restored->GetHeight(); tile_count = cells.size();
			for ( const auto* tile : cells ) {
				if ( tile->coord.y == 0 ) { ++half_width; }
				links = links && tile->E->W == tile && tile->W->E == tile && tile->elevation.right == tile->E->elevation.left;
			}
			roundtrip = restored->m_tiles->Serialize().ToString() == bytes.ToString();
			requested_preserved = requested.Serialize().ToString() == before;
			consumed_random = scratch->game.GetRandom()->GetStateString() != generation_random_before;
		}
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "width", VALUE( value::Int,, width ) }, { "height", VALUE( value::Int,, height ) },
			{ "half_width", VALUE( value::Int,, half_width ) }, { "tile_count", VALUE( value::Int,, tile_count ) },
			{ "links", VALUE( value::Bool,, links ) }, { "roundtrip", VALUE( value::Bool,, roundtrip ) },
			{ "settings_preserved", VALUE( value::Bool,, settings.Serialize().ToString() == before && requested_preserved ) },
			{ "rng_preserved", VALUE( value::Bool,, game.GetRandom()->GetStateString() == random_before ) },
			{ "fixture_preserved", VALUE( value::Bool,, Snapshot() == fixture_before && game.m_map->m_tiles->Serialize().ToString() == map_before && game.m_pending_frontend_requests->size() == requests_before ) },
			{ "generation_consumed_rng", VALUE( value::Bool,, consumed_random ) },
		} );
	}
	Value* MapMeshProbe( GSE_CALLABLE ) {
		const auto& config = state->m_settings.global.map;
		if ( config.size_x < 4 || config.size_x > 512 || config.size_x % 2 || config.size_y < 2 || config.size_y > 256 ) {
			GSE_ERROR( EC.INVALID_CALL, "mesh probe requires bounded configured dimensions" );
		}
		// Real mesh allocation and final tile pass, with synthetic all-water
		// tile state. Textures, earlier generation passes and graphics are absent.
		std::unique_ptr< backend::map::Map > source( new backend::map::Map( &game, false ) );
		source->m_tiles = new backend::map::tile::Tiles( source.get(), uint32_t( config.size_x ), uint32_t( config.size_y ) );
		source->m_tiles->Clear();
		source->m_map_state = new backend::map::MapState();
		auto* ms = source->m_map_state;
		ms->dimensions = { uint32_t( config.size_x ), uint32_t( config.size_y ) };
		ms->variables.texture_scaling = { 1.0f, 1.0f };
		ms->first_run = true;
		std::atomic< bool > cancel{ false };
		ms->LinkTileStates( cancel );
		source->InitMeshes();
		// Ordinary meshes are transferred to frontend actors. This fixture
		// has no frontend, so it owns both allocations even if the pass throws.
		std::unique_ptr< types::mesh::Render > terrain( source->m_meshes.terrain );
		std::unique_ptr< types::mesh::Data > data( source->m_meshes.terrain_data );
		backend::map::module::Finalize finalize( source.get() );
		for ( auto* tile : source->m_tiles->GetVector( cancel ) ) {
			tile->is_water_tile = true;
			finalize.GenerateTile( tile, ms->At( tile->coord.x, tile->coord.y ), ms );
		}
		terrain->Finalize();
		data->Finalize();
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "vertices", VALUE( value::Int,, terrain->GetVertexCount() ) },
			{ "surfaces", VALUE( value::Int,, terrain->GetSurfaceCount() ) },
			{ "data_vertices", VALUE( value::Int,, data->GetVertexCount() ) },
			{ "data_surfaces", VALUE( value::Int,, data->GetSurfaceCount() ) },
		} );
	}
	std::string RulesSettingsSnapshot( const std::string& kind ) {
		const auto bytes = state->m_settings.global.rules.Serialize().ToString();
		if ( kind == "current" ) { return bytes; }
		if ( kind == "legacy" ) { return ""; }
		if ( kind == "legacy_nutrient" ) {
			types::Buffer legacy; legacy.WriteInt( state->m_settings.global.rules.GetNutrientCostFactor() ); return legacy.ToString();
		}
		if ( kind == "legacy_costs" ) {
			types::Buffer legacy; legacy.WriteInt( state->m_settings.global.rules.GetNutrientCostFactor() );
			legacy.WriteInt( state->m_settings.global.rules.GetMineralCostFactor() ); return legacy.ToString();
		}
		if ( kind.rfind( "world_", 0 ) == 0 ) {
			const auto& rules = state->m_settings.global.rules;
			types::Buffer invalid; invalid.WriteInt( rules.GetNutrientCostFactor() ); invalid.WriteInt( rules.GetMineralCostFactor() );
			invalid.WriteString( kind == "world_tag" ? "unknown-world-version" : "world-sizes-v1" );
			invalid.WriteInt( kind == "world_count" ? 6 : 5 );
			for ( size_t level = 0; level < rules.GetWorldSizes().size(); ++level ) {
				const auto& size = rules.GetWorldSizes()[level]; const bool last = level == 4;
				invalid.WriteString( last && kind == "world_name" ? "" : size.name ); invalid.WriteString( size.description );
				if ( last && kind == "world_type" ) { invalid.WriteString( "28" ); }
				else { invalid.WriteInt( last && kind == "world_width" ? 3 : size.size_x ); }
				invalid.WriteInt( last && kind == "world_height" ? 3 : size.size_y );
			}
			return invalid.ToString();
		}
		if ( kind == "truncated" ) { return bytes.substr( 0, bytes.size() - 1 ); }
		if ( kind == "trailing" ) { return bytes + "trailing"; }
		types::Buffer invalid;
		if ( kind == "invalid_low" ) { invalid.WriteInt( 0 ); }
		else if ( kind == "invalid_high" ) { invalid.WriteInt( 101 ); }
		else if ( kind == "wrong_type" ) { invalid.WriteString( "11" ); }
		else if ( kind == "mineral_invalid_low" || kind == "mineral_invalid_high" || kind == "mineral_wrong_type" || kind == "mineral_truncated" || kind == "mineral_trailing" ) {
			invalid.WriteInt( state->m_settings.global.rules.GetNutrientCostFactor() );
			if ( kind == "mineral_wrong_type" ) { invalid.WriteString( "11" ); }
			else { invalid.WriteInt( kind == "mineral_invalid_low" ? 0 : kind == "mineral_invalid_high" ? 101 : 11 ); }
			const auto malformed = invalid.ToString();
			if ( kind == "mineral_truncated" ) { return malformed.substr( 0, malformed.size() - 1 ); }
			if ( kind == "mineral_trailing" ) { return malformed + "trailing"; }
		}
		else { THROW( "unknown fixture rules settings snapshot kind" ); }
		return invalid.ToString();
	}
	Value* RulesRecordProbe( GSE_CALLABLE ) {
		auto record = state->m_settings.global.rules.Serialize();
		const auto nutrient = record.ReadInt();
		const auto mineral = record.ReadInt();
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "nutrient", VALUE( value::Int,, nutrient ) }, { "mineral", VALUE( value::Int,, mineral ) },
			{ "exhausted", VALUE( value::Bool,, record.lenr == record.lenw ) },
		} );
	}
	void RestoreRulesSettings( const std::string& bytes ) {
		state->m_settings.global.rules.Deserialize( types::Buffer( bytes ) );
	}
	std::string GlobalSettingsSnapshot( const std::string& kind ) {
		const auto& settings = state->m_settings.global;
		if ( kind == "current" ) { return settings.Serialize().ToString(); }
		types::Buffer result;
		result.WriteString( settings.map.Serialize().ToString() );
		if ( kind == "legacy_rules" ) { result.WriteString( "" ); }
		else if ( kind == "legacy_nutrient_rules" ) {
			types::Buffer legacy; legacy.WriteInt( settings.rules.GetNutrientCostFactor() ); result.WriteString( legacy.ToString() );
		}
		else if ( kind == "invalid_rules" ) {
			types::Buffer invalid; invalid.WriteInt( 101 ); result.WriteString( invalid.ToString() );
		}
		else if ( kind == "invalid_mineral_rules" ) {
			types::Buffer invalid; invalid.WriteInt( settings.rules.GetNutrientCostFactor() ); invalid.WriteInt( 101 ); result.WriteString( invalid.ToString() );
		}
		else if ( kind == "invalid_world_rules" ) { result.WriteString( RulesSettingsSnapshot( "world_width" ) ); }
		else if ( kind == "truncated_name" || kind == "invalid_difficulty" || kind == "invalid_difficulty_wide" ) { result.WriteString( settings.rules.Serialize().ToString() ); }
		else { THROW( "unknown fixture global settings snapshot kind" ); }
		result.WriteInt( kind == "invalid_difficulty" ? 999 : kind == "invalid_difficulty_wide" ? 4294967293LL : settings.difficulty_level );
		result.WriteString( settings.game_name );
		const auto bytes = result.ToString();
		return kind == "truncated_name" ? bytes.substr( 0, bytes.size() - 1 ) : bytes;
	}
	void RestoreGlobalSettings( const std::string& bytes ) {
		state->m_settings.global.Deserialize( types::Buffer( bytes ) );
	}
	Value* StateRulesWireProbe( GSE_CALLABLE ) {
		// Global settings normally arrive before the receiving world exists.
		// These dedicated States have no players/bases retaining faction pointers;
		// exercise the real State wire without replacing the live fixture graph.
		auto source = std::unique_ptr< backend::State >( new backend::State( gc_space, ctx, nullptr, false ) );
		auto target = std::unique_ptr< backend::State >( new backend::State( gc_space, ctx, nullptr, false ) );
		auto& from = source->m_settings.global;
		auto& to = target->m_settings.global;
		from.map.size_x = 68; from.map.size_y = 34; from.map.preset_level = 0;
		from.rules.SetNutrientCostFactor( 17 ); from.rules.SetMineralCostFactor( 19 ); from.rules.SetTerraformingIgnoreTechnologies( false ); from.game_name = "Source wire";
		const auto worlds_before = state->m_settings.global.rules.GetWorldSizes();
		if ( state->m_settings.global.rules.HasWorldSizes() ) { from.rules.SetWorldSizes( worlds_before ); }
		to.map.size_x = 112; to.map.size_y = 56; to.map.preset_level = 2;
		to.rules.SetNutrientCostFactor( 23 ); to.rules.SetMineralCostFactor( 31 ); to.game_name = "Previous target";
		source->GetFM()->Add( new backend::faction::Faction( "WIRE_SOURCE", "Wire Source" ) );
		target->GetFM()->Add( new backend::faction::Faction( "WIRE_OLD", "Old Target" ) );
		source->GetFM()->Get( "WIRE_SOURCE" )->SetIdentity( { "Wire Pilot", "Wire Guild", "Wirefolk", "Orbital", "Navigator", "brisk" } );
		source->GetFM()->Get( "WIRE_SOURCE" )->SetSocialRatings( 2, -3 );
		source->GetFM()->Get( "WIRE_SOURCE" )->SetStartingTechnologies( { "SyntheticA", "SyntheticB" } );
		auto* wrapper = static_cast< value::Object* >( to.rules.Wrap( GSE_CALL ) );
		auto* read = static_cast< value::Callable* >( wrapper->Get( "get_nutrient_cost_factor" ) );
		auto* mineral_read = static_cast< value::Callable* >( wrapper->Get( "get_mineral_cost_factor" ) );
		auto* worlds_read = static_cast< value::Callable* >( wrapper->Get( "get_world_sizes" ) );
		auto* policy_read = static_cast< value::Callable* >( wrapper->Get( "get_terraforming_policy" ) );
		const auto wire = source->Serialize().ToString();
		target->Deserialize( types::Buffer( wire ) );
		auto* read_value = read->Run( GSE_CALL, {} );
		const bool aliases = read_value->type == VT_INT && static_cast< value::Int* >( read_value )->value == 17;
		auto* mineral_read_value = mineral_read->Run( GSE_CALL, {} );
		const bool mineral_aliases = mineral_read_value->type == VT_INT && static_cast< value::Int* >( mineral_read_value )->value == 19;
		const bool mineral_received = to.rules.GetMineralCostFactor() == 19;
		const bool worlds_received = to.rules.GetWorldSizes() == worlds_before && to.rules.HasWorldSizes() == from.rules.HasWorldSizes();
		const bool worlds_aliases = backend::rules::Rules::DecodeWorldSizes( GSE_CALL, worlds_read->Run( GSE_CALL, {} ) ) == worlds_before;
		auto* policy = static_cast< value::Object* >( policy_read->Run( GSE_CALL, {} ) );
		const bool policy_received = !to.rules.IgnoreTerraformingTechnologies() && !static_cast< value::Bool* >( policy->Get( "ignore_technologies" ) )->value;
		const bool received = policy_received && to.map.size_x == 68 && to.map.size_y == 34 && to.map.preset_level == 0 &&
			to.rules.GetNutrientCostFactor() == 17 && to.game_name == "Source wire";
		const bool factions = target->GetFM()->Get( "WIRE_SOURCE" ) && !target->GetFM()->Get( "WIRE_OLD" ) &&
			target->GetFM()->Get( "WIRE_SOURCE" ) != source->GetFM()->Get( "WIRE_SOURCE" );
		const bool identity_received = factions && target->GetFM()->Get( "WIRE_SOURCE" )->GetIdentity() ==
			source->GetFM()->Get( "WIRE_SOURCE" )->GetIdentity() && target->GetFM()->Get( "WIRE_SOURCE" )->m_name == "Wire Guild";
		const bool roundtrip = target->Serialize().ToString() == wire;
		const bool ratings_received = factions && target->GetFM()->Get( "WIRE_SOURCE" )->m_growth == 2 && target->GetFM()->Get( "WIRE_SOURCE" )->m_industry == -3;
		const bool starting_technologies_received = factions && target->GetFM()->Get( "WIRE_SOURCE" )->GetStartingTechnologies() == source->GetFM()->Get( "WIRE_SOURCE" )->GetStartingTechnologies();
		from.map.preset_level = 4; from.rules.SetNutrientCostFactor( 29 ); from.rules.SetMineralCostFactor( 37 ); from.game_name = "Changed sender";
		auto changed_worlds = worlds_before; changed_worlds[0].name = "Changed sender world"; from.rules.SetWorldSizes( changed_worlds );
		source->GetFM()->Get( "WIRE_SOURCE" )->SetIdentity( { "Changed sender", "Changed guild", "Otherfolk", "Distant", "Captain", "quiet" } );
		source->GetFM()->Get( "WIRE_SOURCE" )->SetSocialRatings( -1, 4 );
		source->GetFM()->Get( "WIRE_SOURCE" )->SetStartingTechnologies( { "ChangedSender" } );
		const bool independent = target->Serialize().ToString() == wire && to.rules.GetNutrientCostFactor() == 17;
		const bool mineral_independent = target->Serialize().ToString() == wire && to.rules.GetMineralCostFactor() == 19;
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "received", VALUE( value::Bool,, received ) }, { "aliases", VALUE( value::Bool,, aliases ) },
			{ "factions", VALUE( value::Bool,, factions ) }, { "roundtrip", VALUE( value::Bool,, roundtrip ) },
			{ "identity_received", VALUE( value::Bool,, identity_received ) },
			{ "ratings_received", VALUE( value::Bool,, ratings_received ) },
			{ "starting_technologies_received", VALUE( value::Bool,, starting_technologies_received ) },
			{ "independent", VALUE( value::Bool,, independent ) },
			{ "mineral_received", VALUE( value::Bool,, mineral_received ) },
			{ "mineral_aliases", VALUE( value::Bool,, mineral_aliases ) },
			{ "mineral_independent", VALUE( value::Bool,, mineral_independent ) },
			{ "worlds_received", VALUE( value::Bool,, worlds_received ) }, { "worlds_aliases", VALUE( value::Bool,, worlds_aliases ) },
			{ "worlds_independent", VALUE( value::Bool,, to.rules.GetWorldSizes() == worlds_before && target->Serialize().ToString() == wire ) },
		} );
	}
	void ApplyFactionEconomy( GSE_CALLABLE, const value::object_properties_t& values ) {
		owner->GetFaction()->SetEconomyBonuses( backend::faction::Faction::ParseEconomyBonuses( GSE_CALL, values ) );
	}

	Value* ApplyFactionIdentity( GSE_CALLABLE, const std::vector< Value* >& values ) {
		auto* faction = owner->GetFaction();
		faction->SetIdentity( backend::faction::Faction::ParseIdentity( GSE_CALL, values ) );
		return faction->Wrap( GSE_CALL );
	}
	Value* ApplyFactionRatings( GSE_CALLABLE, const value::object_properties_t& values ) {
		const auto ratings = backend::faction::Faction::ParseSocialRatings( GSE_CALL, values );
		auto* faction = owner->GetFaction(); faction->SetSocialRatings( ratings[ 0 ], ratings[ 1 ] );
		return faction->Wrap( GSE_CALL );
	}
	Value* ApplyFactionStartingTechnologies( GSE_CALLABLE, const std::vector< Value* >& values ) {
		owner->GetFaction()->SetStartingTechnologies( backend::faction::Faction::ParseStartingTechnologies( GSE_CALL, values ) );
		return owner->GetFaction()->Wrap( GSE_CALL );
	}
	Value* FactionIdentityCodec( GSE_CALLABLE ) {
		auto* source = owner->GetFaction();
		const auto wire = source->Serialize().ToString();
		backend::faction::Faction receiving;
		receiving.Deserialize( types::Buffer( wire ) );
		const bool roundtrip = receiving.Serialize().ToString() == wire;
		const bool received = receiving.GetEconomyBonuses().starting_energy == source->GetEconomyBonuses().starting_energy &&
			receiving.GetEconomyBonuses().terraform_cost_halved == source->GetEconomyBonuses().terraform_cost_halved &&
			receiving.GetStartingTechnologies() == source->GetStartingTechnologies() && receiving.GetIdentity() == source->GetIdentity() && receiving.m_name == source->m_name &&
			receiving.m_growth == source->m_growth && receiving.m_industry == source->m_industry;
		auto changed = receiving.GetIdentity(); changed[ 0 ] = "Changed receiver"; receiving.SetIdentity( changed );
		const bool independent = source->Serialize().ToString() == wire;
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "received", VALUE( value::Bool,, received ) }, { "roundtrip", VALUE( value::Bool,, roundtrip ) },
			{ "independent", VALUE( value::Bool,, independent ) },
		} );
	}
	Value* WorldSizesCopyProbe( GSE_CALLABLE ) {
		const auto& source = state->m_settings.global.rules; const auto before = source.GetWorldSizes();
		auto constructed = std::make_unique< backend::rules::Default >( source );
		backend::rules::Default assigned;
		auto* alias = static_cast< value::Object* >( assigned.Wrap( GSE_CALL ) );
		auto* read = static_cast< value::Callable* >( alias->Get( "get_world_sizes" ) );
		assigned = *constructed;
		const bool copied = constructed->GetWorldSizes() == before && assigned.GetWorldSizes() == before &&
			constructed->Serialize().ToString() == source.Serialize().ToString() && assigned.Serialize().ToString() == source.Serialize().ToString();
		const bool aliases = backend::rules::Rules::DecodeWorldSizes( GSE_CALL, read->Run( GSE_CALL, {} ) ) == before;
		auto changed = before; changed[0].name = "Constructed copy"; constructed->SetWorldSizes( changed );
		changed[0].name = "Assigned copy"; assigned.SetWorldSizes( changed );
		const bool independent = source.GetWorldSizes() == before && constructed->GetWorldSizes()[0].name == "Constructed copy" &&
			assigned.GetWorldSizes()[0].name == "Assigned copy";
		const bool live = backend::rules::Rules::DecodeWorldSizes( GSE_CALL, read->Run( GSE_CALL, {} ) ) == assigned.GetWorldSizes();
		auto* wrapper = static_cast< value::Object* >( constructed->Wrap( GSE_CALL ) );
		auto* saved = static_cast< value::Callable* >( wrapper->Get( "get_world_sizes" ) );
		constructed.reset(); bool rejected = false;
		try { saved->Run( GSE_CALL, {} ); } catch ( const std::exception& ) { rejected = true; }
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "copied", VALUE( value::Bool,, copied ) }, { "aliases", VALUE( value::Bool,, aliases && live ) },
			{ "independent", VALUE( value::Bool,, independent ) }, { "lifetime", VALUE( value::Bool,, rejected ) },
		} );
	}
	Value* ReadSavedLandmark( GSE_CALLABLE, const std::string& bytes, const int64_t x, const int64_t y ) {
		auto receiving = std::unique_ptr< backend::map::Map >( new backend::map::Map( &game, false ) );
		types::Buffer buffer( bytes );
		if ( receiving->LoadFromBuffer( buffer ) != backend::map::Map::EC_NONE || x < 0 || y < 0 || uint64_t( x ) >= receiving->GetWidth() || uint64_t( y ) >= receiving->GetHeight() || x % 2 != y % 2 ) {
			GSE_ERROR( EC.INVALID_CALL, "Invalid map checkpoint or landmark coordinate" );
		}
		return VALUE( value::String, , receiving->GetTilesPtr()->landmarks.Get( y * ( receiving->GetWidth() / 2 ) + x / 2 ) );
	}
	Value* CanonicalTerrainCodecProbe( GSE_CALLABLE ) {
		auto* original = game.GetMap();
		const auto before = original->GetTilesPtr()->Serialize().ToString();
		auto receiving = std::unique_ptr< backend::map::Map >( new backend::map::Map( &game, false ) );
		types::Buffer wire( before );
		if ( receiving->LoadFromBuffer( wire ) != backend::map::Map::EC_NONE ) { THROW( "Canonical terrain receiving map rejected a valid snapshot" ); }
		const bool roundtrip = receiving->GetTilesPtr()->Serialize().ToString() == before;
		for ( size_t y = 0; y < receiving->GetHeight(); ++y ) {
			for ( size_t x = y % 2; x < receiving->GetWidth(); x += 2 ) { receiving->GetTile( x, y )->Update(); }
		}
		const bool stable = receiving->GetTilesPtr()->Serialize().ToString() == before;
		types::Buffer malformed; malformed.WriteInt( original->GetWidth() ); malformed.WriteInt( original->GetHeight() );
		for ( size_t y = 0; y < original->GetHeight(); ++y ) {
			for ( size_t x = y % 2; x < original->GetWidth(); x += 2 ) {
				const auto tile = original->GetTile( x, y )->Serialize().ToString();
				malformed.WriteString( x == 2 && y == 2 ? tile.substr( 0, tile.size() - 1 ) : tile );
			}
		}
		malformed.WriteBool( false );
		const bool rejected = receiving->LoadFromBuffer( malformed ) == backend::map::Map::EC_MAPFILE_FORMAT_ERROR && receiving->GetTilesPtr()->Serialize().ToString() == before;
		*receiving->GetTile( 2, 2 )->elevation.left += 17; receiving->GetTile( 2, 2 )->Update();
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "roundtrip", VALUE( value::Bool,, roundtrip ) }, { "stable", VALUE( value::Bool,, stable ) },
			{ "malformed_rejected", VALUE( value::Bool,, rejected ) },
			{ "independent", VALUE( value::Bool,, original->GetTilesPtr()->Serialize().ToString() == before ) },
		} );
	}
	std::shared_ptr< ProductionFixture > ReceiveHeightWorld( GSE_CALLABLE, const std::string& legacy_map = {}, const std::string& legacy_unit = {} ) {
		if ( !owner || !local_player || !game.m_um || !game.m_tm || state->m_slots->GetCount() != 2 ) { GSE_ERROR( EC.INVALID_CALL, "Height receiver requires the declared complete two-player mechanics world" ); }
		const auto player_bases = Snapshot(); auto terrain = legacy_map.empty() ? game.m_map->GetTilesPtr()->Serialize() : types::Buffer( legacy_map );
		types::Buffer units; game.m_um->Serialize( units ); types::Buffer resources; game.m_rm->Serialize( resources );
		const auto local = local_player->Serialize(); const auto global = state->m_settings.global.Serialize();
		const auto random = game.GetRandom()->GetState(); const auto base_id = backend::base::Base::GetNextId(); const auto unit_id = backend::unit::Unit::GetNextId();
		auto receiving = std::make_shared< ProductionFixture >( GSE_CALL, false );
		receiving->EnableEconomy();
		if ( receiving->game.m_map->LoadFromBuffer( terrain ) != backend::map::Map::EC_NONE ) { GSE_ERROR( EC.INVALID_CALL, "Actual receiving height grid failed" ); }
		receiving->game.m_um = new backend::unit::UnitManager( &receiving->game, false );
		receiving->game.m_um->Deserialize( GSE_CALL, units ); receiving->Load( GSE_CALL, player_bases );
		if ( !legacy_unit.empty() ) {
			std::vector< size_t > ids; for ( const auto& entry : receiving->game.m_um->GetUnits() ) { ids.push_back( entry.first ); }
			for ( const auto id : ids ) { receiving->game.m_um->DespawnUnit( GSE_CALL, id ); }
			auto bytes = types::Buffer( legacy_unit ); auto* restored = backend::unit::Unit::Deserialize( GSE_CALL, bytes, receiving->game.m_um );
			if ( bytes.lenr != bytes.lenw ) { delete restored; GSE_ERROR( EC.INVALID_CALL, "Trailing legacy unit fixture data" ); }
			receiving->game.m_um->SpawnUnit( GSE_CALL, restored );
		}
		receiving->local_player->Deserialize( local );
		auto* decoded_local_faction = receiving->local_player->GetFaction();
		if ( decoded_local_faction->m_id == receiving->owner->GetFaction()->m_id ) {
			if ( decoded_local_faction->Serialize().ToString() != receiving->owner->GetFaction()->Serialize().ToString() ) { GSE_ERROR( EC.INVALID_CALL, "Fixture receiver requires consistent shared faction definitions" ); }
			receiving->local_player->SetFaction( receiving->owner->GetFaction() ); delete decoded_local_faction;
		} else { receiving->state->GetFM()->Add( decoded_local_faction ); }
		receiving->state->m_settings.global.Deserialize( global );
		receiving->game.m_rm->Deserialize( resources ); receiving->game.GetRandom()->SetState( random );
		backend::base::Base::SetNextId( base_id ); backend::unit::Unit::SetNextId( unit_id );
		return receiving;
	}

	Value* ConstructionOwnerBindingProbe( GSE_CALLABLE ) {
		const auto before = game.GetMap()->GetTilesPtr()->Serialize().ToString();
		const auto wire = [ & ]( const int64_t construction_owner ) {
			types::Buffer encoded; encoded.WriteInt( game.GetMap()->GetWidth() ); encoded.WriteInt( game.GetMap()->GetHeight() );
			for ( size_t y = 0; y < game.GetMap()->GetHeight(); ++y ) {
				for ( size_t x = y % 2; x < game.GetMap()->GetWidth(); x += 2 ) {
					auto tile = game.GetMap()->GetTile( x, y )->Serialize();
					if ( x == 2 && y == 2 ) {
						// Authored sensor input is twelve ordinary fields, with no
						// existing provenance/owner extension to overwrite or guess.
						if ( tile.lenw != 12 * 14 ) { THROW( "Owner wire probe requires the declared ownerless sensor profile" ); }
						tile.WriteBool( false ); tile.WriteString( "terraform-owners-v1" );
						for ( const auto& name : backend::map::tile::Tile::s_terraforming_names ) { tile.WriteInt( name == "sensor" ? construction_owner : -1 ); }
					}
					encoded.WriteString( tile.ToString() );
				}
			}
			encoded.WriteBool( false ); return encoded;
		};
		const auto valid_bytes = wire( owner->GetSlot()->GetIndex() ).ToString();
		auto valid_input = types::Buffer( valid_bytes );
		auto valid = backend::map::Map::LoadWorldTerrain( &game, valid_input, false );
		const bool preserved = valid && valid->GetTilesPtr()->Serialize().ToString() == valid_bytes;
		bool raw_preserved = true, rejected = true;
		// Economy fixtures register both slots 0 and 1. Neither 2 nor 7
		// belongs to that roster, and both rejection paths must execute.
		for ( const int64_t absent : { int64_t( 2 ), int64_t( 7 ) } ) {
			const auto bytes = wire( absent ).ToString(); auto input = types::Buffer( bytes );
			auto detached = std::unique_ptr< backend::map::Map >( new backend::map::Map( &game, false ) );
			raw_preserved = raw_preserved && detached->LoadFromBuffer( input ) == backend::map::Map::EC_NONE && detached->GetTilesPtr()->Serialize().ToString() == bytes;
			auto live_input = types::Buffer( bytes );
			const bool rejected_owner = !backend::map::Map::LoadWorldTerrain( &game, live_input, false );
			rejected = rejected_owner && rejected;
		}
		auto legacy_input = types::Buffer( before );
		auto legacy = backend::map::Map::LoadWorldTerrain( &game, legacy_input, false );
		const bool unknown_preserved = legacy && legacy->GetTilesPtr()->Serialize().ToString() == before;
		// Truncate inside a tile, rather than removing only the legacy
		// validation footer which Tiles::Deserialize deliberately ignores.
		auto malformed = types::Buffer( valid_bytes.substr( 0, valid_bytes.size() / 2 ) );
		const bool malformed_rejected = !backend::map::Map::LoadWorldTerrain( &game, malformed, false );
		const auto prefix = g_engine->GetConfig()->GetPrefix(); util::FS::CreateDirectoryIfNotExists( prefix );
		const auto path = prefix + "/fixture-construction-owner-import.gsm";
		util::FinallyGuard cleanup( [ & ](){ std::remove( path.c_str() ); } );
		auto imported = std::unique_ptr< backend::map::Map >( new backend::map::Map( &game, false ) );
		const bool portable = valid && valid->SaveToFile( path ) == backend::map::Map::EC_NONE && imported->LoadFromFile( path ) == backend::map::Map::EC_NONE && imported->GetTilesPtr()->Serialize().ToString() == before;
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "valid_world_preserved", VALUE( value::Bool,, preserved ) }, { "unknown_preserved", VALUE( value::Bool,, unknown_preserved ) },
			{ "detached_codec_preserved", VALUE( value::Bool,, raw_preserved ) }, { "nonlive_world_rejected", VALUE( value::Bool,, rejected ) },
			{ "malformed_world_rejected", VALUE( value::Bool,, malformed_rejected ) }, { "portable_flags_preserved_owners_unknown", VALUE( value::Bool,, portable ) },
			{ "source_unchanged", VALUE( value::Bool,, game.GetMap()->GetTilesPtr()->Serialize().ToString() == before ) },
		} );
	}
	Value* ReceivedEnergyTurnProbe( GSE_CALLABLE ) {
		const auto before = owner->Serialize().ToString();
		bool past = false, current = false, legacy = false, future = false, decoded_future = false, unchanged = true;
		for ( const int mode : { 0, 1, 2, 3 } ) {
			// Match Client's roster-first receive order using actual Slot/Player
			// wire; only the last player's declared stamp differs in the red case.
			auto receiving = std::make_unique< ProductionFixture >( GSE_CALL, false, false, "Receiver", 4, 4 );
			types::Buffer roster; roster.WriteInt( 7 );
			for ( size_t id = 0; id < 7; ++id ) {
				auto player = std::make_unique< backend::Player >( owner.get() );
				player->m_energy_credits = mode == 2 ? 0 : 40 + id;
				player->m_energy_income_turn = mode == 0 ? 2 : mode == 2 ? 0 : 3;
				if ( mode == 3 && id == 6 ) { player->m_energy_income_turn = 4; }
				player->m_energy_initialized = mode != 2;
				player->m_energy_initialization_allowed = false;
				types::Buffer slot; slot.WriteInt( backend::slot::Slot::SS_PLAYER );
				slot.WriteString( player->Serialize().ToString() ); slot.WriteInt( 0 ); slot.WriteString( "" );
				roster.WriteString( slot.ToString() );
			}
			receiving->state->m_slots->Deserialize( roster );
			for ( auto& slot : receiving->state->m_slots->GetSlots() ) { receiving->state->AddPlayer( slot.GetPlayer() ); }
			const auto roster_before = receiving->state->m_slots->Serialize().ToString();
			const auto turn_before = receiving->game.m_current_turn.GetId();
			const bool valid = receiving->game.ValidateReceivedEnergyTurn( 3 );
			if ( mode == 0 ) { past = valid; }
			if ( mode == 1 ) { current = valid; }
			if ( mode == 2 ) { legacy = valid && !receiving->state->m_slots->GetSlot( 6 ).GetPlayer()->IsEnergyInitialized(); }
			if ( mode == 3 ) { future = !valid; decoded_future = receiving->state->m_slots->GetSlot( 6 ).GetPlayer()->GetEnergyIncomeTurn() == 4; }
			unchanged = unchanged && receiving->state->m_slots->Serialize().ToString() == roster_before && receiving->game.m_current_turn.GetId() == turn_before;
		}
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "past_accepted", VALUE( value::Bool,, past ) }, { "current_accepted", VALUE( value::Bool,, current ) },
			{ "legacy_unfunded_accepted", VALUE( value::Bool,, legacy ) }, { "future_last_player_rejected", VALUE( value::Bool,, future ) },
			{ "detached_future_preserved", VALUE( value::Bool,, decoded_future ) }, { "roster_and_turn_unchanged", VALUE( value::Bool,, unchanged ) },
			{ "source_unchanged", VALUE( value::Bool,, owner->Serialize().ToString() == before ) },
		} );
	}
	Value* EnergyCodecProbe( GSE_CALLABLE ) {
		const auto before = owner->Serialize().ToString();
		auto copy = std::make_unique< backend::Player >( owner.get() );
		auto receiving = std::make_unique< backend::Player >( types::Buffer( before ) );
		const bool copied = copy->Serialize().ToString() == before && copy->GetEnergyCredits() == owner->GetEnergyCredits() &&
			copy->GetEnergyIncomeTurn() == owner->GetEnergyIncomeTurn() && copy->IsEnergyInitialized() == owner->IsEnergyInitialized();
		const bool roundtrip = receiving->Serialize().ToString() == before && receiving->GetEnergyCredits() == owner->GetEnergyCredits() &&
			receiving->GetEnergyIncomeTurn() == owner->GetEnergyIncomeTurn() && receiving->IsEnergyInitialized() == owner->IsEnergyInitialized();
		auto* wrapper = static_cast< value::Object* >( copy->Wrap( GSE_CALL ) );
		auto* read = static_cast< value::Callable* >( wrapper->Get( "get_energy_state" ) );
		copy.reset(); bool lifetime = false;
		try { read->Run( GSE_CALL, {} ); } catch ( const std::exception& ) { lifetime = true; }
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "copy", VALUE( value::Bool,, copied ) }, { "roundtrip", VALUE( value::Bool,, roundtrip ) },
			{ "lifetime", VALUE( value::Bool,, lifetime ) }, { "unchanged", VALUE( value::Bool,, owner->Serialize().ToString() == before ) },
		} );
	}
	Value* TerraformingPolicyProbe( GSE_CALLABLE ) {
		backend::rules::Default source;
		const auto legacy = source.Serialize().ToString();
		source.SetTerraformingIgnoreTechnologies( false ); source.SetBlindResearch( false );
		const auto wire = source.Serialize().ToString();
		auto copied = std::make_unique< backend::rules::Default >( source );
		backend::rules::Default target;
		auto* wrapper = static_cast< value::Object* >( target.Wrap( GSE_CALL ) );
		auto* read = static_cast< value::Callable* >( wrapper->Get( "get_terraforming_policy" ) );
		target = source;
		const auto reads = [ & ]( const bool expected ) {
			auto* result = static_cast< value::Object* >( read->Run( GSE_CALL, {} ) );
			return static_cast< value::Bool* >( result->Get( "ignore_technologies" ) )->value == expected;
		};
		const bool copy = !copied->IgnoreTerraformingTechnologies() && !target.IgnoreTerraformingTechnologies() && reads( false );
		target.SetTerraformingIgnoreTechnologies( true );
		const bool independent = !source.IgnoreTerraformingTechnologies() && !copied->IgnoreTerraformingTechnologies() && reads( true );
		target.Deserialize( types::Buffer( wire ) );
		const bool transfer = !target.IgnoreTerraformingTechnologies() && !target.IsBlindResearch() && reads( false ) && target.Serialize().ToString() == wire;
		bool malformed = true;
		for ( const auto& bad : { wire.substr( 0, wire.size() - 1 ), wire + "trailing" } ) {
			bool rejected = false; try { target.Deserialize( types::Buffer( bad ) ); } catch ( const std::exception& ) { rejected = true; }
			malformed = malformed && rejected && target.Serialize().ToString() == wire && reads( false );
		}
		target.Deserialize( types::Buffer( legacy ) );
		const bool legacy_default = target.IgnoreTerraformingTechnologies() && reads( true ) && target.Serialize().ToString() == legacy;
		auto* copied_wrapper = static_cast< value::Object* >( copied->Wrap( GSE_CALL ) );
		auto* stale = static_cast< value::Callable* >( copied_wrapper->Get( "get_terraforming_policy" ) );
		copied.reset(); bool lifetime = false;
		try { stale->Run( GSE_CALL, {} ); } catch ( const std::exception& ) { lifetime = true; }
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "copy", VALUE( value::Bool,, copy ) }, { "independent", VALUE( value::Bool,, independent ) },
			{ "transfer", VALUE( value::Bool,, transfer ) }, { "legacy_default", VALUE( value::Bool,, legacy_default ) },
			{ "malformed", VALUE( value::Bool,, malformed ) }, { "lifetime", VALUE( value::Bool,, lifetime ) },
		} );
	}
	Value* RulesCopyProbe( GSE_CALLABLE ) {
		auto& source = state->m_settings.global.rules;
		const auto before = source.GetNutrientCostFactor();
		const auto mineral_before = source.GetMineralCostFactor();
		auto constructed = std::make_unique< backend::rules::Default >( source );
		const bool constructor = constructed->GetNutrientCostFactor() == before;
		const bool mineral_constructor = constructed->GetMineralCostFactor() == mineral_before;
		auto assigned = std::make_unique< backend::rules::Default >();
		assigned->SetNutrientCostFactor( 19 );
		assigned->SetMineralCostFactor( 43 );
		auto* alias = static_cast< value::Object* >( assigned->Wrap( GSE_CALL ) );
		auto* read = static_cast< value::Callable* >( alias->Get( "get_nutrient_cost_factor" ) );
		auto* mineral_read = static_cast< value::Callable* >( alias->Get( "get_mineral_cost_factor" ) );
		*assigned = *constructed;
		const bool assignment = assigned->GetNutrientCostFactor() == before;
		const bool mineral_assignment = assigned->GetMineralCostFactor() == mineral_before;
		const auto read_factor = [ & ]() {
			auto* result = read->Run( GSE_CALL, {} );
			return result->type == VT_INT && static_cast< value::Int* >( result )->value == assigned->GetNutrientCostFactor();
		};
		bool aliases = read_factor();
		const auto read_mineral = [ & ]() {
			auto* result = mineral_read->Run( GSE_CALL, {} );
			return result->type == VT_INT && static_cast< value::Int* >( result )->value == assigned->GetMineralCostFactor();
		};
		bool mineral_aliases = read_mineral();
		constructed->SetNutrientCostFactor( 29 );
		assigned->SetNutrientCostFactor( 31 );
		constructed->SetMineralCostFactor( 37 );
		assigned->SetMineralCostFactor( 41 );
		const bool independent = source.GetNutrientCostFactor() == before && constructed->GetNutrientCostFactor() == 29 && assigned->GetNutrientCostFactor() == 31;
		const bool mineral_independent = source.GetMineralCostFactor() == mineral_before && constructed->GetMineralCostFactor() == 37 && assigned->GetMineralCostFactor() == 41;
		aliases = aliases && read_factor();
		mineral_aliases = mineral_aliases && read_mineral();
		auto* constructed_wrapper = static_cast< value::Object* >( constructed->Wrap( GSE_CALL ) );
		auto* saved_read = static_cast< value::Callable* >( constructed_wrapper->Get( "get_nutrient_cost_factor" ) );
		auto* saved_write = static_cast< value::Callable* >( constructed_wrapper->Get( "set_nutrient_cost_factor" ) );
		auto* mineral_saved_read = static_cast< value::Callable* >( constructed_wrapper->Get( "get_mineral_cost_factor" ) );
		auto* mineral_saved_write = static_cast< value::Callable* >( constructed_wrapper->Get( "set_mineral_cost_factor" ) );
		constructed.reset();
		bool read_rejected = false; bool write_rejected = false;
		try { saved_read->Run( GSE_CALL, {} ); } catch ( const std::exception& ) { read_rejected = true; }
		try { saved_write->Run( GSE_CALL, { VALUE( value::Int,, 11 ) } ); } catch ( const std::exception& ) { write_rejected = true; }
		const bool lifetime = read_rejected && write_rejected && source.GetNutrientCostFactor() == before && read_factor();
		bool mineral_read_rejected = false; bool mineral_write_rejected = false;
		try { mineral_saved_read->Run( GSE_CALL, {} ); } catch ( const std::exception& ) { mineral_read_rejected = true; }
		try { mineral_saved_write->Run( GSE_CALL, { VALUE( value::Int,, 11 ) } ); } catch ( const std::exception& ) { mineral_write_rejected = true; }
		const bool mineral_lifetime = mineral_read_rejected && mineral_write_rejected && source.GetMineralCostFactor() == mineral_before && read_mineral();
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "constructor", VALUE( value::Bool,, constructor ) }, { "assignment", VALUE( value::Bool,, assignment ) },
			{ "independent", VALUE( value::Bool,, independent ) }, { "aliases", VALUE( value::Bool,, aliases ) },
			{ "lifetime", VALUE( value::Bool,, lifetime ) },
			{ "mineral_constructor", VALUE( value::Bool,, mineral_constructor ) }, { "mineral_assignment", VALUE( value::Bool,, mineral_assignment ) },
			{ "mineral_independent", VALUE( value::Bool,, mineral_independent ) }, { "mineral_aliases", VALUE( value::Bool,, mineral_aliases ) },
			{ "mineral_lifetime", VALUE( value::Bool,, mineral_lifetime ) },
		} );
	}
	void SetOwnerRole( const std::string& role ) {
		if ( role == "single" ) { owner->m_role = backend::Player::PR_SINGLE; }
		else if ( role == "host" ) { owner->m_role = backend::Player::PR_HOST; }
		else if ( role == "player" ) { owner->m_role = backend::Player::PR_PLAYER; }
		else if ( role == "computer" ) { owner->m_role = backend::Player::PR_COMPUTER; }
		else if ( role == "none" ) { owner->m_role = backend::Player::PR_NONE; }
		else { THROW( "unknown fixture owner role" ); }
	}
	size_t NextPopId() const { return base->m_next_pop_id; }
	std::string ResearchSnapshot( const std::string& kind ) {
		const auto bytes = game.m_research.Serialize().ToString();
		if ( kind == "current" ) { return bytes; }
		if ( kind == "truncated" ) { return bytes.substr( 0, bytes.size() - 1 ); }
		if ( kind == "trailing" ) { return bytes + "trailing"; }
		types::Buffer invalid;
		invalid.WriteInt( kind == "version" ? 99 : ( kind == "legacy" ? 1 : 2 ) ); invalid.WriteInt( kind == "count" ? 8 : 7 );
		for ( size_t player = 0; player < 7; ++player ) {
			const auto& state = game.m_research.Get( player );
			invalid.WriteInt( player == 6 && kind == "target" ? 89 : state.target );
			invalid.WriteInt( player == 6 && kind == "priorities" ? 16 : state.priorities );
			if ( kind != "legacy" ) {
				invalid.WriteInt( player == 6 && kind == "science" ? -1 : state.science );
				invalid.WriteInt( player == 6 && kind == "income_turn" ? -1 : state.income_turn );
			}
		}
		return invalid.ToString();
	}
	void RestoreResearch( const std::string& bytes ) { game.m_research.Deserialize( types::Buffer( bytes ) ); }
	void EnableEconomy() {
		if ( game.m_rm ) { THROW( "fixture economy already enabled" ); }
		game.m_rm = new backend::resource::ResourceManager( &game, false );
		game.m_tm = new backend::map::tile::TileManager( &game, false );
		local_player = std::make_unique< backend::Player >( "Fixture Host", backend::Player::PR_SINGLE, owner->GetFaction(), "Citizen" );
		state->m_slots->GetSlot( 0 ).SetPlayer( local_player.get(), 0, "" );
		game.m_player = local_player.get();
		game.m_slot_num = 0;
		game.m_slot = local_player->GetSlot();
		game.m_game_state = backend::Game::GS_RUNNING;
		const backend::resource::render_info_t render { "synthetic.pcx", { { { 0, 0 }, { 1, 1 } } } };
		for ( const auto& id : { "NUTRIENTS", "MINERALS", "ENERGY" } ) {
			game.m_rm->DefineResource( new backend::resource::Resource( id, id, render ) );
		}
	}
	void SetupFounding( GSE_CALLABLE ) {
		game.m_um = new backend::unit::UnitManager( &game, false );
		game.m_slot_num = 1;
		game.m_slot = owner->GetSlot();
		game.m_player = owner.get();
		game.m_game_state = backend::Game::GS_RUNNING;
		if ( owner->GetFaction()->m_base_names.land.empty() ) { owner->GetFaction()->m_base_names.land = { "Expansion", "Settlement" }; }
		game.m_bm->m_registered_base_names.insert( base->m_name );
		auto* morale = new backend::unit::MoraleSet( "SYNTHETIC", { { "One" }, { "Two" }, { "Three" }, { "Four" }, { "Five" }, { "Six" }, { "Seven" } } );
		game.m_um->DefineMoraleSet( morale );
		for ( const auto& id : { "ColonyPod", "Scout" } ) {
			game.m_um->m_unit_defs.emplace( id, new backend::unit::StaticDef( id, morale, id, backend::unit::MT_LAND, 1.0f, new backend::unit::SpriteRender( "synthetic.pcx", 0, 0, 1, 1, 0, 0, 0 ) ) );
		}
		const backend::base::RenderInfo render { "synthetic.pcx", 0, 0, 1, 1 };
		game.m_bm->DefinePop( new backend::base::PopDef( "WORKER", "Worker", { render, render }, { render }, backend::base::PopDef::PF_TILE_WORKER ) );
		game.m_bm->DefinePop( new backend::base::PopDef( "DOCTOR", "Doctor", { render, render }, { render }, 0 ) );
		colony_id = backend::unit::Unit::GetNextId();
		auto* colony = new backend::unit::Unit( GSE_CALL, game.m_um, colony_id, game.m_um->GetUnitDef( "ColonyPod" ), owner->GetSlot(), game.m_map->GetTile( 2, 2 ), 0.75f, 3, 0.625f, true );
		game.m_um->m_units.emplace( colony_id, colony );
	}
	size_t AdditionalColony( GSE_CALLABLE, size_t x, size_t y ) {
		const auto id = backend::unit::Unit::GetNextId();
		auto* unit = new backend::unit::Unit( GSE_CALL, game.m_um, id, game.m_um->GetUnitDef( "ColonyPod" ), owner->GetSlot(), game.m_map->GetTile( x, y ), 1.0f, 2, 1.0f, false );
		game.m_um->m_units.emplace( id, unit );
		return id;
	}
	value::Object* InspectFounding( GSE_CALLABLE ) {
		value::array_elements_t base_ids, unit_ids, names;
		for ( const auto& entry : game.m_bm->GetBases() ) { base_ids.push_back( VALUE( value::Int,, entry.first ) ); }
		for ( const auto& entry : game.m_um->GetUnits() ) { unit_ids.push_back( VALUE( value::Int,, entry.first ) ); }
		std::set< std::string > ordered_names( game.m_bm->m_registered_base_names.begin(), game.m_bm->m_registered_base_names.end() );
		for ( const auto& name : ordered_names ) { names.push_back( VALUE( value::String,, name ) ); }
		size_t dangling_unit_updates = 0;
		for ( const auto& entry : game.m_um->m_unit_updates ) {
			if ( ( entry.second.ops & ( backend::unit::UnitManager::UUO_SPAWN | backend::unit::UnitManager::UUO_REFRESH ) ) && game.m_um->GetUnit( entry.first ) != entry.second.unit ) { dangling_unit_updates++; }
		}
		const value::object_properties_t result {
			{ "dangling_unit_updates", VALUE( value::Int,, dangling_unit_updates ) },
			{ "base_ids", VALUE( value::Array,, base_ids ) }, { "unit_ids", VALUE( value::Array,, unit_ids ) },
			{ "names", VALUE( value::Array,, names ) }, { "next_base_id", VALUE( value::Int,, backend::base::Base::GetNextId() ) },
			{ "next_unit_id", VALUE( value::Int,, backend::unit::Unit::GetNextId() ) },
			{ "rng", VALUE( value::String,, game.GetRandom()->GetStateString() ) },
			{ "updates", VALUE( value::Int,, game.m_bm->m_updated_bases.size() ) },
			{ "unit_updates", VALUE( value::Int,, game.m_um->m_unit_updates.size() ) },
			{ "base_updates", VALUE( value::Int,, game.m_bm->m_base_updates.size() ) },
			{ "pending_events", VALUE( value::Int,, game.m_pending_events.size() ) },
			{ "frontend_requests", VALUE( value::Int,, game.m_pending_frontend_requests->size() ) },
		};
		return VALUEEXT( value::Object, GSE_CALL, result );
	}
	value::Object* UnitRecipeCodecProbe( GSE_CALLABLE ) {
		const auto source_bytes = owner->Serialize().ToString();
		const auto payload = ChoiceBytes( *owner, "COLONY_POD" );
		auto copy = std::make_unique< backend::Player >( owner.get() );
		const bool independent = copy->GetProductionChoice( "COLONY_POD" ) && copy->GetProductionChoice( "COLONY_POD" ) != owner->GetProductionChoice( "COLONY_POD" );
		const bool copied = copy->Serialize().ToString() == source_bytes && ChoiceBytes( *copy, "COLONY_POD" ) == payload;
		copy.reset();
		auto receiving = std::make_unique< ProductionFixture >( GSE_CALL, false );
		receiving->game.m_um = new backend::unit::UnitManager( &receiving->game, false );
		receiving->game.m_game_state = backend::Game::GS_RUNNING;
		types::Buffer units; game.m_um->Serialize( units );
		receiving->game.m_um->Deserialize( GSE_CALL, units );
		receiving->Load( GSE_CALL, Snapshot() );
		const auto* received_def = receiving->game.m_um->GetUnitDef( "ColonyPod" );
		const auto* received_morale = receiving->game.m_um->GetMoraleSet( "SYNTHETIC" );
		const auto* received_unit = receiving->game.m_um->GetUnit( colony_id );
		const bool unit_parent = received_def && received_def != game.m_um->GetUnitDef( "ColonyPod" ) && received_morale && received_morale != game.m_um->GetMoraleSet( "SYNTHETIC" ) && received_def->m_moraleset == received_morale && received_unit && received_unit->m_def->m_moraleset == received_morale && received_unit->m_owner == receiving->owner->GetSlot();
		const bool roundtrip = receiving->Snapshot() == Snapshot();
		const bool parent = receiving->base->m_owner == receiving->owner->GetSlot() && receiving->base->GetGame() == &receiving->game;
		const auto before = receiving->Snapshot();
		auto missing_morale = receiving->game.m_um->m_unit_moralesets.extract( "SYNTHETIC" );
		bool rejected_morale = false;
		try { auto bytes = backend::unit::Def::Serialize( game.m_um->GetUnitDef( "ColonyPod" ) ); std::unique_ptr< backend::unit::Def > staged( backend::unit::Def::Deserialize( bytes, receiving->game.m_um ) ); }
		catch ( ... ) { rejected_morale = true; }
		receiving->game.m_um->m_unit_moralesets.insert( std::move( missing_morale ) );
		// Exercise the actual queued unit, including non-colony land recipes.
		const auto* active_choice = owner->GetProductionChoice( base->m_production.choice_id );
		const auto active_unit = active_choice && active_choice->GetType() == backend::base::production::Production::PT_UNIT
			? static_cast< const backend::base::production::Unit* >( active_choice )->unit_id : "ColonyPod";
		auto missing = receiving->game.m_um->m_unit_defs.extract( active_unit );
		bool rejected = false;
		try { auto bytes = backend::base::Base::Serialize( base ); std::unique_ptr< backend::base::Base > staged( backend::base::Base::Deserialize( GSE_CALL, bytes, &receiving->game, false ) ); }
		catch ( ... ) { rejected = true; }
		receiving->game.m_um->m_unit_defs.insert( std::move( missing ) );
		const value::object_properties_t result {
			{ "independent", VALUE( value::Bool,, independent ) }, { "copied", VALUE( value::Bool,, copied ) },
			{ "roundtrip", VALUE( value::Bool,, roundtrip ) }, { "receiving_parent", VALUE( value::Bool,, parent ) },
			{ "receiving_units", VALUE( value::Bool,, unit_parent ) },
			{ "missing_morale_rejected", VALUE( value::Bool,, rejected_morale ) },
			{ "missing_definition_rejected", VALUE( value::Bool,, rejected ) }, { "receiver_unchanged", VALUE( value::Bool,, receiving->Snapshot() == before ) },
			{ "source_unchanged", VALUE( value::Bool,, owner->Serialize().ToString() == source_bytes ) },
		};
		return VALUEEXT( value::Object, GSE_CALL, result );
	}
	size_t AddScout( GSE_CALLABLE, size_t owner_index ) {
		const auto id = backend::unit::Unit::GetNextId();
		auto* unit = new backend::unit::Unit( GSE_CALL, game.m_um, id, game.m_um->GetUnitDef( "Scout" ), &state->m_slots->GetSlot( owner_index ), game.m_map->GetTile( 2, 2 ), 0.5f, 2, 1.0f, false );
		game.m_um->m_units.emplace( id, unit );
		return id;
	}
	value::Object* UnitOrderCodecProbe( GSE_CALLABLE, size_t id ) {
		auto* source = game.m_um->GetUnit( id );
		if ( !source ) { GSE_ERROR( EC.INVALID_CALL, "Unknown fixture unit" ); }
		const auto old_base_id = backend::base::Base::GetNextId();
		const auto old_unit_id = backend::unit::Unit::GetNextId();
		struct RestoreIds {
			size_t base, unit;
			~RestoreIds() { backend::base::Base::SetNextId( base ); backend::unit::Unit::SetNextId( unit ); }
		} restore_ids { old_base_id, old_unit_id };
		const auto source_before = FoundingSnapshot();
		auto receiving = std::make_unique< ProductionFixture >( GSE_CALL, false );
		receiving->game.m_um = new backend::unit::UnitManager( &receiving->game, false );
		receiving->game.m_game_state = backend::Game::GS_RUNNING;
		types::Buffer units; game.m_um->Serialize( units );
		receiving->game.m_um->Deserialize( GSE_CALL, units );
		const auto* received = receiving->game.m_um->GetUnit( id );
		const bool roundtrip = received && backend::unit::Unit::Serialize( received ).ToString() == backend::unit::Unit::Serialize( source ).ToString();
		const bool held = received && received->GetOrder() == backend::unit::order_t::HOLD && !received->NeedsOrders();
		const bool sentry = received && received->GetOrder() == backend::unit::order_t::SENTRY && !received->NeedsOrders();
		const bool receiving_owner = received && received->m_owner == receiving->owner->GetSlot() && received->m_def->m_moraleset == receiving->game.m_um->GetMoraleSet( "SYNTHETIC" );
		const bool canonical_owner = received && received->m_owner == &receiving->state->m_slots->GetSlot( source->m_owner->GetIndex() );
		const bool canonical_morale = received && received->m_def->m_moraleset == receiving->game.m_um->GetMoraleSet( source->m_def->m_moraleset->m_id );
		const bool combat_received = received && received->m_def->GetCombat() == source->m_def->GetCombat();
		// This is the exact pre-order candidate Unit payload, not an original
		// savefile. The enclosing manager length-delimits each such payload.
		types::Buffer legacy;
		legacy.WriteInt( source->m_id );
		legacy.WriteString( backend::unit::Def::Serialize( source->m_def ).ToString() );
		legacy.WriteInt( source->m_owner->GetIndex() );
		legacy.WriteInt( source->GetTile()->coord.x ); legacy.WriteInt( source->GetTile()->coord.y );
		legacy.WriteFloat( source->m_movement ); legacy.WriteInt( source->m_morale );
		legacy.WriteFloat( source->m_health ); legacy.WriteBool( source->m_moved_this_turn );
		receiving->game.m_um->DespawnUnit( GSE_CALL, id );
		auto legacy_bytes = legacy;
		auto* legacy_unit = backend::unit::Unit::Deserialize( GSE_CALL, legacy_bytes, receiving->game.m_um );
		receiving->game.m_um->SpawnUnit( GSE_CALL, legacy_unit );
		const bool legacy_default = legacy_unit->GetOrder() == backend::unit::order_t::NO_ORDERS && legacy_unit->m_movement == source->m_movement && legacy_unit->NeedsOrders();
		// Keep the tested ID/tile slot genuinely free: acceptance of corrupt
		// bytes must not be hidden by a later duplicate-unit assertion.
		receiving->game.m_um->DespawnUnit( GSE_CALL, id );
		const auto receiver_before = receiving->FoundingSnapshot();
		const auto next_before = backend::unit::Unit::GetNextId();
		types::Buffer invalid = legacy; invalid.WriteInt( 99 );
		auto trailing = backend::unit::Unit::Serialize( source ); trailing.WriteInt( 0 );
		const auto full = backend::unit::Unit::Serialize( source ).ToString();
		types::Buffer truncated( full.substr( 0, full.size() - 1 ) );
		auto rejects = [ & ]( types::Buffer& bytes ) {
			try {
				auto* unexpected = backend::unit::Unit::Deserialize( GSE_CALL, bytes, receiving->game.m_um );
				unexpected->GetTile()->units.erase( unexpected->m_id ); delete unexpected;
				return false;
			} catch ( const std::exception& ) { return true; }
		};
		const bool invalid_rejected = rejects( invalid );
		const bool trailing_rejected = rejects( trailing );
		const bool truncated_rejected = rejects( truncated );
		types::Buffer missing_work = legacy; missing_work.WriteInt( static_cast< int64_t >( backend::unit::order_t::TERRAFORM ) );
		types::Buffer unknown_work = legacy; unknown_work.WriteInt( 0 ); unknown_work.WriteString( "unknown-unit-work" );
		types::Buffer invalid_work = legacy;
		invalid_work.WriteInt( static_cast< int64_t >( backend::unit::order_t::TERRAFORM ) ); invalid_work.WriteString( "unit-work-v1" );
		invalid_work.WriteString( "farm" ); invalid_work.WriteInt( 2 ); invalid_work.WriteInt( 2 ); invalid_work.WriteInt( 1 );
		invalid_work.WriteInt( 0 ); invalid_work.WriteFloat( 1.0f ); invalid_work.WriteBool( false ); invalid_work.WriteInt( 0 ); invalid_work.WriteInt( 0 );
		const bool invalid_work_rejected = rejects( missing_work ) && rejects( unknown_work ) && rejects( invalid_work );
		const bool receiver_unchanged = receiving->FoundingSnapshot() == receiver_before && backend::unit::Unit::GetNextId() == next_before;
		backend::base::Base::SetNextId( old_base_id ); backend::unit::Unit::SetNextId( old_unit_id );
		const value::object_properties_t result {
			{ "roundtrip", VALUE( value::Bool,, roundtrip ) }, { "held", VALUE( value::Bool,, held ) }, { "sentry", VALUE( value::Bool,, sentry ) },
			{ "receiving_owner", VALUE( value::Bool,, receiving_owner ) }, { "legacy_default", VALUE( value::Bool,, legacy_default ) },
			{ "combat_received", VALUE( value::Bool,, combat_received ) },
			{ "canonical_owner", VALUE( value::Bool,, canonical_owner ) }, { "canonical_morale", VALUE( value::Bool,, canonical_morale ) },
			{ "invalid_rejected", VALUE( value::Bool,, invalid_rejected ) }, { "trailing_rejected", VALUE( value::Bool,, trailing_rejected ) },
			{ "truncated_rejected", VALUE( value::Bool,, truncated_rejected ) }, { "receiver_unchanged", VALUE( value::Bool,, receiver_unchanged ) },
			{ "invalid_work_rejected", VALUE( value::Bool,, invalid_work_rejected ) },
			{ "source_unchanged", VALUE( value::Bool,, FoundingSnapshot() == source_before ) },
		};
		return VALUEEXT( value::Object, GSE_CALL, result );
	}
	value::Object* UnitDefinitionCodecProbe( GSE_CALLABLE, const std::string& id ) {
		const auto* source = game.m_um->GetUnitDef( id );
		if ( !source ) { GSE_ERROR( EC.INVALID_CALL, "Unknown fixture unit definition" ); }
		const auto before = FoundingSnapshot();
		const auto full = backend::unit::Def::Serialize( source ).ToString();
		types::Buffer input( full );
		std::unique_ptr< backend::unit::Def > received( backend::unit::Def::Deserialize( input, game.m_um ) );
		const bool roundtrip = received->GetCombat() == source->GetCombat() && received->CanTerraform() == source->CanTerraform() && backend::unit::Def::Serialize( received.get() ).ToString() == full;
		types::Buffer prefix( full );
		prefix.ReadString(); prefix.ReadString(); prefix.ReadString(); prefix.ReadInt();
		prefix.ReadInt(); prefix.ReadFloat();
		std::unique_ptr< backend::unit::Render > render( backend::unit::Render::Deserialize( prefix ) );
		const auto old = full.substr( 0, prefix.lenr );
		types::Buffer legacy( old );
		std::unique_ptr< backend::unit::Def > legacy_def( backend::unit::Def::Deserialize( legacy, game.m_um ) );
		const bool legacy_default = legacy_def->GetCombat() == backend::unit::Def::combat_t{} && !legacy_def->CanTerraform();
		auto rejects = [ & ]( types::Buffer bytes ) {
			try { std::unique_ptr< backend::unit::Def > unexpected( backend::unit::Def::Deserialize( bytes, game.m_um ) ); return false; }
			catch ( const std::exception& ) { return true; }
		};
		types::Buffer invalid( old ); invalid.WriteString( "unit-combat-v1" ); invalid.WriteString( "conventional" );
		invalid.WriteInt( 1 ); invalid.WriteInt( 1 ); invalid.WriteInt( 0 );
		types::Buffer unknown( old ); unknown.WriteString( "unknown-combat-extension" );
		types::Buffer trailing( full ); trailing.WriteInt( 0 );
		const bool rejected = rejects( invalid ) && rejects( unknown ) && rejects( trailing ) && rejects( types::Buffer( full.substr( 0, full.size() - 1 ) ) );
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "roundtrip", VALUE( value::Bool,, roundtrip ) }, { "legacy_default", VALUE( value::Bool,, legacy_default ) },
			{ "invalid_rejected", VALUE( value::Bool,, rejected ) }, { "source_unchanged", VALUE( value::Bool,, FoundingSnapshot() == before ) },
		} );
	}
	bool TerrainSpriteCacheProbe() {
		std::unique_ptr< backend::map::Map > source( new backend::map::Map( &game, false ) );
		const auto key = source->GetTerrainSpriteActor( "synthetic", { 0, 0 }, 0.5f );
		const auto first = source->AddTerrainSpriteActorInstance( key, { 1, 2, 3 } );
		source->RemoveTerrainSpriteActorInstance( key, first );
		const bool removed = source->m_sprite_instances.empty() && source->m_sprite_instances_to_add.empty() && source->m_sprite_instances_to_remove.empty();
		const auto second = source->AddTerrainSpriteActorInstance( key, { 4, 5, 6 } );
		return removed && second != first && source->m_sprite_instances.size() == 1 && source->m_sprite_instances_to_add.count( second ) == 1;
	}
	void EnableRenderCoordinates() {
		if ( game.m_map->m_map_state ) { return; }
		// Frontend queue serialization needs MapObject's real coordinate
		// lookup, but no terrain mesh, texture generation or graphics. Supply
		// only a linked native MapState with synthetic tile-center coordinates.
		auto render = std::make_unique< backend::map::MapState >();
		const auto* tiles = game.m_map->GetTilesPtr();
		render->dimensions = { tiles->GetWidth(), tiles->GetHeight() };
		render->first_run = false; render->coord = { 0.0f, 0.0f };
		render->variables.texture_scaling = { 0.0f, 0.0f };
		render->terrain_texture = nullptr; render->ter1_pcx = nullptr;
		const common::mt_flag_t canceled { false };
		render->LinkTileStates( canceled );
		for ( size_t y = 0; y < render->dimensions.y; ++y ) {
			for ( size_t x = y % 2; x < render->dimensions.x; x += 2 ) {
				auto* tile_state = render->At( x, y );
				for ( auto& layer : tile_state->layers ) {
					layer.coords.center = { static_cast< float >( x ), static_cast< float >( y ), 0.0f };
				}
			}
		}
		game.m_map->m_map_state = render.release();
	}
	value::Object* UnitOrderSyncProbe( GSE_CALLABLE, size_t id ) {
		auto* unit = game.m_um->GetUnit( id );
		if ( !unit ) { GSE_ERROR( EC.INVALID_CALL, "Unknown fixture unit" ); }
		EnableRenderCoordinates();
		game.m_um->QueueUnitUpdate( unit, backend::unit::UnitManager::UUO_SPAWN );
		game.m_um->RefreshUnit( GSE_CALL, unit );
		game.m_um->PushUpdates();
		bool spawn = false, update = false, copied = true;
		for ( const auto& request : *game.m_pending_frontend_requests ) {
			if ( request.type == ::game::FrontendRequest::FR_UNIT_SPAWN && request.data.unit_spawn.unit_id == id ) {
				spawn = request.data.unit_spawn.order == unit->GetOrder();
				const ::game::FrontendRequest copy( request ); copied = copied && copy.data.unit_spawn.order == unit->GetOrder();
			}
			if ( request.type == ::game::FrontendRequest::FR_UNIT_UPDATE && request.data.unit_update.unit_id == id ) {
				update = request.data.unit_update.order == unit->GetOrder();
				const ::game::FrontendRequest copy( request ); copied = copied && copy.data.unit_update.order == unit->GetOrder();
			}
		}
		const value::object_properties_t result {
			{ "spawn", VALUE( value::Bool,, spawn ) }, { "update", VALUE( value::Bool,, update ) }, { "copied", VALUE( value::Bool,, copied ) },
		};
		return VALUEEXT( value::Object, GSE_CALL, result );
	}
	value::Object* FrontendPackets( GSE_CALLABLE ) {
		EnableRenderCoordinates();
		game.m_um->PushUpdates(); game.m_bm->PushUpdates();
		value::array_elements_t bases, removed, base_names;
		int64_t spawned_bases = 0, removed_bases = 0;
		std::vector< std::unique_ptr< ::game::FrontendRequest > > copies;
		for ( const auto& request : *game.m_pending_frontend_requests ) { copies.push_back( std::make_unique< ::game::FrontendRequest >( request ) ); }
		game.m_pending_frontend_requests->clear();
		for ( const auto& packet : copies ) {
			if ( packet->type == ::game::FrontendRequest::FR_BASE_UPDATE ) {
				base_names.push_back( VALUEEXT( value::Object, GSE_CALL, {
					{ "id", VALUE( value::Int,, packet->data.base_update.base_id ) },
					{ "name", VALUE( value::String,, *packet->data.base_update.name ) },
				} ) );
				value::array_elements_t pops;
				for ( const auto& pop : *packet->data.base_update.pops ) { pops.push_back( VALUE( value::String,, pop.type ) ); }
				bases.push_back( VALUEEXT( value::Object, GSE_CALL, {
					{ "id", VALUE( value::Int,, packet->data.base_update.base_id ) }, { "pops", VALUE( value::Array,, pops ) },
				} ) );
			}
			if ( packet->type == ::game::FrontendRequest::FR_UNIT_DESPAWN ) { removed.push_back( VALUE( value::Int,, packet->data.unit_despawn.unit_id ) ); }
			if ( packet->type == ::game::FrontendRequest::FR_BASE_SPAWN ) { spawned_bases++; }
			if ( packet->type == ::game::FrontendRequest::FR_BASE_DESPAWN ) { removed_bases++; }
		}
		return VALUEEXT( value::Object, GSE_CALL, {
			{ "bases", VALUE( value::Array,, bases ) }, { "removed_units", VALUE( value::Array,, removed ) },
			{ "base_names", VALUE( value::Array,, base_names ) },
			{ "spawned_bases", VALUE( value::Int,, spawned_bases ) }, { "removed_bases", VALUE( value::Int,, removed_bases ) },
		} );
	}

	bool CheckUnitReadiness() {
		game.CheckTurnComplete();
		return game.m_is_turn_complete;
	}
	void EnableTransport() { transport = std::make_unique< ProbeConnection >(); state->m_connection = transport.get(); }
	value::Object* InspectTransport( GSE_CALLABLE ) {
		const auto& queue = transport->m_pending_game_events;
		value::object_properties_t result { { "count", VALUE( value::Int,, queue.size() ) } };
		if ( !queue.empty() ) {
			types::Buffer wire( queue.back().serialized_data );
			wire.ReadString(); wire.ReadString(); wire.ReadInt();
			const auto fields = wire.ReadInt();
			if ( fields == 1 ) {
				wire.ReadString();
				const auto type = wire.ReadInt();
				if ( type == VT_OBJECT ) {
					result.emplace( "wrapper_class", VALUE( value::String,, wire.ReadString() ) );
					result.emplace( "wrapper_id", VALUE( value::Int,, wire.ReadInt() ) );
				}
			}
		}
		return VALUEEXT( value::Object, GSE_CALL, result );
	}
	void Process() { game.ProcessEvents(); }
	size_t DisbandJournalCount() const { return game.m_disbanding_records.size(); }
	size_t TerrainJournalCount() const { return game.GetTM()->m_terrain_records.size(); }
	Value* EnergyJournalCounts( GSE_CALLABLE ) const {
		value::array_elements_t rows;
		for ( const auto& slot : state->m_slots->GetSlots() ) {
			if ( slot.GetState() == backend::slot::Slot::SS_PLAYER ) {
				rows.push_back( VALUEEXT( value::Object, GSE_CALL, {
					{ "owner", VALUE( value::Int,, slot.GetIndex() ) },
					{ "retained", VALUE( value::Int,, slot.GetPlayer()->m_energy_receipts.size() ) },
				} ) );
			}
		}
		return VALUE( value::Array,, rows );
	}

	void ServerEvent( GSE_CALLABLE, const std::string& name, const value::object_properties_t& data ) {
		if ( !transport ) { transport = std::make_unique< ProbeConnection >( true ); state->m_connection = transport.get(); }
		game.AddEvent( new backend::event::Event( &game, backend::event::Event::ES_SERVER, game.m_slot_num, GSE_CALL, name, data ) );
	}
	std::string StageResponse( GSE_CALLABLE, const std::string& name, const value::object_properties_t& data, bool applied ) {
		auto* event = new backend::event::Event( &game, backend::event::Event::ES_LOCAL, game.m_slot_num, GSE_CALL, name, data );
		Value* rollback = nullptr;
		if ( applied ) {
			auto* obj = VALUEEXT( value::Object, GSE_CALL, event->GetData() );
			game.WithRW( [ & ]() { rollback = game.ApplyEventWithContext( event, [ & ]() { return game.m_event_handlers.at( name )->Apply( GSE_CALL, { obj } ); } ); } );
		}
		game.m_events_waiting_for_responses.emplace( event->GetId(), backend::Game::event_waiting_for_response_t { event, rollback, applied } );
		return event->GetId();
	}
	void ResolveResponse( const std::string& id, bool accepted ) {
		game.AddEventResponse( id, accepted, nullptr );
		game.ProcessEventResponses();
	}
	void Response( GSE_CALLABLE, const std::string& name, const value::object_properties_t& data, bool accepted, bool applied ) {
		ResolveResponse( StageResponse( GSE_CALL, name, data, applied ), accepted );
	}
	std::string FoundingSnapshot() {
		types::Buffer bytes;
		game.m_bm->Serialize( bytes );
		for ( const auto& entry : game.m_um->GetUnits() ) { bytes.WriteString( backend::unit::Unit::Serialize( entry.second ).ToString() ); }
		bytes.WriteString( game.GetRandom()->GetStateString() );
		bytes.WriteInt( backend::base::Base::GetNextId() );
		bytes.WriteInt( backend::unit::Unit::GetNextId() );
		std::set< std::string > names( game.m_bm->m_registered_base_names.begin(), game.m_bm->m_registered_base_names.end() );
		for ( const auto& name : names ) { bytes.WriteString( name ); }
		return bytes.ToString();
	}
	bool DispatchTileTarget( GSE_CALLABLE, const int64_t x, const int64_t y, const std::string& purpose ) {
		if ( !game.IsRunning() || !game.GetMap() ) { GSE_ERROR( EC.INVALID_CALL, "Target input requires a running native world" ); }
		if ( x < 0 || y < 0 || uint64_t( x ) >= game.GetMap()->GetWidth() || uint64_t( y ) >= game.GetMap()->GetHeight() || x % 2 != y % 2 ) {
			GSE_ERROR( EC.INVALID_CALL, "Target input requires a native staggered tile coordinate" );
		}
		backend::tile_query_purpose_t type;
		if ( purpose == "object" ) { type = backend::TQP_OBJECT_SELECT; }
		else if ( purpose == "unit" ) { type = backend::TQP_UNIT_SELECT; }
		else if ( purpose == "tile" ) { type = backend::TQP_TILE_SELECT; }
		else { GSE_ERROR( EC.INVALID_CALL, "Unknown declared target input purpose" ); }
		return backend::ConsumeTileTarget( &game, game.GetMap()->GetTile( x, y ), type );
	}
	Value* AuditInspect( GSE_CALLABLE ) {
		if ( !game.IsRunning() || !game.m_bm || !game.m_um ) { GSE_ERROR( EC.INVALID_CALL, "Audit requires a running native world" ); }
		return InspectFounding( GSE_CALL );
	}
	// Only the new frontend-free receiving game is supplied by the fixture.
	// The named archive comes through the same file reader as save inspection.
	static std::shared_ptr< ProductionFixture > ReceivePlayableWorld( GSE_CALLABLE, const backend::persistence::SavedWorld& archive ) {
		// Native entity IDs are process-wide. Failed staging must leave them at
		// their source-world values, including when a later base fails to decode.
		const auto base_id = backend::base::Base::GetNextId(), unit_id = backend::unit::Unit::GetNextId();
		try {
			auto result = std::make_shared< ProductionFixture >( GSE_CALL, false, false, "", 4, 4 );
			auto& world = result->game;
			auto* state = result->state;
			archive.RestoreRoster( *state );
			archive.RestoreSeat( world );
			types::Buffer terrain( archive.terrain );
			if ( world.m_map->LoadFromBuffer( terrain ) != backend::map::Map::EC_NONE ) { THROW( "Invalid saved terrain" ); }
			archive.RestoreActors( GSE_CALL, world );
			archive.RestoreProgress( GSE_CALL, world );
			return result;
		}
		catch ( ... ) {
			backend::base::Base::SetNextId( base_id );
			backend::unit::Unit::SetNextId( unit_id );
			throw;
		}
	}
	std::string AuditSnapshot() {
		if ( !game.IsRunning() || !game.m_bm || !game.m_um ) { THROW( "Audit requires a running native world" ); }
		types::Buffer bytes;
		bytes.WriteString( FoundingSnapshot() );
		bytes.WriteString( game.GetMap()->GetTilesPtr()->Serialize().ToString() );
		bytes.WriteString( state->m_settings.global.rules.Serialize().ToString() );
		for ( size_t index = 0; index < state->m_slots->GetCount(); ++index ) {
			const auto& slot = state->m_slots->GetSlot( index );
			if ( slot.GetState() == backend::slot::Slot::SS_PLAYER ) { bytes.WriteString( slot.GetPlayer()->Serialize().ToString() ); }
		}
		for ( int id = 0; id < backend::technology::Table::COUNT; ++id ) {
			const auto& tech = game.m_technologies.Get( id );
			bytes.WriteInt( tech.owners );
			for ( const auto prerequisite : tech.prerequisites ) { bytes.WriteInt( prerequisite ); }
			for ( const auto weight : tech.weights ) { bytes.WriteInt( weight ); }
		}
		bytes.WriteString( game.m_research.Serialize().ToString() );
		return bytes.ToString();
	}
	void ConfigureFounding( const std::string& kind, size_t selected_id = 0 ) {
		auto* unit = game.m_um->GetUnit( selected_id ? selected_id : colony_id );
		if ( !unit ) { THROW( "fixture colony no longer live" ); }
		if ( kind == "no_moves" ) { unit->m_movement = 0; }
		else if ( kind == "dead" ) { unit->m_health = 0; }
		else if ( kind == "wrong_def" ) { unit->m_def = game.m_um->GetUnitDef( "Scout" ); }
		else if ( kind == "water" ) { unit->GetTile()->is_water_tile = true; }
		else if ( kind == "locked" ) { unit->GetTile()->Lock( 1 ); }
		else if ( kind == "terrain_extra_flags" ) {
			unit->GetTile()->features = uint16_t( 0x8000 ) | backend::map::tile::FEATURE_RIVER;
			unit->GetTile()->terraforming = uint16_t( 0x8000 ) | backend::map::tile::TERRAFORMING_SENSOR;
		}
		else if ( kind == "sensor" ) { unit->GetTile()->terraforming |= backend::map::tile::TERRAFORMING_SENSOR; }
		else if ( kind == "imported_arid" ) {
			// Declared resource input for read-only provenance coverage, not an
			// observed terraforming outcome or a source game's raw height byte.
			auto* tile = unit->GetTile();
			tile->moisture = backend::map::tile::MOISTURE_ARID; tile->rockiness = backend::map::tile::ROCKINESS_FLAT;
			for ( auto* corner : tile->elevation.corners ) { *corner = 64; }
			tile->SetImportedElevation( 2467, false );
		}
		else if ( kind == "arid" ) {
			auto* tile = unit->GetTile(); tile->moisture = backend::map::tile::MOISTURE_ARID; tile->rockiness = backend::map::tile::ROCKINESS_FLAT;
			for ( auto* corner : tile->elevation.corners ) { *corner = 64; }
			tile->Update();
		}
		else if ( kind == "flat_arid_world" || kind == "imported_flat_arid_world" ) {
			for ( size_t y = 0; y < game.GetMap()->GetHeight(); ++y ) {
				for ( size_t x = y % 2; x < game.GetMap()->GetWidth(); x += 2 ) {
					auto* tile = game.GetMap()->GetTile( x, y );
					tile->moisture = backend::map::tile::MOISTURE_ARID;
					tile->rockiness = backend::map::tile::ROCKINESS_FLAT;
					for ( auto* corner : tile->elevation.corners ) { *corner = 64; }
					tile->features = 0; tile->terraforming = 0; tile->Update();
					if ( kind == "imported_flat_arid_world" ) { tile->SetImportedElevation( 212, false ); }
				}
			}
		}
		else if ( kind == "arid_road_pair" ) {
			for ( const auto x : { 0, 2 } ) {
				auto* tile = game.GetMap()->GetTile( x, 2 );
				tile->moisture = backend::map::tile::MOISTURE_ARID;
				tile->rockiness = backend::map::tile::ROCKINESS_FLAT;
				for ( auto* corner : tile->elevation.corners ) { *corner = 64; }
				tile->terraforming = backend::map::tile::TERRAFORMING_ROAD;
				tile->Update();
			}
		}
		else if ( kind == "network_base" || kind == "network_forest" ) {
			// Declared synthetic terrain inputs only. Base improvements are left
			// to production construction in the initially unpaved base profile.
			for ( int y = 0 ; y < 4 ; ++y ) {
				for ( int x = y & 1 ; x < 4 ; x += 2 ) {
					auto* tile = game.GetMap()->GetTile( x, y );
					tile->moisture = backend::map::tile::MOISTURE_ARID;
					tile->rockiness = backend::map::tile::ROCKINESS_FLAT;
					for ( auto* corner : tile->elevation.corners ) { *corner = 64; }
					tile->features = 0;
					if ( kind != "network_base" ) {
						tile->terraforming = backend::map::tile::TERRAFORMING_ROAD |
							( kind == "network_forest" ? backend::map::tile::TERRAFORMING_FOREST : 0 );
					} else if ( !tile->base ) {
						tile->terraforming = y == 0 && x == 2 ? backend::map::tile::TERRAFORMING_ROAD : 0;
					}
					tile->Update();
				}
			}
		}
		else if ( kind == "sea_worker_coast" || kind == "sea_worker_coast_locked" ) {
			// Controlled launch input only: actual source water classification is
			// preserved independently of the synthetic shared corner mesh.
			auto* coast = base->GetTile()->W;
			coast->SetImportedElevation( -400, true );
			if ( kind == "sea_worker_coast_locked" ) { coast->Lock( 1 ); }
		}
		else if ( kind == "occupied" ) { unit->GetTile()->base = base; }
		else if ( kind == "completed" ) { owner->CompleteTurn(); }
		else if ( kind == "inactive" ) { game.m_game_state = backend::Game::GS_NONE; }
		else if ( kind == "animating" ) { unit->m_animation_id = 1; }
		else { THROW( "unknown founding fixture configuration" ); }
	}

	// Old broken copies borrow their source's owned payloads. Record that
	// strict-red observation, then discard only those borrowed entries before
	// cleanup so a test failure does not itself double-delete the source.
	static void DiscardBorrowedChoices( backend::Player& copy, const backend::Player& source ) {
		for ( auto it = copy.m_production_choices.begin(); it != copy.m_production_choices.end(); ) {
			bool borrowed = false;
			for ( const auto& choice : source.m_production_choices ) { if ( choice.second == it->second ) { borrowed = true; break; } }
			if ( borrowed ) { it = copy.m_production_choices.erase( it ); }
			else { ++it; }
		}
	}
	static std::string ChoiceBytes( const backend::Player& player, const std::string& id ) {
		const auto* choice = player.GetProductionChoice( id );
		if ( !choice ) { return ""; }
		types::Buffer bytes;
		choice->Serialize( bytes );
		return bytes.ToString();
	}
	value::Object* CopyProbe( GSE_CALLABLE, const std::string& kind ) {
		if ( kind != "ownership" && kind != "mutation" && kind != "copy_destroyed" && kind != "source_destroyed" ) { GSE_ERROR( EC.INVALID_CALL, "unknown Player copy probe" ); }
		if ( !owner->IsConnected() ) { owner->Connect(); }
		owner->CompleteTurn();
		owner->SetDifficultyLevel( "Transcend" );
		const auto before = owner->Serialize().ToString();
		const auto custom = ChoiceBytes( *owner, "STOCKPILE_ENERGY" );
		auto copy = std::make_unique< backend::Player >( owner.get() );
		const bool facility_independent = copy->GetProductionChoice( "RECYCLING_TANKS" ) && copy->GetProductionChoice( "RECYCLING_TANKS" ) != owner->GetProductionChoice( "RECYCLING_TANKS" );
		const bool custom_independent = copy->GetProductionChoice( "STOCKPILE_ENERGY" ) && copy->GetProductionChoice( "STOCKPILE_ENERGY" ) != owner->GetProductionChoice( "STOCKPILE_ENERGY" );
		const bool scalars_match = copy->GetPlayerName() == owner->GetPlayerName() && copy->GetRole() == owner->GetRole() && copy->GetSlot() == owner->GetSlot() && copy->m_slotnum == owner->m_slotnum && copy->GetFaction() == owner->GetFaction() && copy->GetDifficultyLevel() == owner->GetDifficultyLevel() && copy->IsConnected() == owner->IsConnected() && copy->IsTurnCompleted() == owner->IsTurnCompleted();
		const bool serialized_equal = copy->Serialize().ToString() == before;
		const bool custom_preserved = ChoiceBytes( *copy, "STOCKPILE_ENERGY" ) == custom;
		bool lifetime_ok = false;
		value::object_properties_t result {
			{ "facility_independent", VALUE( value::Bool,, facility_independent ) },
			{ "custom_independent", VALUE( value::Bool,, custom_independent ) },
			{ "scalars_match", VALUE( value::Bool,, scalars_match ) },
			{ "serialized_equal", VALUE( value::Bool,, serialized_equal ) },
			{ "custom_payload_preserved", VALUE( value::Bool,, custom_preserved ) },
			{ "choices", copy->GetProductionChoices( GSE_CALL ) },
			{ "name", VALUE( value::String,, copy->GetPlayerName() ) },
			{ "full_name", VALUE( value::String,, copy->GetFullName() ) },
			{ "role", VALUE( value::Int,, copy->GetRole() ) },
			{ "slot", VALUE( value::Int,, copy->m_slotnum ) },
			{ "difficulty", VALUE( value::String,, copy->GetDifficultyLevel() ) },
			{ "connected", VALUE( value::Bool,, copy->IsConnected() ) },
			{ "turn_completed", VALUE( value::Bool,, copy->IsTurnCompleted() ) },
		};
		if ( facility_independent && custom_independent ) {
			if ( kind == "ownership" ) { lifetime_ok = true; }
			else if ( kind == "mutation" ) {
				WithWrite( [ & ]() {
					copy->RemoveProductionChoice( GSE_CALL, "RECYCLING_TANKS" );
					copy->RemoveProductionChoice( GSE_CALL, "STOCKPILE_ENERGY" );
				} );
				lifetime_ok = !copy->GetProductionChoice( "RECYCLING_TANKS" ) && !copy->GetProductionChoice( "STOCKPILE_ENERGY" ) && owner->GetProductionChoice( "RECYCLING_TANKS" ) && ChoiceBytes( *owner, "STOCKPILE_ENERGY" ) == custom;
			} else if ( kind == "copy_destroyed" ) {
				copy.reset();
				lifetime_ok = owner->Serialize().ToString() == before && ChoiceBytes( *owner, "STOCKPILE_ENERGY" ) == custom;
			} else {
				auto survivor = std::make_unique< backend::Player >( copy.get() );
				const bool independent = survivor->GetProductionChoice( "RECYCLING_TANKS" ) != copy->GetProductionChoice( "RECYCLING_TANKS" ) && survivor->GetProductionChoice( "STOCKPILE_ENERGY" ) != copy->GetProductionChoice( "STOCKPILE_ENERGY" );
				if ( independent ) {
					copy.reset();
					lifetime_ok = survivor->Serialize().ToString() == before && ChoiceBytes( *survivor, "STOCKPILE_ENERGY" ) == custom;
				} else { DiscardBorrowedChoices( *survivor, *copy ); }
			}
		}
		if ( copy ) { DiscardBorrowedChoices( *copy, *owner ); }
		copy.reset();
		result.emplace( "lifetime_ok", VALUE( value::Bool,, lifetime_ok ) );
		result.emplace( "original_unchanged", VALUE( value::Bool,, owner->Serialize().ToString() == before ) );
		return VALUEEXT( value::Object, GSE_CALL, result );
	}
	std::string Snapshot() {
		types::Buffer result;
		result.WriteString( "GLSMAC_PRODUCTION_FIXTURE_V1" );
		result.WriteInt( game.GetTurnId() );
		result.WriteString( owner->Serialize().ToString() );
		types::Buffer bases;
		game.m_bm->Serialize( bases );
		result.WriteString( bases.ToString() );
		return result.ToString();
	}
	void Load( GSE_CALLABLE, const std::string& bytes ) {
		types::Buffer input( bytes );
		if ( input.ReadString() != "GLSMAC_PRODUCTION_FIXTURE_V1" ) { THROW( "invalid fixture snapshot" ); }
		SetTurn( input.ReadInt() );
		const auto player = input.ReadString();
		auto bases = types::Buffer( input.ReadString() );
		if ( input.lenr != input.lenw ) { THROW( "trailing fixture snapshot data" ); }
		owner->Deserialize( player );
		state->GetFM()->Add( owner->GetFaction() );
		game.m_bm->Deserialize( GSE_CALL, bases );
		// Production deferral is a native-manager boundary. Decode actual Base
		// records after the receiving registry has been reconstructed, without
		// dispatching graphical spawn callbacks in this asset-free fixture.
		auto staged = game.m_bm->DecodeSnapshotBases( GSE_CALL, game.m_bm->m_unprocessed_bases, game.m_bm->m_unprocessed_next_id );
		for ( auto& restored : staged ) {
			const auto id = restored->m_id;
			game.m_bm->m_bases.emplace( id, restored.release() );
		}
		game.m_bm->m_unprocessed_bases.clear();
		game.m_bm->m_unprocessed_next_id = 0;
		if ( game.m_bm->m_bases.empty() ) { THROW( "fixture requires a base" ); }
		base = game.m_bm->m_bases.begin()->second;
	}
	void AddSnapshotBase( GSE_CALLABLE, int64_t x, int64_t y ) {
		if ( x < 0 || y < 0 || x >= 4 || y >= 4 || x % 2 != y % 2 ) { GSE_ERROR( EC.INVALID_CALL, "invalid fixture base coordinate" ); }
		auto* tile = game.GetMap()->GetTile( x, y );
		if ( tile->base ) { GSE_ERROR( EC.INVALID_CALL, "fixture base tile occupied" ); }
		auto* added = new backend::base::Base( &game, backend::base::Base::GetNextId(), owner->GetSlot(), owner->GetFaction(), tile, "Second Base", {}, {} );
		game.m_bm->m_bases.emplace( added->m_id, added );
	}
	// Rewrite typed tokens from a genuine snapshot; never reproduce decoding
	// behavior or construct a parallel simulated world in the probe.
	static std::string CorruptWorkRecord( const std::string& bytes, const std::string& kind, bool later ) {
		types::Buffer record( bytes );
		record.ReadInt(); record.ReadInt(); record.ReadString();
		const auto center_offset = record.lenr;
		record.ReadInt(); record.ReadInt();
		const auto center_end = record.lenr;
		if ( later && kind == "worker_later_center" ) {
			types::Buffer changed; changed.WriteInt( 2 ); changed.WriteInt( 0 );
			return bytes.substr( 0, center_offset ) + changed.ToString() + bytes.substr( center_end );
		}
		record.ReadString();
		const auto facilities = record.ReadInt();
		for ( int64_t i = 0; i < facilities; ++i ) { record.ReadString(); }
		const auto pops = record.ReadInt();
		for ( int64_t i = 0; i < pops; ++i ) { record.ReadInt(); record.ReadInt(); record.ReadString(); record.ReadInt(); }
		record.ReadInt(); record.ReadString(); record.ReadInt(); record.ReadInt();
		record.ReadString();
		if ( record.ReadBool() ) { record.ReadInt(); }
		const auto work_offset = record.lenr;
		const auto count = record.ReadInt();
		if ( count != 1 ) { THROW( "worker corruption requires one assigned population" ); }
		auto id = record.ReadInt(); auto x = record.ReadInt(); auto y = record.ReadInt();
		if ( kind == "worker_unknown_pop" ) { id = 999; }
		else if ( kind == "worker_out_of_map" ) { x = 4; }
		else if ( kind == "worker_bad_parity" ) { x = 1; y = 0; }
		else if ( kind == "worker_center" ) { x = 0; y = 0; }
		else if ( kind == "worker_nonworker" ) { id = 2; }
		else if ( kind == "worker_later_claim" ) { x = 2; y = 0; }
		types::Buffer changed;
		const bool duplicate = kind == "worker_duplicate_tile" || kind == "worker_duplicate_pop";
		changed.WriteInt( duplicate ? 2 : 1 ); changed.WriteInt( id ); changed.WriteInt( x ); changed.WriteInt( y );
		if ( duplicate ) { changed.WriteInt( kind == "worker_duplicate_pop" ? id : 2 ); changed.WriteInt( x ); changed.WriteInt( y ); }
		return bytes.substr( 0, work_offset ) + changed.ToString();
	}
	std::string CorruptWorkerSnapshot( const std::string& kind ) {
		types::Buffer incoming( Snapshot() ), result;
		result.WriteString( incoming.ReadString() ); result.WriteInt( incoming.ReadInt() ); result.WriteString( incoming.ReadString() );
		types::Buffer bases( incoming.ReadString() ), changed;
		changed.WriteString( bases.ReadString() );
		const auto pops = bases.ReadInt(); changed.WriteInt( pops );
		for ( int64_t i = 0; i < pops; ++i ) { changed.WriteString( bases.ReadString() ); changed.WriteString( bases.ReadString() ); }
		const auto facilities = bases.ReadInt(); changed.WriteInt( facilities );
		for ( int64_t i = 0; i < facilities; ++i ) { changed.WriteString( bases.ReadString() ); }
		const auto count = bases.ReadInt(); changed.WriteInt( count );
		for ( int64_t i = 0; i < count; ++i ) {
			auto bytes = bases.ReadString();
			if ( kind == "truncated_later_base" && i == 1 ) { bytes.resize( bytes.size() - 1 ); }
			else if ( kind == "worker_later_center" || kind == "worker_later_claim" ) {
				if ( i == 1 ) { bytes = CorruptWorkRecord( bytes, kind, true ); }
			} else if ( i == 0 ) { bytes = CorruptWorkRecord( bytes, kind, false ); }
			changed.WriteString( bytes );
		}
		changed.WriteInt( bases.ReadInt() );
		result.WriteString( changed.ToString() );
		return result.ToString();
	}
	void ProcessPendingBases( GSE_CALLABLE ) { game.m_bm->ProcessUnprocessed( GSE_CALL ); }
	value::Object* ProbeEmptySnapshot( GSE_CALLABLE, int64_t next_id ) {
		if ( next_id <= 0 ) { GSE_ERROR( EC.INVALID_CALL, "invalid empty fixture next ID" ); }
		auto receiving = std::make_shared< ProductionFixture >( GSE_CALL, false );
		const auto previous = backend::base::Base::GetNextId();
		try {
			// Generate the actual empty BM snapshot with an independently chosen
			// next ID, then return the source process counter to its prior value.
			backend::base::Base::SetNextId( next_id );
			types::Buffer snapshot; receiving->game.m_bm->Serialize( snapshot );
			backend::base::Base::SetNextId( previous );
			receiving->game.m_bm->Deserialize( GSE_CALL, snapshot );
			const bool deferred_preserved = backend::base::Base::GetNextId() == previous;
			receiving->ProcessPendingBases( GSE_CALL );
			const auto first = backend::base::Base::GetNextId();
			receiving->ProcessPendingBases( GSE_CALL );
			const auto second = backend::base::Base::GetNextId();
			backend::base::Base::SetNextId( previous );
			const value::object_properties_t result {
				{ "deferred_preserved", VALUE( value::Bool,, deferred_preserved ) },
				{ "first", VALUE( value::Int,, first ) }, { "second", VALUE( value::Int,, second ) },
				{ "bases", VALUE( value::Int,, receiving->game.m_bm->GetBases().size() ) },
			};
			return VALUEEXT( value::Object, GSE_CALL, result );
		} catch ( ... ) { backend::base::Base::SetNextId( previous ); throw; }
	}
	value::Object* ProbeSnapshotDecode( GSE_CALLABLE, const std::string& bytes ) {
		auto receiving = std::make_shared< ProductionFixture >( GSE_CALL, false );
		bool rejected = false;
		const auto next_id = backend::base::Base::GetNextId();
		try { receiving->Load( GSE_CALL, bytes ); } catch ( const std::exception& ) { rejected = true; }
		size_t centers = 0, claims = 0;
		for ( int64_t y = 0; y < 4; ++y ) {
			for ( int64_t x = y % 2; x < 4; x += 2 ) {
				auto* tile = receiving->game.GetMap()->GetTile( x, y );
				if ( tile->base ) { centers++; }
				auto* wrapper = (value::Object*)tile->Wrap( GSE_CALL );
				auto* has = (value::Callable*)wrapper->value.at( "has" );
				if ( ( (value::Bool*)has->Run( GSE_CALL, { VALUE( value::String,, "working_pop" ) } ) )->value ) { claims++; }
			}
		}
		const value::object_properties_t result {
			{ "rejected", VALUE( value::Bool,, rejected ) }, { "centers", VALUE( value::Int,, centers ) },
			{ "claims", VALUE( value::Int,, claims ) }, { "bases", VALUE( value::Int,, receiving->game.m_bm->GetBases().size() ) },
			{ "next_id_preserved", VALUE( value::Bool,, backend::base::Base::GetNextId() == next_id ) },
		};
		return VALUEEXT( value::Object, GSE_CALL, result );
	}
	std::string Corrupt( const std::string& kind ) {
		if ( kind.rfind( "worker_", 0 ) == 0 || kind == "truncated_later_base" ) { return CorruptWorkerSnapshot( kind ); }
		if ( kind == "truncated" ) { auto bytes = Snapshot(); return bytes.substr( 0, bytes.size() - 1 ); }
		if ( kind == "trailing" ) { return Snapshot() + "trailing"; }
		const auto before = base->m_production;
		if ( kind == "unknown_choice" ) { base->m_production.choice_id = "MISSING"; }
		else if ( kind == "negative_minerals" ) { base->m_production.minerals = -1; }
		else if ( kind == "negative_turn" ) { base->m_production.last_processed_turn = -1; }
		else if ( kind == "unknown_facility" ) { base->m_facilities.emplace( "MISSING", game.m_bm->GetFacilityDef( "HEADQUARTERS" ) ); }
		else if ( kind == "unknown_pop" ) {
			if ( base->m_pops.empty() ) { THROW( "unknown-pop corruption requires a populated base" ); }
			auto& pop = base->m_pops.begin()->second;
			const auto* def = pop.m_def;
			const backend::base::PopDef missing( "MISSING", "Missing", {}, {}, 0 );
			pop.m_def = &missing;
			const auto bytes = Snapshot();
			pop.m_def = def;
			return bytes;
		}
		else { THROW( "unknown fixture corruption" ); }
		const auto bytes = Snapshot();
		base->m_production = before;
		base->m_facilities.erase( "MISSING" );
		return bytes;
	}
};

struct ProductionSession {
	std::shared_ptr< ProductionFixture > current;
	std::vector< std::shared_ptr< ProductionFixture > > retired;
};

class FixtureObject : public value::Object {
public:
	FixtureObject( GSE_CALLABLE, std::shared_ptr< ProductionSession > session ) : value::Object( GSE_CALL ), session( std::move( session ) ) {}
	void GetReachableObjects( std::unordered_set< gc::Object* >& objects ) override {
		value::Object::GetReachableObjects( objects );
		session->current->GetReachableObjects( objects );
		for ( const auto& fixture : session->retired ) { fixture->GetReachableObjects( objects ); }
	}
	std::shared_ptr< ProductionSession > session;
};

static std::string DecodeHeightFixtureHex( const std::string& text ) {
	if ( text.empty() || text.size() % 2 || text.size() > 2097152 ) { THROW( "Invalid legacy height fixture hex length" ); }
	const auto nibble = []( const char c ) -> int { if ( c >= '0' && c <= '9' ) { return c - '0'; } if ( c >= 'a' && c <= 'f' ) { return c - 'a' + 10; } THROW( "Invalid legacy height fixture hex byte" ); };
	std::string bytes; bytes.reserve( text.size() / 2 );
	for ( size_t index = 0; index < text.size(); index += 2 ) { bytes.push_back( char( nibble( text[index] ) * 16 + nibble( text[index + 1] ) ) ); }
	return bytes;
}

static void UpdateWrappers( GSE_CALLABLE, FixtureObject* object ) {
	const auto& f = object->session->current;
	object->Set( "game", f->game.Wrap( GSE_CALL ), GSE_CALL );
	object->Set( "base", f->base->Wrap( GSE_CALL ), GSE_CALL );
	object->Set( "owner", f->owner->Wrap( GSE_CALL ), GSE_CALL );
}

static void BindSelectionCycle( GSE_CALLABLE, FixtureObject* object ) {
	const auto session = object->session;
	object->Set( "selected_id", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		const auto selected = session->current->selection.Selected();
		return selected ? (Value*)VALUE( value::Int, , *selected ) : VALUE( value::Null );
	} ), GSE_CALL );
	object->Set( "selection_next", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( wait, 0, Bool );
		auto& f = *session->current;
		const auto local_slot = f.owner ? f.owner->GetSlot()->GetIndex() : f.game.GetSlotNum();
		game::frontend::unit::SelectionController::Candidates candidates;
		for ( const auto& entry : f.game.GetUM()->GetUnits() ) {
			auto* unit = entry.second;
			const auto* tile = unit->GetTile();
			candidates.push_back( { unit->m_id, unit->m_owner && unit->m_owner->GetIndex() == local_slot && unit->NeedsOrders(), (int)tile->coord.x, (int)tile->coord.y } );
		}
		const auto selected = f.selection.Next( candidates, wait );
		return selected ? (Value*)VALUE( value::Int, , *selected ) : VALUE( value::Null );
	} ), GSE_CALL );
	object->Set( "selection_focus", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( id, 0, Int );
		if ( !session->current->game.GetUM()->GetUnit( id ) ) { GSE_ERROR( EC.INVALID_CALL, "Unknown selection unit" ); }
		session->current->selection.Focus( id );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
}

Value* MakeWorldStartupFixture( GSE_CALLABLE, size_t width, size_t height ) {
	const auto session = std::make_shared< ProductionSession >();
	session->current = std::make_shared< ProductionFixture >( GSE_CALL, false, false, "", width, height );
	auto* object = new FixtureObject( GSE_CALL, session );
	object->Set( "game", session->current->game.Wrap( GSE_CALL ), GSE_CALL );
	object->Set( "fm", session->current->state->GetFM()->Wrap( GSE_CALL ), GSE_CALL );
	object->Set( "colors", VALUEEXT( value::Object, GSE_CALL, ( value::object_properties_t {
		{ "text", types::Color( 1.0f, 1.0f, 1.0f ).Wrap( GSE_CALL ) },
		{ "text_shadow", types::Color( 0.0f, 0.0f, 0.0f ).Wrap( GSE_CALL ) },
		{ "border", types::Color( 0.0f, 1.0f, 0.0f ).Wrap( GSE_CALL ) },
	} ) ), GSE_CALL );
	object->Set( "initialize_single_player", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( faction_id, 0, String );
		return session->current->InitializeSinglePlayer( GSE_CALL, faction_id )->Wrap( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "participant_codec_invariant", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); return VALUE( value::Bool,, session->current->ParticipantCodecInvariant() ); } ), GSE_CALL );
	object->Set( "initialize_roster", NATIVE_CALL( session ) {
		N_EXPECT_ARGS_MIN_MAX( 2, 3 ); N_GETVALUE( id, 0, String ); N_GETVALUE( setup, 1, Object );
		auto& f = *session->current;
		const bool random = id == "RANDOM";
		auto* human = random ? nullptr : f.state->GetFM()->Get( id );
		if ( !human && !random ) { GSE_ERROR( EC.GAME_ERROR, "Unknown startup faction" ); }
		bool random_human = false;
		const auto roster = f.state->ParseSinglePlayerRoster( GSE_CALL, setup, human, random_human );
		backend::faction::Faction::identity_t identity;
		if ( arguments.size() == 3 ) {
			if ( !human ) { GSE_ERROR( EC.GAME_ERROR, "Identity requires an explicitly selected faction" ); }
			N_GETVALUE( fields, 2, Array ); identity = backend::faction::Faction::ParseIdentity( GSE_CALL, fields );
			f.state->m_settings.local.player_name = identity[ 0 ];
		}
		return f.InitializeSinglePlayer( GSE_CALL, id, "Citizen", false, random, roster, random_human, arguments.size() == 3 ? &identity : nullptr )->Wrap( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "startup_map_error", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::String,, session->current->StartupMapError() );
	} ), GSE_CALL );
	object->Set( "probe_queued_init_failure", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::Bool,, session->current->ProbeQueuedInitFailure() );
	} ), GSE_CALL );
	object->Set( "has_offline_single_player_roster", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::Bool,, session->current->state->HasOfflineSinglePlayerRoster() );
	} ), GSE_CALL );
	object->Set( "initialize_random_single_player", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->InitializeSinglePlayer( GSE_CALL, "", "Citizen", false, true )->Wrap( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "enable_transport", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); session->current->EnableTransport(); return VALUE( value::Undefined ); } ), GSE_CALL );
	object->Set( "with_write", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GET_CALLABLE( callback, 0 ); Value* result = nullptr;
		session->current->WithWrite( [ & ]() { result = callback->Run( GSE_CALL, {} ); } );
		return result;
	} ), GSE_CALL );
	object->Set( "process_events", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); session->current->DrainStartupEvents( GSE_CALL );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	return object;
}

Value* MakeNaturalStartupFixture( GSE_CALLABLE, size_t width, size_t height, const std::string& terrain ) {
	auto* object = static_cast< FixtureObject* >( MakeWorldStartupFixture( GSE_CALL, width, height ) );
	const auto session = object->session;
	session->current->PrepareNaturalStartup( terrain );
	BindSelectionCycle( GSE_CALL, object );
	object->Set( "declare_stock_scenario", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( scenario, 0, String );
		session->current->DeclareStockScenario( GSE_CALL, scenario );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "energy_journal_counts", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->EnergyJournalCounts( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "terrain_flag_census", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		auto* map = session->current->game.GetMap();
		value::array_elements_t cells;
		for ( size_t y = 0; y < map->GetHeight(); ++y ) {
			for ( size_t x = y % 2; x < map->GetWidth(); x += 2 ) {
				const auto* tile = map->GetTile( x, y );
				cells.push_back( VALUE( value::Int, , tile->features | ( int64_t( tile->terraforming ) << 16 ) ) );
			}
		}
		return VALUE( value::Array, , cells );
	} ), GSE_CALL );
	object->Set( "set_round_seed", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( seed, 0, Int );
		if ( seed < 0 || seed > UINT32_MAX ) { GSE_ERROR( EC.INVALID_CALL, "Invalid candidate round seed" ); }
		session->current->game.GetRandom()->SetSeed( static_cast< uint32_t >( seed ) );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "initialize_dogpile", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		session->current->InitializeHotseat( GSE_CALL, "HIVE", "SPARTANS", true );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "initialize_hotseat", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 );
		N_GETVALUE( first, 0, String );
		N_GETVALUE( second, 1, String );
		session->current->InitializeHotseat( GSE_CALL, first, second );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "load_hotseat", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( filename, 0, String );
		session->current->LoadHotseat( GSE_CALL, filename );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "load_playable_world", NATIVE_CALL( session, object ) {
		N_EXPECT_ARGS_MIN_MAX( 1, 2 );
		N_GETVALUE( filename, 0, String );
		using Archive = backend::persistence::SavedWorld;
		auto kind = Archive::Kind::Manual;
		bool map = false;
		if ( arguments.size() == 2 ) {
			N_GETVALUE( collection, 1, String );
			if ( collection == "auto" ) { kind = Archive::Kind::Automatic; }
			else if ( collection == "scenario" ) { kind = Archive::Kind::Scenario; }
			else if ( collection == "map" ) { map = true; }
			else { GSE_ERROR( EC.INVALID_CALL, "Unknown save collection" ); }
		}
		const auto archive = map ? Archive::WithMap( session->current->game, backend::editor::MapFiles().at( filename ).string() )
								 : Archive::Read( Archive::Directory( kind ), filename, kind );
		archive.ValidateForLoad( GSE_CALL, session->current->game );
		auto receiving = ProductionFixture::ReceivePlayableWorld( GSE_CALL, archive );
		session->current->Retire();
		session->retired.push_back( session->current );
		session->current = std::move( receiving );
		object->Set( "game", session->current->game.Wrap( GSE_CALL ), GSE_CALL );
		object->Set( "fm", session->current->state->GetFM()->Wrap( GSE_CALL ), GSE_CALL );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "audit_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::String,, session->current->AuditSnapshot() );
	} ), GSE_CALL );
	object->Set( "audit_inspect", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->AuditInspect( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "iterate", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); session->current->EnableRenderCoordinates(); session->current->game.Iterate(); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "dispatch_tile_target", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 3 ); N_GETVALUE( x, 0, Int ); N_GETVALUE( y, 1, Int ); N_GETVALUE( purpose, 2, String );
		return VALUE( value::Bool,, session->current->DispatchTileTarget( GSE_CALL, x, y, purpose ) );
	} ), GSE_CALL );
	object->Set( "reset_world", NATIVE_CALL( session, object ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( declared_terrain, 0, String );
		session->current->RestartNaturalStartup( GSE_CALL, declared_terrain );
		object->Set( "game", session->current->game.Wrap( GSE_CALL ), GSE_CALL );
		object->Set( "fm", session->current->state->GetFM()->Wrap( GSE_CALL ), GSE_CALL );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "roundtrip_event", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( name, 0, String ); N_GETVALUE( data, 1, Object );
		auto& game = session->current->game;
		auto* outgoing = new backend::event::Event( &game, backend::event::Event::ES_LOCAL, 0, GSE_CALL, name, data );
		auto* incoming = backend::event::Event::Deserialize( &game, backend::event::Event::ES_SERVER, GSE_CALL, outgoing->Serialize() );
		return VALUEEXT( value::Object, GSE_CALL, incoming->GetData() );
	} ), GSE_CALL );
	object->Set( "initialize_single_player", NATIVE_CALL( session ) {
		N_EXPECT_ARGS_MIN_MAX( 1, 2 ); N_GETVALUE( faction_id, 0, String );
		std::string difficulty = "Citizen";
		if ( arguments.size() == 2 ) { N_GETVALUE( selected, 1, String ); difficulty = selected; }
		return session->current->InitializeSinglePlayer( GSE_CALL, faction_id, difficulty )->Wrap( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "initialize_isolated_player", NATIVE_CALL( session ) {
		N_EXPECT_ARGS_MIN_MAX( 1, 2 ); N_GETVALUE( faction_id, 0, String );
		std::string difficulty = "Citizen";
		if ( arguments.size() == 2 ) { N_GETVALUE( selected, 1, String ); difficulty = selected; }
		return session->current->InitializeSinglePlayer( GSE_CALL, faction_id, difficulty, true )->Wrap( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "get_player_difficulty", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		if ( !session->current->state->m_slots->GetCount() ) { GSE_ERROR( EC.INVALID_CALL, "Natural startup has no initialized player" ); }
		const auto* player = session->current->game.GetPlayer();
		return VALUE( value::String,, player->GetDifficultyLevel() );
	} ), GSE_CALL );
	object->Set( "initialize_declared_players", NATIVE_CALL( session ) {
		N_EXPECT_ARGS_MIN_MAX( 1, 2 ); N_GETVALUE( ids, 0, Array );
		std::string difficulty = "Citizen";
		if ( arguments.size() == 2 ) { N_GETVALUE( selected, 1, String ); difficulty = selected; }
		session->current->InitializeDeclaredPlayers( GSE_CALL, ids, difficulty );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "set_declared_turn", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( turn, 0, Int );
		auto& f = *session->current;
		if ( !f.declared_world || turn < 1 || uint64_t( turn ) < f.game.GetTurnId() ) { GSE_ERROR( EC.INVALID_CALL, "Invalid declared Council calendar" ); }
		f.SetTurn( turn );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	// Read markers through a new receiving map. The living source is still
	// available for independent erase and unit/city checks.
	object->Set( "world_terrain_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		return VALUE( value::String, , session->current->game.GetMap()->GetTilesPtr()->Serialize().ToString() );
	} ), GSE_CALL );
	object->Set( "read_saved_landmark", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 3 );
		N_GETVALUE( bytes, 0, String );
		N_GETVALUE( x, 1, Int );
		N_GETVALUE( y, 2, Int );
		return session->current->ReadSavedLandmark( GSE_CALL, bytes, x, y );
	} ), GSE_CALL );
	object->Set( "configure_declared_world", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); session->current->ConfigureDeclaredWorld( GSE_CALL ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "declare_relationship", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 3 );
		N_GETVALUE( from, 0, Int );
		N_GETVALUE( to, 1, Int );
		N_GETVALUE( fields, 2, Array );
		session->current->DeclareRelationship( from, to, fields );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "relationship_flags", NATIVE_CALL( session ) {
		N_EXPECT_ARGS_MIN_MAX( 3, 4 );
		N_GETVALUE( from, 0, Int );
		N_GETVALUE( to, 1, Int );
		N_GETVALUE( mask, 2, Int );
		if ( from < 0 || from > 6 || to < -1 || to > 6 || mask < 0 || mask > UINT32_MAX ) { GSE_ERROR( EC.INVALID_CALL, "Invalid relationship mask query" ); }
		auto& matrix = session->current->game.GetDiplomacy();
		if ( arguments.size() == 4 ) {
			N_GETVALUE( enabled, 3, Bool );
			matrix.SetFlags( from, to, mask, enabled );
		}
		return VALUE( value::Int, , matrix.Query( from, to, mask ) );
	} ), GSE_CALL );
	object->Set( "diplomacy_projection", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( kind, 0, String );
		return VALUE( value::String, , session->current->DiplomacyFields( kind ) );
	} ), GSE_CALL );
	object->Set( "place_diplomatic_unit", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 3 );
		N_GETVALUE( id, 0, Int );
		N_GETVALUE( x, 1, Int );
		N_GETVALUE( y, 2, Int );
		session->current->PlaceDiplomaticUnit( GSE_CALL, id, x, y );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "roundtrip_diplomacy", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		session->current->RoundtripDiplomacy();
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "set_declared_research", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 4 ); N_GETVALUE( player, 0, Int ); N_GETVALUE( owned, 1, Array ); N_GETVALUE( target, 2, Int ); N_GETVALUE( science, 3, Int );
		session->current->SetDeclaredResearch( GSE_CALL, player, owned, target, science ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "start_world", NATIVE_CALL( session ) {
		N_EXPECT_ARGS_MAX( 1 ); bool interactive = false; if ( !arguments.empty() ) { N_GETVALUE( requested, 0, Bool ); interactive = requested; }
		session->current->RunNaturalStartup( GSE_CALL, interactive ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "opening_tick", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); auto& f = *session->current;
		f.OpeningTick( GSE_CALL );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "first_turn", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); session->current->game.FirstTurn( GSE_CALL ); return VALUE( value::Undefined ); } ), GSE_CALL );
	object->Set( "retire", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); session->current->Retire(); return VALUE( value::Undefined ); } ), GSE_CALL );
	object->Set( "opening_owner_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::Bool,, session->current->OpeningOwnerProbe( GSE_CALL ) );
	} ), GSE_CALL );
	// The display acknowledgement completes the actual native movement callback;
	// publishing its queued unit updates emits the real readiness notification.
	object->Set( "enable_movement", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); session->current->EnableMovement( GSE_CALL ); return VALUE( value::Undefined ); } ), GSE_CALL );
	object->Set( "finish_unit_move", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( id, 0, Int );
		session->current->FinishUnitMove( GSE_CALL, id ); session->current->EnableRenderCoordinates(); session->current->game.GetUM()->PushUpdates();
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	return object;
}

Value* MakeProductionFixture( GSE_CALLABLE, bool founding, bool selection, const std::string& initial_base_name, size_t fixture_map_size, const std::vector< std::string >& land_names ) {
	const auto session = std::make_shared< ProductionSession >();
	session->current = std::make_shared< ProductionFixture >( GSE_CALL, true, selection, initial_base_name, fixture_map_size, 0, land_names );
	if ( selection ) { session->current->SetupFounding( GSE_CALL ); }
	if ( founding ) { session->current->SetupFounding( GSE_CALL ); }
	auto* object = new FixtureObject( GSE_CALL, session );
	UpdateWrappers( GSE_CALL, object );
	if ( selection ) {
		BindSelectionCycle( GSE_CALL, object );
		object->Set( "selection_navigate", NATIVE_CALL( session ) {
			N_EXPECT_ARGS( 2 ); N_GET_CALLABLE( select_unit, 0 ); N_GET_CALLABLE( select_tile, 1 );
			auto& f = *session->current;
			game::frontend::unit::SelectionController::Candidates candidates;
			for ( const auto& entry : f.game.GetUM()->GetUnits() ) {
				auto* unit = entry.second; const auto* tile = unit->GetTile();
				candidates.push_back( { unit->m_id, unit->m_owner == f.owner->GetSlot() && unit->NeedsOrders(), (int)tile->coord.x, (int)tile->coord.y } );
			}
			const auto selected = f.selection.Navigate(
				std::move( candidates ),
				[ & ]( size_t id ) { select_unit->Run( GSE_CALL, { VALUE( value::Int,, id ) } ); },
				[ & ]() { select_tile->Run( GSE_CALL, {} ); }
			);
			return VALUE( value::Bool,, selected );
		} ), GSE_CALL );
		object->Set( "selection_removed", NATIVE_CALL( session ) {
			N_EXPECT_ARGS( 3 ); N_GETVALUE( id, 0, Int ); N_GET_CALLABLE( select_unit, 1 ); N_GET_CALLABLE( select_tile, 2 );
			auto& f = *session->current;
			if ( f.game.GetUM()->GetUnit( id ) ) { GSE_ERROR( EC.INVALID_CALL, "Removed selection unit still exists" ); }
			game::frontend::unit::SelectionController::Candidates candidates;
			for ( const auto& entry : f.game.GetUM()->GetUnits() ) {
				auto* unit = entry.second; const auto* tile = unit->GetTile();
				candidates.push_back( { unit->m_id, unit->m_owner == f.owner->GetSlot() && unit->NeedsOrders(), (int)tile->coord.x, (int)tile->coord.y } );
			}
			f.selection.Removed( id, f.selection.Selected() == size_t( id ), std::move( candidates ),
				[ & ]( size_t selected ) { select_unit->Run( GSE_CALL, { VALUE( value::Int,, selected ) } ); },
				[ & ]() { select_tile->Run( GSE_CALL, {} ); }
			);
			return VALUE( value::Undefined );
		} ), GSE_CALL );

		object->Set( "is_deferred", NATIVE_CALL( session ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( id, 0, Int );
			return VALUE( value::Bool,, session->current->selection.IsDeferred( id ) );
		} ), GSE_CALL );
		object->Set( "selection_reset", NATIVE_CALL( session ) {
			N_EXPECT_ARGS( 0 ); session->current->selection.Reset(); return VALUE( value::Undefined );
		} ), GSE_CALL );
	}

	object->Set( "with_write", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GET_CALLABLE( callback, 0 );
		Value* result = nullptr;
		session->current->WithWrite( [ & ]() { result = callback->Run( GSE_CALL, {} ); } );
		session->current->Flush( GSE_CALL );
		return result;
	} ), GSE_CALL );
	// Script catch handles GSE errors. Fault-injection tests additionally need
	// to catch native codec failures after exercising production rollback.
	object->Set( "catches_native_failure", NATIVE_CALL() {
		N_EXPECT_ARGS( 1 ); N_GET_CALLABLE( callback, 0 );
		try { callback->Run( GSE_CALL, {} ); }
		catch ( const std::exception& ) { return VALUE( value::Bool,, true ); }
		return VALUE( value::Bool,, false );
	} ), GSE_CALL );
	object->Set( "player_roundtrip", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		const auto& owner = session->current->owner;
		backend::Player received( owner->Serialize() );
		std::unique_ptr< backend::faction::Faction > faction( received.GetFaction() );
		return received.GetWorkshop().Wrap( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "set_turn", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( turn, 0, Int );
		if ( turn <= 0 ) { GSE_ERROR( EC.INVALID_CALL, "invalid fixture turn" ); }
		session->current->SetTurn( turn );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "update_count", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); session->current->Flush( GSE_CALL );
		return VALUE( value::Int,, session->current->updates );
	} ), GSE_CALL );
	object->Set( "add_worker", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( variant, 0, Int );
		session->current->AddWorker( GSE_CALL, variant );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "map_settings_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String );
		return VALUE( value::String,, session->current->MapSettingsSnapshot( kind ) );
	} ), GSE_CALL );
	object->Set( "restore_map_settings", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( bytes, 0, String );
		try { session->current->RestoreMapSettings( bytes ); }
		catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "map_grid_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		try { return session->current->MapGridProbe( GSE_CALL ); }
		catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
	} ), GSE_CALL );
	object->Set( "generated_map_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		try { return session->current->GeneratedMapProbe( GSE_CALL ); }
		catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
	} ), GSE_CALL );
	object->Set( "map_polar_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		try { return session->current->MapGridProbe( GSE_CALL, true ); }
		catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
	} ), GSE_CALL );
	object->Set( "map_mesh_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		try { return session->current->MapMeshProbe( GSE_CALL ); }
		catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
	} ), GSE_CALL );
	object->Set( "rules_settings_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String );
		return VALUE( value::String,, session->current->RulesSettingsSnapshot( kind ) );
	} ), GSE_CALL );
	object->Set( "restore_rules_settings", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( bytes, 0, String );
		try { session->current->RestoreRulesSettings( bytes ); }
		catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "canonical_terrain_codec_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->CanonicalTerrainCodecProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "apply_faction_economy", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( values, 0, Object ); session->current->ApplyFactionEconomy( GSE_CALL, values ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "receive_legacy_height_world", NATIVE_CALL( session, object ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( map_hex, 0, String ); N_GETVALUE( unit_hex, 1, String );
		auto fresh = session->current->ReceiveHeightWorld( GSE_CALL, DecodeHeightFixtureHex( map_hex ), DecodeHeightFixtureHex( unit_hex ) );
		session->current->Retire(); session->retired.push_back( session->current ); session->current = std::move( fresh ); UpdateWrappers( GSE_CALL, object );
		const auto& units = session->current->game.GetUM()->GetUnits(); if ( units.size() != 1 ) { GSE_ERROR( EC.INVALID_CALL, "Legacy fixture requires one actual decoded unit" ); }
		return units.begin()->second->Wrap( GSE_CALL );
	} ), GSE_CALL );

	object->Set( "receive_height_world", NATIVE_CALL( session, object ) {
		N_EXPECT_ARGS( 0 ); auto fresh = session->current->ReceiveHeightWorld( GSE_CALL );
		session->current->Retire(); session->retired.push_back( session->current ); session->current = std::move( fresh ); UpdateWrappers( GSE_CALL, object );
		return VALUE( value::Undefined );
	} ), GSE_CALL );

	object->Set( "construction_owner_binding_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->ConstructionOwnerBindingProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "received_energy_turn_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->ReceivedEnergyTurnProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "energy_journal_counts", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->EnergyJournalCounts( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "energy_codec_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->EnergyCodecProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "terraforming_policy_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->TerraformingPolicyProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "rules_copy_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->RulesCopyProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "rules_record_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->RulesRecordProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "world_sizes_copy_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->WorldSizesCopyProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "global_settings_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String );
		return VALUE( value::String,, session->current->GlobalSettingsSnapshot( kind ) );
	} ), GSE_CALL );
	object->Set( "restore_global_settings", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( bytes, 0, String );
		try { session->current->RestoreGlobalSettings( bytes ); }
		catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "state_rules_wire_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->StateRulesWireProbe( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "set_owner_role", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( role, 0, String ); session->current->SetOwnerRole( role );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "enable_economy", NATIVE_CALL( session, object ) {
		N_EXPECT_ARGS( 0 ); session->current->EnableEconomy();
		UpdateWrappers( GSE_CALL, object );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "research_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String ); return VALUE( value::String,, session->current->ResearchSnapshot( kind ) );
	} ), GSE_CALL );
	object->Set( "restore_research", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( bytes, 0, String );
		try { session->current->RestoreResearch( bytes ); } catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "tile_at", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( x, 0, Int ); N_GETVALUE( y, 1, Int );
		if ( x < 0 || y < 0 || x >= 4 || y >= 4 || x % 2 != y % 2 ) { GSE_ERROR( EC.INVALID_CALL, "invalid fixture tile coordinate" ); }
		return session->current->game.GetMap()->GetTile( x, y )->Wrap( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "next_ids", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		const value::object_properties_t result {
			{ "base", VALUE( value::Int,, backend::base::Base::GetNextId() ) },
			{ "pop", VALUE( value::Int,, session->current->NextPopId() ) },
		};
		return VALUEEXT( value::Object, GSE_CALL, result );
	} ), GSE_CALL );
	object->Set( "terrain_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		return VALUE( value::String,, session->current->game.GetMap()->GetTilesPtr()->Serialize().ToString() );
	} ), GSE_CALL );
	object->Set( "terrain_patch_copy_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); auto& f = *session->current; f.EnableRenderCoordinates();
		std::unique_ptr< ::game::FrontendRequest > copy;
		{
			::game::FrontendRequest source( ::game::FrontendRequest::FR_UPDATE_TILES );
			auto* patch = new ::game::FrontendRequest::terrain_patch_t(); source.data.update_tiles.patch = patch;
			patch->tiles.emplace_back( *f.game.GetMap()->GetTile( 2, 2 ), *f.game.GetMap()->GetTileState( 2, 2 ) );
			patch->tiles[ 0 ].terraforming = backend::map::tile::TERRAFORMING_FOREST;
			patch->tiles[ 0 ].layers[ 0 ].coords.center.x = 17.0f;
			patch->tiles[ 0 ].sprites.push_back( { "actor", 1, "name", {} } );
			patch->actors.emplace( "key", backend::map::sprite_actor_t { "actor", { 1, 2 }, 0.5f } );
			patch->removed.emplace( 1, "actor" ); patch->added.emplace( 2, std::make_pair( "actor", types::Vec3 { 1, 2, 3 } ) );
			copy = std::make_unique< ::game::FrontendRequest >( source );
			patch->tiles[ 0 ].terraforming = 0; patch->tiles[ 0 ].layers[ 0 ].coords.center.x = 99.0f;
			patch->tiles[ 0 ].sprites[ 0 ].actor = "changed"; patch->actors.at( "key" ).name = "changed";
			patch->removed.at( 1 ) = "changed"; patch->added.at( 2 ).first = "changed";
		}
		const auto& patch = *copy->data.update_tiles.patch;
		return VALUE( value::Bool,, patch.tiles[ 0 ].terraforming == backend::map::tile::TERRAFORMING_FOREST &&
			patch.tiles[ 0 ].layers[ 0 ].coords.center.x == 17.0f && patch.tiles[ 0 ].sprites[ 0 ].actor == "actor" &&
			patch.actors.at( "key" ).name == "actor" && patch.removed.at( 1 ) == "actor" && patch.added.at( 2 ).first == "actor" );
	} ), GSE_CALL );
	object->Set( "terrain_random_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( fail, 0, Bool );
		auto& random = *session->current->game.GetRandom(); const auto before = random.GetStateString();
		bool consumed = false, caught = false;
		try {
			const util::random::Random::ScopedState preserve_random( random );
			for ( size_t i = 0; i < 16; ++i ) { random.GetInt64( 0, 1000 ); random.GetFloat( 0.0f, 1.0f ); }
			consumed = random.GetStateString() != before;
			if ( fail ) { throw std::runtime_error( "Synthetic artwork failure" ); }
		} catch ( const std::runtime_error& ) { caught = true; }
		return VALUE( value::Bool,, consumed && random.GetStateString() == before && caught == fail );
	} ), GSE_CALL );
	object->Set( "terrain_sprite_cache_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::Bool,, session->current->TerrainSpriteCacheProbe() );
	} ), GSE_CALL );
	object->Set( "process_pending_bases", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); session->current->ProcessPendingBases( GSE_CALL ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "probe_empty_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( next_id, 0, Int );
		return session->current->ProbeEmptySnapshot( GSE_CALL, next_id );
	} ), GSE_CALL );
	object->Set( "add_snapshot_base", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( x, 0, Int ); N_GETVALUE( y, 1, Int );
		session->current->AddSnapshotBase( GSE_CALL, x, y ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "probe_snapshot_decode", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( bytes, 0, String );
		return session->current->ProbeSnapshotDecode( GSE_CALL, bytes );
	} ), GSE_CALL );
	object->Set( "player_copy_probe", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String );
		return session->current->CopyProbe( GSE_CALL, kind );
	} ), GSE_CALL );
	object->Set( "apply_faction_identity", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( values, 0, Array );
		return session->current->ApplyFactionIdentity( GSE_CALL, values );
	} ), GSE_CALL );
	object->Set( "apply_faction_ratings", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( values, 0, Object );
		return session->current->ApplyFactionRatings( GSE_CALL, values );
	} ), GSE_CALL );
	object->Set( "apply_faction_starting_technologies", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( values, 0, Array );
		return session->current->ApplyFactionStartingTechnologies( GSE_CALL, values );
	} ), GSE_CALL );
	object->Set( "faction_identity_codec", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->FactionIdentityCodec( GSE_CALL );
	} ), GSE_CALL );
	object->Set( "snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::String,, session->current->Snapshot() );
	} ), GSE_CALL );
	object->Set( "corrupt_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String );
		return VALUE( value::String,, session->current->Corrupt( kind ) );
	} ), GSE_CALL );
	object->Set( "restore", NATIVE_CALL( session, object ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( bytes, 0, String );
		try {
			auto receiving = std::make_shared< ProductionFixture >( GSE_CALL, false );
			receiving->Load( GSE_CALL, bytes );
			session->current->Retire();
			session->retired.push_back( session->current );
			session->current = std::move( receiving );
			UpdateWrappers( GSE_CALL, object );
		} catch ( const std::exception& error ) { GSE_ERROR( EC.INVALID_CALL, error.what() ); }
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "base_snapshot", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::String,, session->current->Snapshot() );
	} ), GSE_CALL );
	object->Set( "base_rename_lifetime_probe", NATIVE_CALL() {
		N_EXPECT_ARGS( 0 );
		auto temporary = std::make_unique< ProductionFixture >( GSE_CALL, true, true, "Transient Rename" );
		auto* wrapper = static_cast< value::Object* >( temporary->base->Wrap( GSE_CALL ) );
		auto* validate = static_cast< value::Callable* >( wrapper->Get( "validate_rename" ) );
		auto* apply = static_cast< value::Callable* >( wrapper->Get( "rename" ) );
		auto* undo = static_cast< value::Callable* >( wrapper->Get( "rollback_rename" ) );
		temporary.reset();
		const value::function_arguments_t args { VALUE( value::Int,, 1 ), VALUE( value::Int,, 1 ), VALUE( value::String,, "Transient Rename" ), VALUE( value::String,, "New" ) };
		const auto* result = validate->Run( GSE_CALL, args ); bool applied = false, undone = false;
		try { apply->Run( GSE_CALL, args ); } catch ( const std::exception& ) { applied = true; }
		try { undo->Run( GSE_CALL, { VALUE( value::Int,, 1 ) } ); } catch ( const std::exception& ) { undone = true; }
		return VALUE( value::Bool,, result->type == VT_STRING && applied && undone );
	} ), GSE_CALL );
	object->Set( "reset", NATIVE_CALL( session, object, founding, selection, initial_base_name, fixture_map_size, land_names ) {
		N_EXPECT_ARGS( 0 );
		auto fresh = std::make_shared< ProductionFixture >( GSE_CALL, true, selection, initial_base_name, fixture_map_size, 0, land_names );
		if ( selection ) { fresh->SetupFounding( GSE_CALL ); }
		if ( founding ) { fresh->SetupFounding( GSE_CALL ); }
		session->current->Retire();
		session->retired.push_back( session->current );
		session->current = std::move( fresh );
		UpdateWrappers( GSE_CALL, object );
		if ( founding ) {
			object->Set( "unit_id", VALUE( value::Int,, session->current->colony_id ), GSE_CALL );
			object->Set( "tile", session->current->game.GetMap()->GetTile( 2, 2 )->Wrap( GSE_CALL ), GSE_CALL );
			object->Set( "worker_tile", session->current->game.GetMap()->GetTile( 0, 2 )->Wrap( GSE_CALL ), GSE_CALL );
		}
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	if ( founding || selection ) {
		object->Set( "unit_id", VALUE( value::Int,, session->current->colony_id ), GSE_CALL );
		object->Set( "tile", session->current->game.GetMap()->GetTile( 2, 2 )->Wrap( GSE_CALL ), GSE_CALL );
		object->Set( "worker_tile", session->current->game.GetMap()->GetTile( 0, 2 )->Wrap( GSE_CALL ), GSE_CALL );
		object->Set( "add_scout", NATIVE_CALL( session ) { N_EXPECT_ARGS( 1 ); N_GETVALUE( owner, 0, Int ); return VALUE( value::Int,, session->current->AddScout( GSE_CALL, owner ) ); } ), GSE_CALL );
		object->Set( "add_colony", NATIVE_CALL( session ) { N_EXPECT_ARGS( 2 ); N_GETVALUE( x, 0, Int ); N_GETVALUE( y, 1, Int ); return VALUE( value::Int,, session->current->AdditionalColony( GSE_CALL, x, y ) ); } ), GSE_CALL );
		object->Set( "inspect", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); return session->current->InspectFounding( GSE_CALL ); } ), GSE_CALL );
		object->Set( "unit_recipe_codec_probe", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); return session->current->UnitRecipeCodecProbe( GSE_CALL ); } ), GSE_CALL );
		object->Set( "unit_order_codec_probe", NATIVE_CALL( session ) { N_EXPECT_ARGS( 1 ); N_GETVALUE( id, 0, Int ); return session->current->UnitOrderCodecProbe( GSE_CALL, id ); } ), GSE_CALL );
		object->Set( "unit_definition_codec_probe", NATIVE_CALL( session ) { N_EXPECT_ARGS( 1 ); N_GETVALUE( id, 0, String ); return session->current->UnitDefinitionCodecProbe( GSE_CALL, id ); } ), GSE_CALL );
		object->Set( "unit_order_sync_probe", NATIVE_CALL( session ) { N_EXPECT_ARGS( 1 ); N_GETVALUE( id, 0, Int ); return session->current->UnitOrderSyncProbe( GSE_CALL, id ); } ), GSE_CALL );
		object->Set( "check_unit_readiness", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); return VALUE( value::Bool,, session->current->CheckUnitReadiness() ); } ), GSE_CALL );
		object->Set( "snapshot", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); return VALUE( value::String,, session->current->FoundingSnapshot() ); } ), GSE_CALL );
		object->Set( "configure", NATIVE_CALL( session ) { N_EXPECT_ARGS( 1 ); N_GETVALUE( kind, 0, String ); session->current->ConfigureFounding( kind ); return VALUE( value::Undefined ); } ), GSE_CALL );
	}
	object->Set( "configure_unit", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( id, 0, Int ); N_GETVALUE( kind, 1, String );
		session->current->ConfigureFounding( kind, id ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "frontend_packets", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return session->current->FrontendPackets( GSE_CALL );
	} ), GSE_CALL );

	object->Set( "enable_transport", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); session->current->EnableTransport(); return VALUE( value::Undefined ); } ), GSE_CALL );
	object->Set( "transport", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); return session->current->InspectTransport( GSE_CALL ); } ), GSE_CALL );
	object->Set( "process_events", NATIVE_CALL( session ) { N_EXPECT_ARGS( 0 ); session->current->Process(); return VALUE( value::Undefined ); } ), GSE_CALL );
	// Supply only the display acknowledgement. Actual movement, locking and
	// the shipped handler's completion callable still execute in native code.
	object->Set( "enable_movement", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 );
		session->current->EnableMovement( GSE_CALL );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "finish_unit_move", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 1 ); N_GETVALUE( id, 0, Int );
		session->current->FinishUnitMove( GSE_CALL, id );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "response_event", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 4 ); N_GETVALUE( name, 0, String ); N_GETVALUE( data, 1, Object ); N_GETVALUE( accepted, 2, Bool ); N_GETVALUE( applied, 3, Bool );
		session->current->Response( GSE_CALL, name, data, accepted, applied );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "stage_response_event", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 3 ); N_GETVALUE( name, 0, String ); N_GETVALUE( data, 1, Object ); N_GETVALUE( applied, 2, Bool );
		return VALUE( value::String,, session->current->StageResponse( GSE_CALL, name, data, applied ) );
	} ), GSE_CALL );
	object->Set( "resolve_response_event", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( id, 0, String ); N_GETVALUE( accepted, 1, Bool );
		session->current->ResolveResponse( id, accepted ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "terrain_journal_count", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::Int,, session->current->TerrainJournalCount() );
	} ), GSE_CALL );
	object->Set( "disband_journal_count", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 0 ); return VALUE( value::Int,, session->current->DisbandJournalCount() );
	} ), GSE_CALL );
	object->Set( "server_event", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( name, 0, String ); N_GETVALUE( data, 1, Object );
		session->current->ServerEvent( GSE_CALL, name, data ); return VALUE( value::Undefined );
	} ), GSE_CALL );
	object->Set( "remote_event", NATIVE_CALL( session ) {
		N_EXPECT_ARGS( 2 ); N_GETVALUE( name, 0, String ); N_GET( data, 1, Object );
		session->current->game.AddEvent( new backend::event::Event( &session->current->game, backend::event::Event::ES_CLIENT, 1, GSE_CALL, name, data->value ) );
		return VALUE( value::Undefined );
	} ), GSE_CALL );
	return object;
}

}
