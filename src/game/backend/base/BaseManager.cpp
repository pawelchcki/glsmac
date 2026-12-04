#include "BaseManager.h"

#include "game/backend/Game.h"
#include "game/backend/map/Map.h"
#include "game/backend/State.h"
#include "game/backend/Bindings.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/Player.h"
#include "game/backend/faction/Faction.h"

#include "Base.h"
#include "PopDef.h"
#include "FacilityDef.h"
#include "SecretProjects.h"
#include <algorithm>
#include "game/backend/technology/Table.h"
#include "production/Facility.h"
#include "production/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "game/backend/unit/Def.h"

#include "gse/context/Context.h"
#include "gse/callable/Native.h"
#include "gse/value/Bool.h"
#include "gse/value/Array.h"
#include <memory>
#include <limits>

namespace game {
namespace backend {
namespace base {

static std::string ProductionCaption( Game* game, Player* player, const std::string& id, bool governor ) {
	const auto* choice = player->GetProductionChoice( id );
	if ( !choice ) { return {}; }
	std::string name;
	if ( choice->GetType() == production::Production::PT_UNIT ) {
		const auto* recipe = static_cast<const production::Unit*>(choice);
		const auto* design = player->GetWorkshop().FindChoice(id);
		const auto* def = game->GetUM()->GetUnitDef(recipe->unit_id);
		if ( design && design->slot >= 64 ) { name = design->name; }
		else if ( def ) { name = def->m_name; }
	} else if ( choice->GetType() == production::Production::PT_FACILITY ) {
		const auto* def = game->GetBM()->GetFacilityDef(static_cast<const production::Facility*>(choice)->GetFacilityId());
		if ( def ) { name = def->m_name; }
	} else if ( id == "STOCKPILE_ENERGY" ) { name = "Stockpile Energy"; }
	return name.empty() ? name : ( governor ? "(Gov: " : "(" ) + name + ")";
}

BaseManager::BaseManager( Game* game )
	: BaseManager( game, true ) {}

BaseManager::BaseManager( Game* game, const bool register_with_gc )
	: gse::GCWrappable( register_with_gc ? game->GetGCSpace() : nullptr )
	, m_game( game ) {
	//
}

BaseManager::~BaseManager() {
	Clear();
}

void BaseManager::Clear() {
	for ( auto& it : m_base_facilitydefs ) { delete it.second; }
	m_base_facilitydefs.clear();
	for ( auto& it : m_base_popdefs ) {
		delete it.second;
	}
	m_base_popdefs.clear();
	for ( auto& it : m_bases ) {
		delete it.second;
	}
	m_bases.clear();
	m_unprocessed_bases.clear();
	m_unprocessed_next_id = 0;
	m_registered_base_names.clear();
	m_updated_bases.clear();

	m_base_updates.clear();
}

PopDef* BaseManager::GetPopDef( const std::string& id ) const {
	const auto& it = m_base_popdefs.find( id );
	if ( it != m_base_popdefs.end() ) {
		return it->second;
	}
	else {
		return nullptr;
	}
}

Base* BaseManager::GetBase( const size_t id ) const {
	const auto& it = m_bases.find( id );
	if ( it != m_bases.end() ) {
		return it->second;
	}
	else {
		return nullptr;
	}
}

void BaseManager::DefinePop( PopDef* pop_def ) {
	Log( "Defining base pop ('" + pop_def->m_id + "')" );

	ASSERT( m_base_popdefs.find( pop_def->m_id ) == m_base_popdefs.end(), "Base pop def '" + pop_def->m_id + "' already exists" );

	m_base_popdefs.insert(
		{
			pop_def->m_id,
			pop_def
		}
	);

	auto fr = FrontendRequest( FrontendRequest::FR_BASE_POP_DEFINE );
	NEW( fr.data.base_pop_define.serialized_popdef, std::string, PopDef::Serialize( pop_def ).ToString() );
	m_game->AddFrontendRequest( fr );
}

void BaseManager::UndefinePop( const std::string& id ) {
	Log( "Undefining base pop ('" + id + "')" );

	ASSERT( m_base_popdefs.find( id ) != m_base_popdefs.end(), "Base pop def '" + id + "' does not exist" );

	m_base_popdefs.erase( id );

	auto fr = FrontendRequest( FrontendRequest::FR_BASE_POP_UNDEFINE );
	NEW( fr.data.base_pop_undefine.id, std::string, id );
	m_game->AddFrontendRequest( fr );
}

FacilityDef* BaseManager::GetFacilityDef( const std::string& id ) const {
	const auto& it = m_base_facilitydefs.find( id );
	if ( it != m_base_facilitydefs.end() ) {
		return it->second;
	}
	else {
		return nullptr;
	}
}

void BaseManager::DefineFacility( FacilityDef* facility_def ) {
	Log( "Defining base facility ('" + facility_def->m_id + "')" );

	ASSERT( m_base_facilitydefs.find( facility_def->m_id ) == m_base_facilitydefs.end(), "Base facility def '" + facility_def->m_id + "' already exists" );

	m_base_facilitydefs.insert(
		{
			facility_def->m_id,
			facility_def
		}
	);

	// TODO
	/*auto fr = FrontendRequest( FrontendRequest::FR_BASE_FACILITY_DEFINE );
	NEW( fr.data.base_facility_define.serialized_facilitydef, std::string, FacilityDef::Serialize( facility_def ).ToString() );
	m_game->AddFrontendRequest( fr );*/
}

void BaseManager::UndefineFacility( GSE_CALLABLE, const std::string& id ) {
	Log( "Undefining base facility ('" + id + "')" );

	if ( !m_base_facilitydefs.count( id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unknown facility definition: " + id ); }
	if ( !m_unprocessed_bases.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Cannot remove facility definitions while restoring bases" ); }
	for ( const auto& entry : m_bases ) {
		const auto* base = entry.second;
		if ( base->m_facilities.count( id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Cannot remove a facility definition installed at a base" ); }
		const auto* choice = base->m_owner->GetPlayer()->GetProductionChoice( base->GetProductionState().choice_id );
		if ( choice && choice->GetType() == production::Production::PT_FACILITY && static_cast< const production::Facility* >( choice )->GetFacilityId() == id ) {
			GSE_ERROR( gse::EC.GAME_ERROR, "Cannot remove a facility definition used by active production" );
		}
	}

	delete m_base_facilitydefs.at( id );
	m_base_facilitydefs.erase( id );

	/* TODO
	auto fr = FrontendRequest( FrontendRequest::FR_BASE_FACILITY_UNDEFINE );
	NEW( fr.data.base_facility_undefine.id, std::string, id );
	m_game->AddFrontendRequest( fr );*/
}

std::string BaseManager::ResolveName( const faction::Faction* faction, const bool water, const std::string& requested ) const {
	std::string result = requested;
	std::vector< std::string > names_to_try = {};
	if ( result.empty() ) {
		const auto& names = faction->m_base_names;
		names_to_try = water
			? names.water
			: names.land;
	}
	else if ( m_registered_base_names.find( result ) != m_registered_base_names.end() ) {
		names_to_try = { result };
	}
	if ( !names_to_try.empty() ) {
		size_t cycle = 0;
		bool found = false;
		while ( !found ) {
			cycle++;
			for ( const auto& name_to_try : names_to_try ) {
				result = cycle == 1
					? name_to_try
					: name_to_try + " " + std::to_string( cycle );
				if ( m_registered_base_names.find( result ) == m_registered_base_names.end() ) {
					found = true;
					break;
				}
			}
		}
	}
	return result;
}

void BaseManager::SpawnBase( GSE_CALLABLE, Base* base ) {
	auto* tile = base->GetTile();
	base->m_name = ResolveName( base->m_owner->GetPlayer()->GetFaction(), tile->is_water_tile, base->m_name );
	m_registered_base_names.insert( base->m_name );

	Log( "Spawning base #" + std::to_string( base->m_id ) + " ( " + base->m_name + " ) at " + base->GetTile()->ToString() );

	ASSERT( m_bases.find( base->m_id ) == m_bases.end(), "duplicate base id" );
	m_bases.insert_or_assign( base->m_id, base );

	QueueBaseUpdate( base, BUO_SPAWN );
	auto* map = m_game->GetMap();
	m_game->m_diplomacy.knowledge.Reveal( base->m_owner->GetIndex(), tile->coord.x, tile->coord.y, map->GetWidth(), map->GetHeight(), true );

	auto* state = m_game->GetState();
	if ( state->IsMaster() ) {
		Trigger( GSE_CALL, "base_spawn", ARGS_F( &base ) {
			{
				"base",
				base->Wrap( GSE_CALL )
			},
		}; } );
	}

	RefreshBase( base );
}

void BaseManager::DespawnBase( GSE_CALLABLE, const size_t base_id ) {

	const auto& it = m_bases.find( base_id );
	if ( it == m_bases.end() ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Base id " + std::to_string( base_id ) + " not found" );
	}

	auto* base = it->second;

	Log( "Despawning base #" + std::to_string( base->m_id ) + " at " + base->GetTile()->ToString() );

	auto* tile = base->GetTile();
	ASSERT( tile, "base tile not set" );
	ASSERT( tile->base, "base not found in tile" );
	ASSERT( tile->base == base, "tile base mismatch" );
	tile->base = nullptr;

	m_bases.erase( it );

	auto* state = m_game->GetState();
	if ( state->IsMaster() ) {
		Trigger( GSE_CALL, "base_despawn", ARGS_F( &base ) {
			{
				"base",
				base->Wrap( GSE_CALL )
			}
		}; } );
	}

	// Lifecycle callbacks may have added citizens or refreshed this base.
	// Perform final cleanup after those callbacks, before releasing memory.
	base->ClearWorkedTiles();
	m_registered_base_names.erase( base->m_name );
	{ std::lock_guard guard( m_updated_bases_mutex ); m_updated_bases.erase( base ); }
	QueueBaseUpdate( base, BUO_DESPAWN );
	delete base;
}

const std::map< size_t, Base* >& BaseManager::GetBases() const {
	return m_bases;
}

const BaseManager::popdefs_t& BaseManager::GetBasePopDefs() const {
	return m_base_popdefs;
}

std::vector< std::unique_ptr< Base > > BaseManager::DecodeSnapshotBases( GSE_CALLABLE, std::vector< types::Buffer >& records, const size_t next_id ) {
	const auto previous_next_id = Base::GetNextId();
	std::vector< std::unique_ptr< Base > > staged;
	std::vector< Base* > bases;
	std::unordered_set< size_t > ids;
	try {
		for ( auto& record : records ) {
			auto copy = types::Buffer( record.ToString() );
			auto base = std::unique_ptr< Base >( Base::Deserialize( GSE_CALL, copy, m_game, false ) );
			if ( base->m_id >= next_id || m_bases.count( base->m_id ) || !ids.insert( base->m_id ).second ) { THROW( "duplicate base snapshot identity" ); }
			bases.push_back( base.get() );
			staged.push_back( std::move( base ) );
		}
		Base::AttachSnapshots( GSE_CALL, bases );
		Base::SetNextId( next_id );
	} catch ( ... ) { Base::SetNextId( previous_next_id ); throw; }
	return staged;
}

void BaseManager::ProcessUnprocessed( GSE_CALLABLE ) {
	// Zero means no snapshot was loaded. An explicit empty snapshot still has
	// a positive next ID and must commit that value exactly once.
	if ( !m_unprocessed_next_id ) { return; }
	auto staged = DecodeSnapshotBases( GSE_CALL, m_unprocessed_bases, m_unprocessed_next_id );
	m_unprocessed_bases.clear();
	m_unprocessed_next_id = 0;
	for ( auto& base : staged ) { SpawnBase( GSE_CALL, base.release() ); }
}

void BaseManager::RecreateView( const Base* object ) {
	// Update owner badges, selection membership and position as one replacement.
	const auto pending = m_base_updates.find( object->m_id );
	if ( pending == m_base_updates.end() || !(pending->second.ops & BUO_SPAWN) ) {
		FrontendRequest remove( FrontendRequest::FR_BASE_DESPAWN );
		remove.data.base_despawn.base_id = object->m_id;
		m_game->AddFrontendRequest( remove );
	}
	QueueBaseUpdate( object, BUO_SPAWN );
	QueueBaseUpdate( object, BUO_REFRESH );
}

void BaseManager::PushUpdates() {
	if ( m_game->IsRunning() && !m_base_updates.empty() ) {
		for ( const auto& it : m_base_updates ) {
			const auto base_id = it.first;
			const auto& bu = it.second;
			const auto& base = bu.base;
			if ( bu.ops & BUO_SPAWN ) {
				auto fr = FrontendRequest( FrontendRequest::FR_BASE_SPAWN );
				fr.data.base_spawn.base_id = base->m_id;
				fr.data.base_spawn.slot_index = base->m_owner->GetIndex();
				const auto* tile = base->GetTile();
				fr.data.base_spawn.tile_coords = {
					tile->coord.x,
					tile->coord.y
				};
				const auto c = base->GetRenderCoords();
				fr.data.base_spawn.render_coords = {
					c.x,
					c.y,
					c.z
				};
				NEW( fr.data.base_spawn.name, std::string, base->m_name );
				m_game->AddFrontendRequest( fr );
			}
			if ( bu.ops & BUO_REFRESH ) {
				auto fr = FrontendRequest( FrontendRequest::FR_BASE_UPDATE );
				fr.data.base_update.base_id = base->m_id;
				fr.data.base_update.slot_index = base->m_owner->GetIndex();
				NEW( fr.data.base_update.production_caption, std::string, ProductionCaption(m_game, base->m_owner->GetPlayer(), base->GetProductionState().choice_id, base->m_governor.flags & 128) );
				NEW( fr.data.base_update.name, std::string, base->m_name );
				NEW( fr.data.base_update.faction_id, std::string, base->m_faction->m_id );
				NEW( fr.data.base_update.pops, FrontendRequest::base_pops_t, {} );
				for ( const auto& it : base->m_pops ) {
					fr.data.base_update.pops->push_back(
						{
							it.second.m_def->m_id,
							it.second.m_variant
						}
					);
				}
				m_game->AddFrontendRequest( fr );
			}
			if ( bu.ops & BUO_DESPAWN ) {
				auto fr = FrontendRequest( FrontendRequest::FR_BASE_DESPAWN );
				fr.data.base_despawn.base_id = base_id;
				m_game->AddFrontendRequest( fr );
			}
		}
		m_base_updates.clear();
	}
}

WRAPIMPL_BEGIN( BaseManager )
	WRAPIMPL_PROPS
	WRAPIMPL_TRIGGERS
		{ "get_editable_facilities", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			std::vector<const FacilityDef*> definitions;
			for ( const auto& [id, def] : m_base_facilitydefs ) {
				if ( !IsSecretProject( id ) ) { definitions.push_back( def ); }
			}
			std::ranges::sort( definitions, []( const auto* a, const auto* b ) {
				return std::tie( a->m_render_info.file, a->m_id ) < std::tie( b->m_render_info.file, b->m_id );
			} );
			gse::value::array_elements_t rows;
			for ( const auto* def : definitions ) {
				rows.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
					{ "id", VALUE( gse::value::String,, def->m_id ) }, { "name", VALUE( gse::value::String,, def->m_name ) }
				} ) );
			}
			return VALUE( gse::value::Array,, rows );
		} ) },
		{
			"define_pop",
			NATIVE_CALL( this ) {

				m_game->CheckRW( GSE_CALL );

				N_EXPECT_ARGS( 2 );
				N_GETVALUE( id, 0, String );
				N_GETVALUE( def, 1, Object );

				N_GETPROP( name, def, "name", String );

				render_infos_t rh = {};
				render_infos_t rp = {};
				const auto& f_read_renders = [ &def, &arg, &gc_space, &ctx, &si, &ep, &getprop_val, &obj_it ]( const std::string& key, render_infos_t& out ) {
					N_GETPROP( renders, def, key, Array );
					out.reserve( renders.size() );
					for ( const auto& v : renders ) {
						if ( v->type != gse::VT_OBJECT ) {
							GSE_ERROR( gse::EC.INVALID_CALL, "Pop render elements must be objects" );
						}
						const auto* obj = (gse::value::Object*)v;
						const auto& ov = obj->value;
						const auto r = RenderInfo::FromValue( GSE_CALL, ov );
						out.push_back( r );
					}
				};
				f_read_renders( "renders_human", rh );
				f_read_renders( "renders_progenitor", rp );

				PopDef::pop_flags_t flags = PopDef::PF_NONE;
				N_GETPROP_OPT( bool, can_work_tiles, def, "tile_worker", Bool, false );
				if ( can_work_tiles ) {
					flags |= PopDef::PF_TILE_WORKER;
				}

				DefinePop( new PopDef( id, name, rh, rp, flags ) );

				return VALUE( gse::value::Undefined );
			} )
		},
		{
			"undefine_pop",
			NATIVE_CALL( this ) {

				m_game->CheckRW( GSE_CALL );

				N_EXPECT_ARGS( 1 );
				N_GETVALUE( id, 0, String );

				UndefinePop( id );

				return VALUE( gse::value::Undefined );
			} )
		},
		{
			"get_pop_renders",
			NATIVE_CALL( this ) {

				N_EXPECT_ARGS( 1 );
				N_GETVALUE_UNWRAP( player, 0, Player );

				gse::value::object_properties_t defs = {};

				const auto& faction = player->GetFaction();

				for ( const auto& it : m_base_popdefs ) {
					gse::value::array_elements_t variants = {};
					const auto& renders = ( faction->m_flags & faction::Faction::FF_PROGENITOR )
						? it.second->m_renders_progenitor
						: it.second->m_renders_human
					;
					for ( const auto& render : renders ) {
						variants.push_back( VALUE( gse::value::String,, render.file + ":crop(" + std::to_string( render.x ) + "," + std::to_string( render.y ) + "," + std::to_string( render.x + render.width - 1 ) + "," + std::to_string( render.y + render.height - 1 ) + ")" ) );
					}
					defs.insert({ it.first, VALUE( gse::value::Array,, variants ) } );
				}

				return VALUE( gse::value::Object,, GSE_CALL_NOGC, defs );
			} )
		},
		{
			"define_facility",
			NATIVE_CALL( this ) {

				m_game->CheckRW( GSE_CALL );

				N_EXPECT_ARGS( 2 );
				N_GETVALUE( id, 0, String );
				N_GETVALUE( def, 1, Object );

				N_GETPROP( name, def, "name", String );
				N_GETPROP( description, def, "description", String );
				N_GETPROP( cost, def, "cost", Int );
				N_GETPROP_OPT( int64_t, cost_rows, def, "cost_rows", Int, 0 );
				if ( cost_rows < 0 || cost_rows > std::numeric_limits< int64_t >::max() / 10 ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid facility row cost" ); }
				if ( cost < 0 ) { GSE_ERROR( gse::EC.GAME_ERROR, "Facility cost cannot be negative" ); }

				N_GETPROP( render, def, "render", Object );
				const auto r = RenderInfo::FromValue( GSE_CALL, render );

				N_GETPROP_OPT( int64_t, maintenance, def, "maintenance", Int, 0 );
				N_GETPROP_OPT( int64_t, prerequisite, def, "prerequisite", Int, -1 );
				N_GETPROP_OPT( gse::value::array_elements_t, grants, def, "grants", Array, {} );
				if ( maintenance < 0 || prerequisite < -2 || prerequisite >= technology::Table::COUNT || grants.size() > 256 ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid facility rules" ); }
				std::vector< std::string > grant_ids;
				for ( const auto* grant : grants ) {
					if ( grant->type != gse::VT_STRING ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid facility grant" ); }
					grant_ids.push_back( static_cast< const gse::value::String* >( grant )->value );
				}
				DefineFacility( new FacilityDef( id, name, description, cost, r, cost_rows, maintenance, prerequisite, std::move( grant_ids ) ) );

				return VALUE( gse::value::Undefined );
			} )
		},
		{
			"undefine_facility",
			NATIVE_CALL( this ) {

				m_game->CheckRW( GSE_CALL );

				N_EXPECT_ARGS( 1 );
				N_GETVALUE( id, 0, String );

				UndefineFacility( GSE_CALL, id );

				return VALUE( gse::value::Undefined );
			} )
		},

		{
			"spawn_base",
			NATIVE_CALL( this ) {

				m_game->CheckRW( GSE_CALL );

				N_EXPECT_ARGS_MIN_MAX( 3, 4 );
				N_GETVALUE_UNWRAP( owner, 0, Player );
				N_GETVALUE_UNWRAP( tile, 1, map::tile::Tile );

				N_GETVALUE( info, 2, Object );
				N_GETPROP_OPT( std::string, name, info, "name", String, "" );
				ProductionState initial_production;
				if ( info.find( "initial_production" ) != info.end() ) {
					N_GETPROP( plan, info, "initial_production", Object );
					if ( plan.size() != 2 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Initial production requires choice_id and minerals" ); }
					N_GETPROP( choice, plan, "choice_id", String ); N_GETPROP( minerals, plan, "minerals", Int );
					initial_production = { choice, minerals, 0 };
					Base::ValidateInitialProduction( GSE_CALL, m_game, owner, initial_production );
				}

				std::map< std::string, const FacilityDef* > facilities = {};
				{
					const auto& it = info.find( "facilities" );
					if ( it != info.end() ) {
						if ( it->second->type != gse::VT_ARRAY ) {
							GSE_ERROR( gse::EC.GAME_ERROR, "Facilities must be array, found: " + it->second->GetTypeString() );
						}
						for ( const auto& f : ((gse::value::Array*)it->second)->value ) {
							if ( f->type != gse::VT_STRING ) {
								GSE_ERROR( gse::EC.GAME_ERROR, "Facilities elements must be string IDs, found: " + f->GetTypeString() );
							}
							const auto& id = ((gse::value::String*)f)->value;
							if ( facilities.find( id ) != facilities.end() ) {
								GSE_ERROR( gse::EC.GAME_ERROR, "Duplicate base facility: " + id );
							}
							const auto& f_it = m_base_facilitydefs.find( id );
							if ( f_it == m_base_facilitydefs.end() ) {
								GSE_ERROR( gse::EC.GAME_ERROR, "Unknown base facility: " + id );
							}
							facilities.insert({ id, f_it->second } );
						}
					}
				}

				auto* base = new Base(
					m_game,
					Base::GetNextId(),
					owner->GetSlot(),
					owner->GetFaction(),
					tile,
					name,
					facilities,
					{}
				);

				base->m_production = initial_production;
				SpawnBase( GSE_CALL, base );

				return base->Wrap( GSE_CALL );
			} )
		},
		{
			"despawn_base",
			NATIVE_CALL( this ) {

				m_game->CheckRW( GSE_CALL );

				N_EXPECT_ARGS( 1 );

				if ( arguments.at( 0 )->type == gse::VT_INT ) {
					N_GETVALUE( base_id, 0, Int );
					DespawnBase( GSE_CALL, base_id );
				}
				else {
					N_GETVALUE_UNWRAP( base, 0, Base );
					DespawnBase( GSE_CALL, base->m_id );
				}

				return VALUE( gse::value::Undefined );
			} )
		},
		{
			"get_bases",
			NATIVE_CALL( this ) {
				N_EXPECT_ARGS( 0 );
				gse::value::array_elements_t arr = {};
				arr.reserve( m_bases.size() );
				for ( const auto& it : m_bases ) {
					arr.push_back( it.second->Wrap( GSE_CALL ) );
				}

				return VALUE( gse::value::Array,, arr );
			} )
		},
	};
WRAPIMPL_END_PTR()

UNWRAPIMPL_PTR( BaseManager )

void BaseManager::TriggerUpdates( GSE_CALLABLE ) {
	std::lock_guard guard( m_updated_bases_mutex );
	for ( const auto& base : m_updated_bases ) {
		m_game->Trigger( GSE_CALL, "update_base", ARGS_F( base ) {
			{
				"base",
				base->Wrap( GSE_CALL )
			},
		}; } );
	}
	m_updated_bases.clear();
}

void BaseManager::Serialize( types::Buffer& buf, bool include_actors ) const {
	buf.WriteString( "GLSMAC_BASES_V3" );

	Log( "Serializing " + std::to_string( m_base_popdefs.size() ) + " base pop defs" );
	buf.WriteInt( m_base_popdefs.size() );
	const std::map< std::string, PopDef* > sorted_popdefs( m_base_popdefs.begin(), m_base_popdefs.end() );
	for ( const auto& it : sorted_popdefs ) {
		buf.WriteString( it.first );
		buf.WriteString( PopDef::Serialize( it.second ).ToString() );
	}
	buf.WriteInt( m_base_facilitydefs.size() );
	const std::map< std::string, FacilityDef* > sorted_facilities( m_base_facilitydefs.begin(), m_base_facilitydefs.end() );
	for ( const auto& it : sorted_facilities ) { buf.WriteString( FacilityDef::Serialize( it.second ).ToString() ); }

	Log( "Serializing " + std::to_string( m_bases.size() ) + " bases" );
	buf.WriteInt( include_actors ? m_bases.size() : 0 );
	if ( include_actors ) for ( const auto& it : m_bases ) {
		buf.WriteString( Base::Serialize( it.second ).ToString() );
	}
	buf.WriteInt( Base::GetNextId() );

	Log( "Saved next base id: " + std::to_string( Base::GetNextId() ) );
}

void BaseManager::Deserialize( GSE_CALLABLE, types::Buffer& buf ) {
	ASSERT( m_base_popdefs.empty(), "base pop defs not empty" );
	ASSERT( m_bases.empty(), "bases not empty" );
	ASSERT( m_unprocessed_bases.empty(), "unprocessed bases not empty" );
	ASSERT( m_base_facilitydefs.empty(), "facility defs not empty" );
	if ( buf.ReadString() != "GLSMAC_BASES_V3" ) { THROW( "unsupported base snapshot version" ); }
	const auto read_count = [ &buf ]() {
		const auto count = buf.ReadInt();
		if ( count < 0 || uint64_t( count ) > ( buf.lenw - buf.lenr ) / 6 ) { THROW( "invalid base snapshot count" ); }
		return size_t( count );
	};
	std::map< std::string, std::unique_ptr< PopDef > > pops;
	std::map< std::string, std::unique_ptr< FacilityDef > > facilities;
	std::vector< types::Buffer > bases;

	size_t sz = read_count();
	for ( size_t i = 0 ; i < sz ; i++ ) {
		const auto name = buf.ReadString();
		auto b = types::Buffer( buf.ReadString() );
		auto def = std::unique_ptr< PopDef >( PopDef::Deserialize( b ) );
		if ( name != def->m_id || pops.count( name ) || b.lenr != b.lenw ) { THROW( "invalid duplicate pop definition" ); }
		pops.emplace( name, std::move( def ) );
	}
	sz = read_count();
	for ( size_t i = 0; i < sz; ++i ) {
		auto b = types::Buffer( buf.ReadString() );
		auto def = std::unique_ptr< FacilityDef >( FacilityDef::Deserialize( b ) );
		if ( facilities.count( def->m_id ) || b.lenr != b.lenw ) { THROW( "invalid duplicate facility definition" ); }
		facilities.emplace( def->m_id, std::move( def ) );
	}
	sz = read_count();
	for ( size_t i = 0; i < sz; ++i ) { bases.emplace_back( buf.ReadString() ); }
	const auto next_id = buf.ReadInt();
	if ( next_id <= 0 || buf.lenr != buf.lenw ) { THROW( "invalid base snapshot id or trailing data" ); }
	// Parse the complete framing and definitions before publishing any registry.
	for ( auto& def : pops ) { DefinePop( def.second.release() ); }
	for ( auto& def : facilities ) { DefineFacility( def.second.release() ); }
	if ( m_game->IsRunning() ) {
		auto staged = DecodeSnapshotBases( GSE_CALL, bases, next_id );
		for ( auto& base : staged ) { SpawnBase( GSE_CALL, base.release() ); }
	} else { m_unprocessed_bases = std::move( bases ); m_unprocessed_next_id = next_id; }

	Log( "Loaded next base id: " + std::to_string( next_id ) );
}

void BaseManager::RefreshBase( const Base* base ) {
	QueueBaseUpdate( base, BUO_REFRESH );
}

void BaseManager::AddUpdateTrigger( Base* base ) {
	std::lock_guard guard( m_updated_bases_mutex );
	m_updated_bases.insert( base );
}

void BaseManager::GetReachableObjects( std::unordered_set< Object* >& reachable_objects ) {
	gse::GCWrappable::GetReachableObjects( reachable_objects );

	GC_DEBUG_BEGIN( "BaseManager" );

	GC_DEBUG_BEGIN( "bases" );
	for ( const auto& it : m_bases ) {
		it.second->GetReachableObjects( reachable_objects );
	}
	GC_DEBUG_END();

	GC_DEBUG_END();
}

void BaseManager::QueueBaseUpdate( const Base* base, const base_update_op_t op ) {
	auto it = m_base_updates.find( base->m_id );
	if ( it == m_base_updates.end() ) {
		it = m_base_updates.insert(
			{
				base->m_id,
				{
					{},
					base,
				}
			}
		).first;
	}
	auto& update = it->second;
	if ( op == BUO_DESPAWN ) {
		if ( update.ops & BUO_SPAWN ) {
			// if base is despawned immediately after spawning - frontend doesn't need to know
			m_base_updates.erase( it );
			return;
		}
		update.ops = BUO_NONE; // clear other actions if base was despawned
	}
	if ( op == BUO_SPAWN || op == BUO_REFRESH ) {
		if ( update.ops & BUO_DESPAWN ) {
			// do not despawn if it needs to spawn or refresh, i.e. if event was rolled back
			update.ops = (base_update_op_t)( (uint8_t)update.ops & ~BUO_DESPAWN);
			if ( op == BUO_SPAWN ) {
				// if there's pending despawn event it means unit was already spawned, nothing to do
				m_base_updates.erase( it );
				return;
			}
		}
	}
	// add to operations list
	update.ops = (base_update_op_t)( (uint8_t)update.ops | (uint8_t)op );
}

}
}
}
