#include "Base.h"
#include "Hurry.h"
#include "SecretProjects.h"
#include "gse/value/Null.h"

#include "FacilityDef.h"
#include "NutrientCost.h"
#include "Pop.h"
#include "PopDef.h"
#include "ProductionCost.h"
#include "ProductionSwitchCost.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/Random.h"
#include "game/backend/State.h"
#include "game/backend/ai/Production.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/resource/ResourceManager.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/callable/Native.h"
#include "gse/context/Context.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"
#include "gse/value/Undefined.h"
#include "production/Facility.h"
#include "production/Unit.h"
#include <algorithm>
#include <limits>
#include <memory>
#include <set>
#include <stdexcept>

namespace game {
namespace backend {
namespace base {

static size_t next_id = 1;
const size_t Base::GetNextId() {
	return next_id;
}
const void Base::SetNextId( const size_t id ) {
	next_id = id;
}

Base::Base(
	Game* game,
	const size_t id,
	slot::Slot* owner,
	faction::Faction* faction,
	map::tile::Tile* tile,
	const std::string& name,
	const facilities_t& facilities,
	const pops_t& pops,
	const size_t next_pop_id,
	const bool attach_tile
)
	: MapObject( game->GetMap(), tile )
	, m_game( game )
	, m_id( id )
	, m_owner( owner )
	, m_faction( faction )
	, m_name( name )
	, m_facilities( facilities )
	, m_pops( pops )
	, m_next_pop_id( next_pop_id ) {
	if ( next_id <= id ) {
		next_id = id + 1;
	}
	if ( attach_tile ) {
		ASSERT( !tile->base, "tile already has base" );
		if ( auto* manager = game->GetBM() ) {
			for ( const auto& [ id, def ] : manager->m_base_facilitydefs ) {
				if ( def->GrantedTo( owner->GetPlayer() ) ) { m_facilities.emplace( id, def ); }
			}
		}
		tile->base = this;
	}
	m_tile = tile;
	for ( auto& it : m_pops ) {
		it.second.SetBase( this );
	}
}

const Game* const Base::GetGame() const {
	return m_game;
}

static const FacilityDef* ResolveProduction( Game* game, slot::Slot* owner, const std::string& id ) {
	const auto* choice = owner->GetPlayer()->GetProductionChoice( id );
	if ( !choice || choice->GetType() != production::Production::PT_FACILITY ) { return nullptr; }
	const auto* def = game->GetBM()->GetFacilityDef( static_cast< const production::Facility* >( choice )->GetFacilityId() );
	return def && ( def->GetMineralCost( game, owner->GetPlayer() ) > 0 || HasDeclaredMineralCost( game, owner->GetPlayer(), def->m_cost_rows ) ) ? def : nullptr;
}

static const production::Unit* ResolveUnitProduction( Game* game, slot::Slot* owner, const std::string& id ) {
	const auto* choice = owner->GetPlayer()->GetProductionChoice( id );
	if ( !choice || choice->GetType() != production::Production::PT_UNIT ) { return nullptr; }
	const auto* recipe = static_cast< const production::Unit* >( choice );
	const auto* def = game->GetUM() ? game->GetUM()->GetUnitDef( recipe->unit_id ) : nullptr;
	// Resolve the live price even for a same-project preview, so overflow is
	// rejected consistently before selection or production state can change.
	return def && def->CanProduce() && recipe->GetMineralCost( game, owner->GetPlayer() ) >= 0 ? recipe : nullptr;
}

void Base::ValidateInitialProduction( GSE_CALLABLE, Game* game, Player* player, const ProductionState& state ) {
	if ( !game->CanInitializeProduction() || state.choice_id.empty() || state.minerals < 0 || state.minerals > 1000000 || state.last_processed_turn != 0 ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Invalid initial production plan" );
	}
	if ( player->GetRole() != Player::PR_SINGLE || ( !game->GetState()->IsHotseat() && ( !game->GetState()->HasOfflineSinglePlayerRoster() || game->GetState()->m_settings.global.map.type != settings::MapSettings::MT_MAPFILE ) ) ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Initial production requires offline single-player Load Map startup" );
	}
	for ( const auto& entry : game->GetBM()->GetBases() ) {
		if ( entry.second->m_owner == player->GetSlot() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Initial production requires the first city" ); }
	}
	try {
		const auto* recipe = ResolveUnitProduction( game, player->GetSlot(), state.choice_id );
		if ( !recipe || game->GetUM()->GetUnitDef( recipe->unit_id )->GetMovementType() != unit::MT_LAND ) { GSE_ERROR( gse::EC.GAME_ERROR, "Initial production requires an available land-unit recipe" ); }
	} catch ( const std::overflow_error& error ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
}

static gse::value::Array* WrapQueue( GSE_CALLABLE, const std::vector< std::string >& waiting ) {
	gse::value::array_elements_t entries;
	for ( const auto& id : waiting ) { entries.push_back( VALUE( gse::value::String, , id ) ); }
	return VALUE( gse::value::Array, , entries );
}

static std::vector< std::string > ReadQueue( GSE_CALLABLE, const gse::value::array_elements_t& entries ) {
	if ( entries.size() > 8 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Production queue has eight waiting rows" ); }
	std::vector< std::string > queue;
	for ( auto* entry : entries ) {
		auto* value = entry->Deref();
		if ( value->type != gse::VT_STRING ) { GSE_ERROR( gse::EC.INVALID_CALL, "A waiting order requires a project ID" ); }
		queue.push_back( static_cast< gse::value::String* >( value )->value );
	}
	return queue;
}

static gse::value::Object* WrapProduction( GSE_CALLABLE, const ProductionState& state ) {
	gse::value::object_properties_t data{
		{ "choice_id", VALUE( gse::value::String, , state.choice_id ) },
		{ "minerals", VALUE( gse::value::Int, , state.minerals ) },
		{ "last_processed_turn", VALUE( gse::value::Int, , state.last_processed_turn ) },
	};
	if ( state.governor_retool_turn ) { data[ "governor_retool_turn" ] = VALUE( gse::value::Int, , state.governor_retool_turn ); }
	if ( state.last_hurry_turn ) { data[ "last_hurry_turn" ] = VALUE( gse::value::Int, , state.last_hurry_turn ); }
	if ( !state.waiting.empty() ) { data[ "waiting" ] = WrapQueue( GSE_CALL, state.waiting ); }
	return VALUEEXT( gse::value::Object, GSE_CALL, data );
}

static bool IsStockpile( const Player* player, const std::string& id ) {
	const auto* choice = player->GetProductionChoice( id );
	return id == "STOCKPILE_ENERGY" && choice && choice->GetType() == production::Production::PT_CUSTOM;
}

std::string Base::PromoteWaiting( ProductionState& state, const std::string& installing ) const {
	const auto* player = m_owner->GetPlayer();
	while ( !state.waiting.empty() ) {
		auto id = std::move( state.waiting.front() );
		state.waiting.erase( state.waiting.begin() );
		const auto* def = ResolveProduction( m_game, m_owner, id );
		if ( def && def->m_id != installing && !m_facilities.contains( def->m_id ) && def->IsAvailable( m_game, player ) && CanBuildProject( m_game, def->m_id ) ) { return id; }
		if ( IsStockpile( player, id ) ) { return id; }
		const auto* recipe = ResolveUnitProduction( m_game, m_owner, id );
		const auto* design = player->GetWorkshop().FindChoice( id );
		if ( recipe && ( !design || !design->obsolete ) && GetUnitProductionTile( m_game->GetUM()->GetUnitDef( recipe->unit_id ) ) ) { return id; }
	}
	return {};
}

void Base::ProductionChanged() {
	m_game->GetBM()->RefreshBase( this );
	TriggerUpdate();
}

static bool SameProduction( const FacilityDef* previous_def, const production::Unit* previous_recipe, const FacilityDef* def, const production::Unit* recipe ) {
	return ( previous_def && def && previous_def->m_id == def->m_id ) ||
		( previous_recipe && recipe && previous_recipe->unit_id == recipe->unit_id );
}

int64_t Base::GetProductionSwitchLoss( GSE_CALLABLE, const std::string& choice_id ) {
	const auto* def = ResolveProduction( m_game, m_owner, choice_id );
	const auto* recipe = ResolveUnitProduction( m_game, m_owner, choice_id );
	const bool stockpile = IsStockpile( m_owner->GetPlayer(), choice_id ) && m_owner->GetPlayer()->HasStockpileProject();
	if ( !def && !recipe && !stockpile ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unknown or unsupported production choice: " + choice_id ); }
	if ( recipe ) {
		const auto* design = m_owner->GetPlayer()->GetWorkshop().FindChoice( choice_id );
		if ( design && design->obsolete && choice_id != m_production.choice_id ) { GSE_ERROR( gse::EC.GAME_ERROR, "Design is obsolete" ); }
		const auto* unit_def = m_game->GetUM()->GetUnitDef( recipe->unit_id );
		if ( !GetUnitProductionTile( unit_def ) ) {
			GSE_ERROR( gse::EC.GAME_ERROR, unit_def->GetMovementType() == unit::MT_WATER ? "Sea worker requires an unlocked friendly launch tile" : "Unit requires an unlocked friendly launch tile" );
		}
	}
	if ( def && ( !def->IsAvailable( m_game, m_owner->GetPlayer() ) || !CanBuildProject( m_game, def->m_id ) ) ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Production prerequisite is unavailable or project completed" );
	}
	if ( def && m_facilities.count( def->m_id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Facility is already installed" ); }
	if ( m_facilities.contains( "SKUNKWORKS" ) && m_owner->GetPlayer()->GetWorkshop().faction ) { return 0; }
	if ( m_production.choice_id.empty() || stockpile || IsStockpile( m_owner->GetPlayer(), m_production.choice_id ) ) { return 0; }
	const auto* previous_def = ResolveProduction( m_game, m_owner, m_production.choice_id );
	const auto* previous_recipe = ResolveUnitProduction( m_game, m_owner, m_production.choice_id );
	if ( SameProduction( previous_def, previous_recipe, def, recipe ) ) { return 0; }
	// Only definitions with installed rows (or known legacy recipes) carry a
	// production category. Synthetic custom facilities without that metadata
	// can be built from idle, but cannot preview a retool charge.
	const auto declared = []( const FacilityDef* facility ) {
		return !facility || facility->m_cost_rows > 0 || facility->m_id == "HEADQUARTERS" || facility->m_id == "RECYCLING_TANKS" || facility->m_id == "COMMAND_CENTER" || facility->m_id == "SKUNKWORKS" || facility->m_id == "PERIMETER_DEFENSE" || IsSecretProject( facility->m_id );
	};
	if ( !declared( def ) || !declared( previous_def ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unclassified facility production switch" ); }
	const auto role = m_owner->GetPlayer()->GetRole();
	if ( role == Player::PR_COMPUTER && m_faction->m_id == "UNIVERSITY" && previous_def && previous_def->m_id == "RECYCLING_TANKS" && recipe && recipe->unit_id == "Formers" && m_production.minerals <= 13 ) { return 0; }
	if ( role == Player::PR_COMPUTER && previous_recipe && m_facilities.contains( "HEADQUARTERS" ) ) {
		if ( m_game->GetTurnId() == 2 && previous_recipe->unit_id == "ScoutPatrol" && def && def->m_id == "RECYCLING_TANKS" && m_production.minerals <= 10 ) { return 0; }
		if ( recipe && recipe->unit_id == "Formers" && previous_recipe->unit_id == "ColonyPod" && m_game->GetTurnId() > 3 && ( m_faction->m_id == "HIVE" || m_faction->m_id == "PEACEKEEPERS" ) && m_production.minerals <= 25 ) { return 0; }
		if ( recipe && ( m_game->GetTurnId() == 3 || ( m_faction->m_id == "MORGANITES" && m_game->GetTurnId() > 3 ) ) && uint64_t( m_production.last_processed_turn ) == m_game->GetTurnId() ) {
			const auto* design = m_owner->GetPlayer()->GetWorkshop().FindChoice( choice_id );
			const auto& name = design ? design->name : m_game->GetUM()->GetUnitDef( recipe->unit_id )->m_name;
			if ( ai::OpeningRetool( m_faction->m_id, previous_recipe->unit_id, recipe->unit_id, name ) ) {
				N_ARGS
				const auto& intake = GetIntake( GSE_CALL )->value;
				const auto& consumption = GetConsumption( GSE_CALL )->value;
				N_GETPROP( minerals, intake, "MINERALS", Int );
				N_GETPROP( support, consumption, "MINERALS", Int );
				return std::clamp< int64_t >( minerals - support, 0, m_production.minerals );
			}
		}
	}
	const bool computer_unit_switch = role == Player::PR_COMPUTER && previous_recipe && recipe;
	if ( computer_unit_switch && m_production.minerals > 10 ) { GSE_ERROR( gse::EC.GAME_ERROR, "Computer production switching above the opening mineral range is unsupported" ); }
	if ( ( role != Player::PR_SINGLE && role != Player::PR_HOST && role != Player::PR_PLAYER && !computer_unit_switch ) || m_facilities.count( "SKUNKWORKS" ) || ( !previous_def && !previous_recipe ) || m_production.minerals < 0 || m_production.minerals > 1000000 ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Production switching is unsupported for this context" );
	}
	const auto valid_cost = [ & ]( const FacilityDef* facility, const production::Unit* unit ) {
		const auto cost = unit ? unit->GetMineralCost( m_game, m_owner->GetPlayer() ) : facility->GetMineralCost( m_game, m_owner->GetPlayer() );
		return cost >= 0 && cost <= 1000000;
	};
	if ( !valid_cost( previous_def, previous_recipe ) || !valid_cost( def, recipe ) ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Production switching is unsupported for this project cost" );
	}
	// The recorded basic-item arithmetic depends only on equality, not which
	// differing basic item is chosen. Representative basic codes keep application
	// definition IDs separate from original fixture table indices.
	const auto lost = BasicProductionSwitchLoss( previous_def ? -1 : 0, def ? -2 : 1, int( m_production.minerals ) );
	// The bounded opening computer observations preserve their mineral store.
	// Charged computer switches and facility decisions remain unsupported.
	if ( computer_unit_switch && lost != 0 ) { GSE_ERROR( gse::EC.GAME_ERROR, "Charged computer production switching is unsupported" ); }
	return lost;
}

ProductionState Base::SelectProduction( GSE_CALLABLE, const std::string& choice_id, bool governor ) {
	m_game->CheckRW( GSE_CALL );
	auto lost = GetProductionSwitchLoss( GSE_CALL, choice_id );
	const auto turn = int64_t( m_game->GetTurnId() );
	if ( governor && m_production.governor_retool_turn == turn ) { lost = 0; }
	const auto* def = ResolveProduction( m_game, m_owner, choice_id );
	const auto* recipe = ResolveUnitProduction( m_game, m_owner, choice_id );
	const auto previous = m_production;
	if ( SameProduction( ResolveProduction( m_game, m_owner, m_production.choice_id ), ResolveUnitProduction( m_game, m_owner, m_production.choice_id ), def, recipe ) ) { return previous; }
	m_production.choice_id = choice_id;
	if ( governor && lost ) { m_production.governor_retool_turn = turn; }
	m_production.minerals -= lost;
	m_production.last_processed_turn = m_game->GetTurnId();
	m_unit_production.reset();
	ProductionChanged();
	return previous;
}

Base::ProductionResult Base::ProcessProduction( GSE_CALLABLE, const int64_t turn, const int64_t minerals ) {
	m_game->CheckRW( GSE_CALL );
	if ( turn <= 0 || uint64_t( turn ) != m_game->GetTurnId() || turn <= m_production.last_processed_turn || minerals < 0 ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Invalid or already processed production turn or mineral credit" );
	}
	ProductionResult result { m_production, "" };
	auto next = m_production;
	next.last_processed_turn = turn;
	const FacilityDef* def = nullptr;

	if ( turn > m_riot_until && !next.choice_id.empty() && !IsStockpile( m_owner->GetPlayer(), next.choice_id ) ) {
		def = ResolveProduction( m_game, m_owner, next.choice_id );
		const auto* recipe = ResolveUnitProduction( m_game, m_owner, next.choice_id );
		if ( ( !def && !recipe ) || ( def && m_facilities.count( def->m_id ) ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Production choice is unavailable or already installed" ); }
		if ( minerals > std::numeric_limits< int64_t >::max() - next.minerals ) { GSE_ERROR( gse::EC.GAME_ERROR, "Production mineral credit overflow" ); }
		next.minerals += minerals;
		const auto cost = recipe ? recipe->GetMineralCost( m_game, m_owner->GetPlayer(), m_facilities.contains( "SKUNKWORKS" ) ) : def->GetMineralCost( m_game, m_owner->GetPlayer() );
		if ( next.minerals >= cost ) {
			if ( recipe ) {
				const auto* player = m_owner->GetPlayer();
				const bool citizen_capital = player->GetRole() == Player::PR_SINGLE && player->GetDifficultyLevel() == "Citizen" && m_faction->m_id == "GAIANS" && m_facilities.contains( "HEADQUARTERS" ) && m_game->GetState()->HasOfflineSinglePlayerRoster();
				// The human capital can launch its Pod at size one, retaining its
				// last citizen. The rival size-one capitals accumulate minerals.
				const bool keep_last_citizen = citizen_capital && recipe->unit_id == "ColonyPod" && m_pops.size() == 1 && std::ranges::none_of( m_game->GetBM()->GetBases(), [ & ]( const auto& entry ) {
												   return entry.second != this && entry.second->m_owner == m_owner;
											   } )
					&& std::ranges::none_of( m_game->GetUM()->GetUnits(), [ & ]( const auto& entry ) {
												   return entry.second->m_owner == m_owner && entry.second->m_def->m_id == "ColonyPod";
											   } );
				if ( m_pops.size() > size_t( recipe->population_cost ) || keep_last_citizen ) {
					next.minerals -= cost;
					const auto promoted = PromoteWaiting( next );
					const auto governor = promoted.empty() ? NextGovernorProduction() : std::string{};
					if ( !promoted.empty() ) { next.choice_id = promoted; }
					else if ( !governor.empty() ) { next.choice_id = governor; }
					else if ( !m_owner->GetPlayer()->GetWorkshop().FindChoice( next.choice_id ) ) { next.choice_id.clear(); }
					if ( citizen_capital && promoted.empty() && governor.empty() ) {
						if ( recipe->unit_id == "Formers" && ResolveUnitProduction( m_game, m_owner, "COLONY_POD" ) ) {
							next.choice_id = "COLONY_POD";
						}
						else if ( recipe->unit_id == "ColonyPod" && !m_facilities.contains( "RECYCLING_TANKS" ) ) {
							const auto* tanks = ResolveProduction( m_game, m_owner, "RECYCLING_TANKS" );
							if ( tanks && tanks->IsAvailable( m_game, player ) ) { next.choice_id = "RECYCLING_TANKS"; }
						}
					}
					return CompleteUnitProduction( GSE_CALL, next );
				}
			} else {
				next.minerals -= cost;
				next.choice_id = PromoteWaiting( next, def->m_id );
				result.added_facility = def->m_id;
				if ( next.choice_id.empty() && def->m_id == "HEADQUARTERS" && IsStockpile( m_owner->GetPlayer(), "STOCKPILE_ENERGY" ) ) {
					next.choice_id = "STOCKPILE_ENERGY";
					next.minerals = 0;
				}
				if ( next.choice_id.empty() && m_owner->GetPlayer()->GetRole() == Player::PR_COMPUTER && m_faction->m_id == "UNIVERSITY" && def->m_id == "RECYCLING_TANKS" && ResolveUnitProduction( m_game, m_owner, "COLONY_POD" ) ) {
					next.choice_id = "COLONY_POD";
				}
			}
		}
	}
	// All validation and arithmetic complete before either state is changed.
	if ( def && !result.added_facility.empty() ) {
		m_facilities.emplace( def->m_id, def );
		if ( def->m_id == "HEADQUARTERS" ) { RelocateHeadquarters(); }
		if ( IsSecretProject( def->m_id ) ) {
			try {
				RedirectProject( def->m_id );
			}
			catch ( ... ) {
				m_facilities.erase( def->m_id );
				throw;
			}
		}
	}
	m_production = std::move( next );
	m_unit_production.reset();
	ProductionChanged();
	return result;
}

void Base::RestoreProduction( GSE_CALLABLE, const ProductionState& previous, const std::string& added_facility ) {
	m_game->CheckRW( GSE_CALL );
	if ( previous.governor_retool_turn < 0 || uint64_t( previous.governor_retool_turn ) > m_game->GetTurnId() || previous.last_hurry_turn < 0 || uint64_t( previous.last_hurry_turn ) > m_game->GetTurnId() || previous.minerals < 0 || previous.last_processed_turn < 0 || uint64_t( previous.last_processed_turn ) > m_game->GetTurnId() ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Invalid production restore state" );
	}
	const auto* def = previous.choice_id.empty() ? nullptr : ResolveProduction( m_game, m_owner, previous.choice_id );
	const auto* recipe = previous.choice_id.empty() ? nullptr : ResolveUnitProduction( m_game, m_owner, previous.choice_id );
	if ( !previous.choice_id.empty() && !def && !recipe && !IsStockpile( m_owner->GetPlayer(), previous.choice_id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unknown production restore choice" ); }
	if ( !added_facility.empty() ) {
		if ( !def || def->m_id != added_facility || !m_facilities.count( added_facility ) ) {
			GSE_ERROR( gse::EC.GAME_ERROR, "Production rollback facility does not match the previous project" );
		}
	} else if ( def && m_facilities.count( def->m_id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Restored production facility is already installed" ); }
	if ( previous == m_production && added_facility.empty() ) { return; }
	if ( !added_facility.empty() ) {
		if ( added_facility == "HEADQUARTERS" ) { RestoreHeadquarters( GSE_CALL ); }
		if ( IsSecretProject( added_facility ) ) { RestoreRedirectedProjects( GSE_CALL, added_facility ); }
		m_facilities.erase( added_facility );
	}
	m_production = previous;
	m_unit_production.reset();
	ProductionChanged();
}

Pop* const Base::AddPop( const Pop& pop ) {
	ASSERT( m_pops.find( pop.m_id ) == m_pops.end(), "pop already exists" );
	m_pops.insert_or_assign( pop.m_id, pop );
	m_game->GetBM()->RefreshBase( this );
	TriggerUpdate();
	return &m_pops.at( pop.m_id );
}

void Base::ClearWorkedTiles() {
	for ( auto& entry : m_pops ) {
		auto& pop = entry.second;
		auto* value = pop.CustomGet( "worked_tile" );
		if ( value && value->type == gse::VT_OBJECT && static_cast< gse::value::Object* >( value )->object_class == "Tile" ) {
			auto* tile = map::tile::Tile::Unwrap( value );
			auto* assignment = tile->CustomGet( "working_pop" );
			if ( assignment && assignment->type == gse::VT_OBJECT && static_cast< gse::value::Object* >( assignment )->wrapobj == &pop ) { tile->CustomUnset( "working_pop" ); }
		}
		pop.CustomUnset( "worked_tile" );
	}
	m_worked_tiles.clear();
}

void Base::RemovePop( const size_t pop_id ) {
	ASSERT( m_pops.find( pop_id ) != m_pops.end(), "pop id not found" );
	m_pops.erase( pop_id );
	m_game->GetBM()->RefreshBase( this );
	TriggerUpdate();
}

void Base::ChangePopType( GSE_CALLABLE, const size_t pop_id, const std::string& def_id ) {
	ASSERT( m_pops.find( pop_id ) != m_pops.end(), "pop id " + std::to_string( pop_id ) + " not found" );
	auto& pop = m_pops.at( pop_id );
	const auto& defs = m_game->GetBM()->GetBasePopDefs();
	const auto& it = defs.find( def_id );
	if ( it == defs.end() ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Unknown pop type: " + def_id );
	}
	if ( pop.m_def != it->second ) {
		pop.m_def = it->second;
		TriggerUpdate();
	}
}

const types::Buffer Base::Serialize( const Base* base ) {
	types::Buffer buf;
	buf.WriteInt( base->m_id );
	buf.WriteInt( base->m_owner->GetIndex() );
	buf.WriteString( base->m_faction->m_id );
	buf.WriteInt( base->m_tile->coord.x );
	buf.WriteInt( base->m_tile->coord.y );
	buf.WriteString( base->m_name );
	buf.WriteInt( base->m_facilities.size() );
	for ( const auto& it : base->m_facilities ) {
		buf.WriteString( it.first );
	}
	buf.WriteInt( base->m_pops.size() );
	for ( const auto& it : base->m_pops ) {
		buf.WriteInt( it.first );
		it.second.Serialize( buf );
	}
	buf.WriteInt( base->m_next_pop_id );
	base->m_production.Serialize( buf );
	buf.WriteString( "GLSMAC_BASE_WORK_V1" );
	auto* nutrients = const_cast< Base* >( base )->CustomGet( "accumulated_nutrients" );
	if ( nutrients && ( nutrients->type != gse::VT_INT || ( (gse::value::Int*)nutrients )->value < 0 ) ) { THROW( "invalid stored base nutrients" ); }
	buf.WriteBool( nutrients != nullptr );
	if ( nutrients ) { buf.WriteInt( ( (gse::value::Int*)nutrients )->value ); }
	std::map< size_t, map::tile::Tile* > work;
	std::unordered_set< map::tile::Tile* > tiles;
	for ( const auto& entry : base->m_pops ) {
		auto* value = const_cast< Pop& >( entry.second ).CustomGet( "worked_tile" );
		if ( !value ) { continue; }
		if ( value->type != gse::VT_OBJECT ) { THROW( "invalid population worked tile" ); }
		auto* object = (gse::value::Object*)value;
		if ( object->object_class != "Tile" || !object->wrapobj ) { THROW( "invalid population worked tile" ); }
		auto* tile = (map::tile::Tile*)object->wrapobj;
		auto* backlink = tile->CustomGet( "working_pop" );
		if ( !( entry.second.m_def->m_flags & PopDef::PF_TILE_WORKER ) || tile == base->m_tile || tile->base ||
			tile->coord.x >= base->m_game->GetMap()->GetWidth() || tile->coord.y >= base->m_game->GetMap()->GetHeight() ||
			base->m_game->GetMap()->GetTile( tile->coord.x, tile->coord.y ) != tile || !tiles.insert( tile ).second ||
			!backlink || backlink->type != gse::VT_OBJECT || ( (gse::value::Object*)backlink )->object_class != "Pop" ||
			( (gse::value::Object*)backlink )->wrapobj != &entry.second ) { THROW( "inconsistent population worker links" ); }
		work.emplace( entry.first, tile );
	}
	if ( tiles != base->m_worked_tiles ) { THROW( "inconsistent base worked tiles" ); }
	buf.WriteInt( work.size() );
	for ( const auto& entry : work ) {
		buf.WriteInt( entry.first ); buf.WriteInt( entry.second->coord.x ); buf.WriteInt( entry.second->coord.y );
	}
	if ( base->m_delivery_base ) {
		buf.WriteString( "delivery-base-v1" );
		buf.WriteInt( base->m_delivery_base );
	}
	if ( base->m_riot_until ) {
		buf.WriteString( "probe-riot-v1" );
		buf.WriteInt( base->m_riot_until );
	}
	if ( base->m_last_facility_sale ) {
		buf.WriteString( "facility-sale-v1" );
		buf.WriteInt( base->m_last_facility_sale );
	}
	if ( base->m_former_owner >= 0 ) {
		buf.WriteString( "conquest-v1" );
		buf.WriteInt( base->m_former_owner );
		buf.WriteInt( base->m_assimilation_until );
	}
	if ( base->m_governor.flags != Governor::initial_flags || base->m_governor.options != Governor::initial_options ) {
		buf.WriteString( "GLSMAC_GOVERNOR_V1" );
		buf.WriteInt( base->m_governor.flags );
		buf.WriteInt( base->m_governor.options );
	}
	if ( !base->m_production.waiting.empty() || base->m_production.last_hurry_turn || base->m_production.governor_retool_turn ) {
		buf.WriteString( "GLSMAC_BASE_QUEUE_V1" );
		buf.WriteInt( base->m_production.waiting.size() );
		for ( const auto& id : base->m_production.waiting ) { buf.WriteString( id ); }
		if ( base->m_production.last_hurry_turn || base->m_production.governor_retool_turn ) {
			buf.WriteString( "GLSMAC_BASE_PAYMENTS_V1" );
			buf.WriteInt( base->m_production.last_hurry_turn );
			buf.WriteInt( base->m_production.governor_retool_turn );
		}
	}
	return buf;
}

Base* Base::Deserialize( GSE_CALLABLE, types::Buffer& buf, Game* game, const bool attach ) {
	ASSERT( game, "game is null" );
	const auto id = buf.ReadInt();
	const auto owner = buf.ReadInt();
	if ( id <= 0 || owner < 0 || uint64_t( owner ) >= game->GetState()->m_slots->GetCount() ) { THROW( "invalid base identity or owner" ); }
	auto* slot = &game->GetState()->m_slots->GetSlot( owner );
	if ( slot->GetState() != game::backend::slot::Slot::SS_PLAYER ) { THROW( "invalid base owner slot" ); }
	const auto faction_id = buf.ReadString();
	auto* faction = game->GetFaction( faction_id );
	const auto pos_x = buf.ReadInt();
	const auto pos_y = buf.ReadInt();
	const auto get_tile = [ game ]( int64_t x, int64_t y ) {
		if ( x < 0 || y < 0 || uint64_t( x ) >= game->GetMap()->GetWidth() || uint64_t( y ) >= game->GetMap()->GetHeight() || x % 2 != y % 2 ) { THROW( "invalid base snapshot tile coordinate" ); }
		return game->GetMap()->GetTile( x, y );
	};
	auto* tile = get_tile( pos_x, pos_y );
	const auto name = buf.ReadString();
	facilities_t facilities = {};
	const auto facilities_count = buf.ReadInt();
	if ( facilities_count < 0 || uint64_t( facilities_count ) > ( buf.lenw - buf.lenr ) / 6 ) { THROW( "invalid base facility count" ); }
	if ( facilities_count > 0 ) {
		const auto& bm = game->GetBM();
		for ( size_t i = 0 ; i < facilities_count ; i++ ) {
			const auto facility_id = buf.ReadString();
			const auto* def = bm->GetFacilityDef( facility_id );
			if ( !def ) {
				THROW( "can't deserialize base - facility def not found: " + facility_id );
			}
			facilities.insert({ facility_id, def });
		}
	}
	pops_t pops = {};
	const auto pops_count = buf.ReadInt();
	if ( pops_count < 0 || uint64_t( pops_count ) > ( buf.lenw - buf.lenr ) / 6 ) { THROW( "invalid base population count" ); }
	for ( size_t i = 0 ; i < pops_count ; i++ ) {
		const auto pop_id = buf.ReadInt();
		Pop pop = {};
		pop.Deserialize( buf, game );
		if ( pop_id <= 0 || pop.m_id != uint64_t( pop_id ) || !pops.emplace( pop_id, pop ).second ) { THROW( "invalid duplicate population identity" ); }
	}
	const auto next_pop_id = buf.ReadInt();
	if ( next_pop_id <= 0 || ( !pops.empty() && uint64_t( next_pop_id ) <= pops.rbegin()->first ) ) { THROW( "invalid next population identity" ); }
	auto production = ProductionState::Deserialize( buf );
	if ( !production.choice_id.empty() ) {
		const auto* def = ResolveProduction( game, slot, production.choice_id );
		if ( ( !def && !ResolveUnitProduction( game, slot, production.choice_id ) && !IsStockpile( slot->GetPlayer(), production.choice_id ) ) || ( def && facilities.count( def->m_id ) ) ) { THROW( "invalid or installed base production choice" ); }
	}
	if ( buf.ReadString() != "GLSMAC_BASE_WORK_V1" ) { THROW( "unsupported base work snapshot" ); }
	const auto has_nutrients = buf.ReadBool();
	const auto nutrients = has_nutrients ? buf.ReadInt() : 0;
	if ( nutrients < 0 ) { THROW( "invalid stored base nutrients" ); }
	const auto work_count = buf.ReadInt();
	if ( work_count < 0 || uint64_t( work_count ) > pops.size() ) { THROW( "invalid base worker count" ); }
	std::vector< std::pair< size_t, map::tile::Tile* > > work;
	std::set< size_t > workers;
	for ( int64_t i = 0; i < work_count; ++i ) {
		const auto pop_id = buf.ReadInt();
		const auto x = buf.ReadInt(); const auto y = buf.ReadInt();
		auto it = pops.find( pop_id );
		if ( it == pops.end() || !( it->second.m_def->m_flags & PopDef::PF_TILE_WORKER ) || !workers.insert( pop_id ).second ) { THROW( "invalid base worker population reference" ); }
		work.emplace_back( pop_id, get_tile( x, y ) );
	}
	Governor governor;
	const auto read_tag = [ & ]() -> std::optional< std::string > {
		if ( buf.lenr == buf.lenw ) { return std::nullopt; }
		return buf.ReadString();
	};
	auto tag = read_tag();
	size_t delivery = 0;
	if ( tag == "delivery-base-v1" ) {
		const auto target = buf.ReadInt();
		if ( target <= 0 || target == id || uint64_t( target ) > SIZE_MAX ) { THROW( "Invalid delivery destination" ); }
		delivery = size_t( target );
		tag = read_tag();
	}
	int64_t riot_until = 0;
	if ( tag == "probe-riot-v1" ) {
		riot_until = buf.ReadInt();
		if ( riot_until <= 0 ) { THROW( "Invalid drone riot end turn" ); }
		tag = read_tag();
	}
	int64_t sale_turn = 0;
	if ( tag == "facility-sale-v1" ) {
		sale_turn = buf.ReadInt();
		if ( sale_turn <= 0 ) { THROW( "invalid saved facility sale turn" ); }
		tag = read_tag();
	}
	int64_t former_owner = -1, assimilation_until = 0;
	if ( tag == "conquest-v1" ) {
		former_owner = buf.ReadInt();
		assimilation_until = buf.ReadInt();
		if ( former_owner < 0 || uint64_t( former_owner ) >= game->GetState()->m_slots->GetCount() || assimilation_until <= 0 ) { THROW( "invalid saved conquest" ); }
		tag = read_tag();
	}
	if ( tag == "GLSMAC_GOVERNOR_V1" ) {
		governor.flags = buf.ReadInt();
		governor.options = buf.ReadInt();
		if ( !governor.IsValid() ) { THROW( "invalid saved governor settings" ); }
		tag = read_tag();
	}
	if ( tag ) {
		if ( tag != "GLSMAC_BASE_QUEUE_V1" ) { THROW( "unsupported production queue snapshot" ); }
		const auto count = buf.ReadInt();
		if ( count < 0 || count > 8 ) { THROW( "invalid waiting production count" ); }
		for ( int i = 0; i < count; ++i ) {
			const auto id = buf.ReadString();
			if ( !ResolveProduction( game, slot, id ) && !ResolveUnitProduction( game, slot, id ) && !IsStockpile( slot->GetPlayer(), id ) ) { THROW( "unknown waiting production choice" ); }
			production.waiting.push_back( id );
		}
	}
	if ( buf.lenr != buf.lenw ) {
		if ( buf.ReadString() != "GLSMAC_BASE_PAYMENTS_V1" ) { THROW( "trailing base snapshot data" ); }
		production.last_hurry_turn = buf.ReadInt();
		production.governor_retool_turn = buf.ReadInt();
		if ( production.last_hurry_turn < 0 || production.governor_retool_turn < 0 ) { THROW( "invalid base payment turn" ); }
	}
	if ( buf.lenr != buf.lenw ) { THROW( "trailing base snapshot data" ); }
	const auto previous_next_id = GetNextId();
	auto base = std::make_unique< Base >( game, id, slot, faction, tile, name, facilities, pops, next_pop_id, false );
	base->m_production = production;
	base->m_governor = governor;
	base->m_riot_until = riot_until;
	base->m_delivery_base = delivery;
	base->m_last_facility_sale = sale_turn;
	base->m_former_owner = former_owner;
	base->m_assimilation_until = assimilation_until;
	base->m_snapshot_work = std::move( work );
	try {
		if ( has_nutrients ) { base->CustomSet( "accumulated_nutrients", VALUE( gse::value::Int,, nutrients ) ); }
		if ( attach ) { AttachSnapshots( GSE_CALL, { base.get() } ); }
	} catch ( ... ) { SetNextId( previous_next_id ); throw; }
	return base.release();
}


void Base::AttachSnapshots( GSE_CALLABLE, const std::vector< Base* >& bases ) {
	std::unordered_set< map::tile::Tile* > centers, claims;
	for ( auto* base : bases ) {
		if ( base->m_tile->base || base->m_tile->CustomHas( "working_pop" ) || !centers.insert( base->m_tile ).second ) { THROW( "base snapshot center is occupied or duplicated" ); }
	}
	struct link_t { map::tile::Tile* tile; Pop* pop; gse::Value* wrapper; };
	std::vector< link_t > links;
	for ( auto* base : bases ) {
		for ( const auto& work : base->m_snapshot_work ) {
			auto* tile = work.second;
			if ( tile->base || centers.count( tile ) || tile->CustomHas( "working_pop" ) || !claims.insert( tile ).second ) { THROW( "base snapshot worker tile is occupied or duplicated" ); }
			auto* pop = &base->m_pops.at( work.first );
			pop->CustomSet( "worked_tile", tile->Wrap( GSE_CALL ) );
			base->m_worked_tiles.insert( tile );
			links.push_back( { tile, pop, pop->Wrap( GSE_CALL ) } );
		}
	}
	try {
		for ( const auto& link : links ) { link.tile->CustomSet( "working_pop", link.wrapper ); }
	} catch ( ... ) {
		for ( const auto& link : links ) { link.tile->CustomUnset( "working_pop" ); }
		throw;
	}
	for ( auto* base : bases ) { base->m_tile->base = base; base->m_snapshot_work.clear(); }
}

WRAPIMPL_SERIALIZE( Base )
	buf->WriteInt( obj->m_id );
}

WRAPIMPL_DESERIALIZE( Base )
	const auto id = buf->ReadInt();
	const auto& base = game->GetBM()->GetBase( id );
	ASSERT( base, "base id not found: " + std::to_string( id ) );
	return base->Wrap( GSE_CALL );
}

std::string Base::GetProductionCaption() const {
	auto* player = m_owner->GetPlayer();
	const auto& id = m_production.choice_id;
	const auto* choice = player->GetProductionChoice( id );
	if ( !choice ) { return {}; }
	std::string name;
	if ( choice->GetType() == production::Production::PT_UNIT ) {
		const auto* recipe = static_cast< const production::Unit* >( choice );
		const auto* design = player->GetWorkshop().FindChoice( id );
		const auto* def = m_game->GetUM()->GetUnitDef( recipe->unit_id );
		if ( design && design->slot >= 64 ) { name = design->name; }
		else if ( def ) { name = def->m_name; }
	}
	else if ( choice->GetType() == production::Production::PT_FACILITY ) {
		const auto* def = m_game->GetBM()->GetFacilityDef( static_cast< const production::Facility* >( choice )->GetFacilityId() );
		if ( def ) { name = def->m_name; }
	}
	else if ( id == "STOCKPILE_ENERGY" ) { name = "Stockpile Energy"; }
	return name.empty() ? name : ( ( m_governor.flags & 128 ) ? "(Gov: " : "(" ) + name + ")";
}

WRAPIMPL_DYNAMIC_GETTERS( Base )
	WRAPIMPL_GET_CUSTOM( "id", Int, m_id )
	WRAPIMPL_GET_CUSTOM( "name", String, m_name )
	WRAPIMPL_GET_CUSTOM( "last_facility_sale", Int, m_last_facility_sale )
	WRAPIMPL_LINK( "get_owner", m_owner )
	WRAPIMPL_LINK( "get_tile", m_tile )
	WRAPIMPL_CUSTOM_SETTERS{ "change_facility", NATIVE_CALL( handle = m_rename_handle ){ N_EXPECT_ARGS( 6 );
	N_GETVALUE( caller, 0, Int );
	N_GETVALUE( turn, 1, Int );
	N_GETVALUE( id, 2, String );
	N_GETVALUE( install, 3, Bool );
	N_GETVALUE( editor, 4, Bool );
	N_GETVALUE( sale_turn, 5, Int );
	if ( !*handle ) { GSE_ERROR( gse::EC.GAME_ERROR, "Facility base is stale" ); }
	( *handle )->ChangeFacility( GSE_CALL, caller, turn, id, install, editor, sale_turn );
	return VALUE( gse::value::Undefined );
	} )
	}
	,
		{ "get_governor", NATIVE_CALL( handle = m_rename_handle ){ N_EXPECT_ARGS( 0 );
	if ( !*handle ) { GSE_ERROR( gse::EC.GAME_ERROR, "Governor base is stale" ); }
	const auto& state = ( *handle )->m_governor;
	return VALUEEXT( gse::value::Object, GSE_CALL, { { "flags", VALUE( gse::value::Int, , state.flags ) }, { "options", VALUE( gse::value::Int, , state.options ) } } );
	} )
	}
	,
		{ "set_governor", NATIVE_CALL( handle = m_rename_handle ){ N_EXPECT_ARGS( 4 );
	N_GETVALUE( caller, 0, Int );
	N_GETVALUE( turn, 1, Int );
	N_GETVALUE( flags, 2, Int );
	N_GETVALUE( options, 3, Int );
	if ( !*handle ) { GSE_ERROR( gse::EC.GAME_ERROR, "Governor base is stale" ); }
	( *handle )->SetGovernor( GSE_CALL, caller, turn, { flags, options } );
	return VALUE( gse::value::Undefined );
	} )
	}
	,
		{ "validate_rename", NATIVE_CALL( handle = m_rename_handle ){ N_EXPECT_ARGS( 4 );
	N_GETVALUE( caller, 0, Int );
	N_GETVALUE( turn, 1, Int );
	N_GETVALUE( previous, 2, String );
	N_GETVALUE( name, 3, String );
	auto* identity = *handle;
	if ( !identity ) { return VALUE( gse::value::String, , "Base rename identity is stale" ); }
	auto* game = identity->m_game;
	if ( !game->IsRunning() || !game->GetBM() || game->GetBM()->GetBase( identity->m_id ) != identity ) { return VALUE( gse::value::String, , "Base rename identity is stale" ); }
	const auto error = identity->ValidateRename( GSE_CALL, caller, turn, previous, name );
	return error.empty() ? (gse::Value*)VALUE( gse::value::Undefined ) : VALUE( gse::value::String, , error );
	} )
	},
	{
		"rename", NATIVE_CALL( handle = m_rename_handle ) {
			N_EXPECT_ARGS( 4 ); N_GETVALUE( caller, 0, Int ); N_GETVALUE( turn, 1, Int ); N_GETVALUE( previous, 2, String ); N_GETVALUE( name, 3, String );
			auto* identity = *handle;
			if ( !identity ) { GSE_ERROR( gse::EC.GAME_ERROR, "Base rename identity is stale" ); }
			auto* game = identity->m_game;
			if ( !game->IsRunning() || !game->GetBM() || game->GetBM()->GetBase( identity->m_id ) != identity ) { GSE_ERROR( gse::EC.GAME_ERROR, "Base rename identity is stale" ); }
			return VALUE( gse::value::Int,, identity->Rename( GSE_CALL, caller, turn, previous, name ) );
		} )
	},
	{
		"rollback_rename", NATIVE_CALL( handle = m_rename_handle ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( receipt, 0, Int );
			auto* identity = *handle;
			if ( !identity ) { GSE_ERROR( gse::EC.GAME_ERROR, "Base rename identity is stale" ); }
			auto* game = identity->m_game;
			if ( !game->IsRunning() || !game->GetBM() || game->GetBM()->GetBase( identity->m_id ) != identity ) { GSE_ERROR( gse::EC.GAME_ERROR, "Base rename identity is stale" ); }
			identity->RollbackRename( GSE_CALL, receipt ); return VALUE( gse::value::Undefined );
		} )
	},
	{
		"validate_citizen_reconciliation", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( caller, 0, Int ); N_GETVALUE( turn, 1, Int );
			const auto error = ValidateCitizenReconciliation( GSE_CALL, caller, turn );
			return error.empty() ? (gse::Value*)VALUE( gse::value::Undefined ) : VALUE( gse::value::String,, error );
		} )
	},
	{
		"reconcile_citizens", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( caller, 0, Int ); N_GETVALUE( turn, 1, Int );
			return VALUE( gse::value::Int,, ReconcileCitizens( GSE_CALL, caller, turn ) );
		} )
	},
	{
		"rollback_citizen_reconciliation", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( receipt, 0, Int );
			RollbackCitizenReconciliation( GSE_CALL, receipt ); return VALUE( gse::value::Undefined );
		} )
	},
	{
		"get_nutrient_factor", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			const auto* state = m_game->GetState();
			const auto* player = m_owner->GetPlayer();
			if ( !state || !player ) { return VALUE( gse::value::Undefined ); }
			const auto role = player->GetRole();
			if ( role == Player::PR_COMPUTER ) {
				const auto factor = ai::DifficultyFactor( player->GetDifficultyLevel(), state->m_settings.global.rules.GetNutrientCostFactor() );
				return VALUE( gse::value::Int, , factor );
			}
			if ( role != Player::PR_SINGLE && role != Player::PR_HOST && role != Player::PR_PLAYER ) { return VALUE( gse::value::Undefined ); }
			const auto& map = state->m_settings.global.map;
			if ( !settings::MapSettings::IsKnownSizeKind( map.GetRuleSizeKind() ) ) { return VALUE( gse::value::Undefined ); }
			return VALUE( gse::value::Int, , HumanNutrientFactor( map.GetRuleSizeKind(), int( state->m_settings.global.rules.GetNutrientCostFactor() ), player->GetCurrentSocialRatings()[ social::Growth ] ) );
			} )
			}
			,
				{ "get_production_queue", NATIVE_CALL( handle = m_rename_handle ){ N_EXPECT_ARGS( 0 );
			if ( !*handle ) { GSE_ERROR( gse::EC.GAME_ERROR, "Production queue base is stale" ); }
			return WrapQueue( GSE_CALL, ( *handle )->m_production.waiting );
			} )
			}
			,
				{ "set_production_queue", NATIVE_CALL( handle = m_rename_handle ){ N_EXPECT_ARGS( 4 );
			N_GETVALUE( caller, 0, Int );
			N_GETVALUE( turn, 1, Int );
			N_GETVALUE( before, 2, Array );
			N_GETVALUE( next, 3, Array );
			auto* base = *handle;
			if ( !base ) { GSE_ERROR( gse::EC.GAME_ERROR, "Production queue base is stale" ); }
			auto* game = base->m_game;
			game->CheckRW( GSE_CALL );
			if ( !game->IsRunning() || !game->GetBM() || game->GetBM()->GetBase( base->m_id ) != base || caller < 0 || base->m_owner->GetIndex() != uint64_t( caller ) || base->m_owner->GetPlayer()->IsTurnCompleted() || turn <= 0 || uint64_t( turn ) != game->GetTurnId() || base->m_production.waiting != ReadQueue( GSE_CALL, before ) ) {
				GSE_ERROR( gse::EC.GAME_ERROR, "Production queue changed or owner is unavailable" );
			}
			auto queue = ReadQueue( GSE_CALL, next );
			for ( const auto& id : queue ) {
				if ( !ResolveUnitProduction( game, base->m_owner, id ) && !ResolveProduction( game, base->m_owner, id ) && !IsStockpile( base->m_owner->GetPlayer(), id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unknown waiting project" ); }
			}
			base->m_production.waiting = std::move( queue );
			base->ProductionChanged();
			return VALUE( gse::value::Undefined );
			} )
			}
			,
				{ "workshop_hurry_quote", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
			const auto* player = m_owner->GetPlayer();
			const auto* recipe = ResolveUnitProduction( m_game, m_owner, m_production.choice_id );
			const auto* facility = ResolveProduction( m_game, m_owner, m_production.choice_id );
			if ( !recipe && !facility ) { return VALUE( gse::value::Null ); }
			try {
				const auto total = recipe ? recipe->GetMineralCost( m_game, player, m_facilities.contains( "SKUNKWORKS" ) ) : facility->GetMineralCost( m_game, player );
				const auto missing = total - m_production.minerals;
				if ( missing <= 0 ) { return VALUE( gse::value::Null ); }
				const auto kind = recipe ? HurryKind::Unit : IsSecretProject( facility->m_id ) ? HurryKind::Project
																							   : HurryKind::Facility;
				const auto row = std::max< int64_t >( 1, DeclaredMineralCost( m_game, player, 10, 1 ) );
				return VALUEEXT( gse::value::Object, GSE_CALL, {
																   { "project", VALUE( gse::value::String, , m_production.choice_id ) },
																   { "minerals", VALUE( gse::value::Int, , missing ) },
																   { "cost", VALUE( gse::value::Int, , HurryPrice( kind, total, m_production.minerals, row ) ) },
																   { "credits", VALUE( gse::value::Int, , player->GetEnergyCredits() ) },
																   { "paid", VALUE( gse::value::Bool, , m_production.last_hurry_turn == int64_t( m_game->GetTurnId() ) ) },
															   } );
			}
			catch ( const std::exception& error ) {
				GSE_ERROR( gse::EC.GAME_ERROR, error.what() );
			}
			} )
			}
			,
				{ "hurry_minerals", NATIVE_CALL( this ){ N_EXPECT_ARGS( 3 );
			N_GETVALUE( payment, 0, Int );
			N_GETVALUE( price, 1, Int );
			N_GETVALUE( missing, 2, Int );
			try {
				return VALUE( gse::value::Int, , HurryMinerals( payment, price, missing ) );
			}
			catch ( const std::exception& error ) {
				GSE_ERROR( gse::EC.INVALID_CALL, error.what() );
			}
			} )
			}
			,
				{ "get_production_caption", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
			return VALUE( gse::value::String, , GetProductionCaption() );
			})
			}
			,
				{ "get_production_choices", NATIVE_CALL( this ){ N_EXPECT_ARGS( 1 );
			N_GETVALUE( current, 0, Bool );
			try {
				return m_owner->GetPlayer()->GetProductionChoices( GSE_CALL, this, current );
			}
			catch ( const std::overflow_error& error ) {
				GSE_ERROR( gse::EC.GAME_ERROR, error.what() );
			}
			} )
			}
			,
				{ "get_production", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
			return WrapProduction( GSE_CALL, m_production );
			} )
	},
	{
		"get_production_switch_loss", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( choice, 0, String );
			try { return VALUE( gse::value::Int,, GetProductionSwitchLoss( GSE_CALL, choice ) ); }
			catch ( const std::overflow_error& error ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
		} )
		}
		,
			{ "select_production", NATIVE_CALL( this ){ N_EXPECT_ARGS_MIN_MAX( 1, 2 );
		N_GETVALUE( choice, 0, String );
		bool governed = false;
		if ( arguments.size() == 2 ) {
			N_GETVALUE( governor, 1, Bool );
			governed = governor;
		}
		try {
			return WrapProduction( GSE_CALL, SelectProduction( GSE_CALL, choice, governed ) );
		}
			catch ( const std::overflow_error& error ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
		} )
	},
	{
		"process_production", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( turn, 0, Int ); N_GETVALUE( minerals, 1, Int );
			ProductionResult result;
			try { result = ProcessProduction( GSE_CALL, turn, minerals ); }
			catch ( const std::overflow_error& error ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
			auto* object = VALUEEXT( gse::value::Object, GSE_CALL, {
				{ "previous", WrapProduction( GSE_CALL, result.previous ) },
				{ "added_facility", VALUE( gse::value::String,, result.added_facility ) },
			} );
			if ( result.unit_id ) {
				object->Set( "unit_id", VALUE( gse::value::Int, , result.unit_id ), GSE_CALL );
				object->Set( "first_prototype", VALUE( gse::value::Bool, , result.first_prototype ), GSE_CALL );
			}
			if ( result.unit_receipt ) { object->Set( "unit_receipt", VALUE( gse::value::Int,, result.unit_receipt ), GSE_CALL ); }
			return object;
		} )
	},
	{
		"rollback_unit_production", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( receipt, 0, Int );
			RollbackUnitProduction( GSE_CALL, receipt );
			return VALUE( gse::value::Undefined );
		} )
	},
	{
		"restore_production", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( data, 0, Object ); N_GETVALUE( added, 1, String );
			N_GETPROP( choice, data, "choice_id", String );
			N_GETPROP( minerals, data, "minerals", Int );
			N_GETPROP( turn, data, "last_processed_turn", Int );
			N_GETPROP_OPT( gse::value::array_elements_t, queue, data, "waiting", Array, {} );
			N_GETPROP_OPT( int64_t, hurry, data, "last_hurry_turn", Int, 0 );
			N_GETPROP_OPT( int64_t, retool, data, "governor_retool_turn", Int, 0 );
			try {
				RestoreProduction( GSE_CALL, { choice, minerals, turn, ReadQueue( GSE_CALL, queue ), hurry, retool }, added );
			}
			catch ( const std::overflow_error& error ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
			return VALUE( gse::value::Undefined );
		} )
	},
	{
		"create_pop",
		NATIVE_CALL( this ) {

			m_game->CheckRW( GSE_CALL );

			N_EXPECT_ARGS( 1 );
			N_GETVALUE( data, 0, Object );
			N_GETPROP( def_id, data, "type", String );
			N_GETPROP_UNWRAP_OPT( worked_tile, data, "worked_tile", map::tile::Tile );
			auto* def = GetPopDef( GSE_CALL, def_id );
			const auto max_variants = (m_faction->m_flags & faction::Faction::FF_PROGENITOR)
				? 1 // aliens have 1 gender
				: 2; // humans have 2
			ASSERT( max_variants > 0, "no variants found for pop type: " + def_id );

			auto* const pop = AddPop( Pop( this, m_next_pop_id++, def, m_game->GetRandom()->GetUInt(0, max_variants - 1), worked_tile ) );

			return pop->Wrap( GSE_CALL );
		} )
	},
	{
		"destroy_pop",
		NATIVE_CALL( this ) {

			m_game->CheckRW( GSE_CALL );

			N_EXPECT_ARGS( 1 );
			N_GETVALUE_UNWRAP( pop, 0, Pop );

			const auto it = m_pops.find( pop->m_id );
			if ( it == m_pops.end() || &it->second != pop ) {
				GSE_ERROR( gse::EC.GAME_ERROR, "Base does not have pop " + std::to_string( pop->m_id ) );
			}

			RemovePop( pop->m_id );

			return VALUE( gse::value::Undefined );
		} )
	},
	{
		"add_worked_tile",
		NATIVE_CALL( this ) {

			m_game->CheckRW( GSE_CALL );

			N_EXPECT_ARGS( 1 );
			N_GETVALUE_UNWRAP( tile, 0, map::tile::Tile );

			if ( m_worked_tiles.find( tile ) != m_worked_tiles.end() ) {
				GSE_ERROR( gse::EC.GAME_ERROR, "This tile is already worked" );
			}
			m_worked_tiles.insert( tile );

			TriggerUpdate();

			return VALUE( gse::value::Undefined );
		} )
	},
	{
		"remove_worked_tile",
		NATIVE_CALL( this ) {

			m_game->CheckRW( GSE_CALL );

			N_EXPECT_ARGS( 1 );
			N_GETVALUE_UNWRAP( tile, 0, map::tile::Tile );

			if ( m_worked_tiles.find( tile ) == m_worked_tiles.end() ) {
				GSE_ERROR( gse::EC.GAME_ERROR, "This tile is not worked" );
			}
			m_worked_tiles.erase( tile );

			TriggerUpdate();

			return VALUE( gse::value::Undefined );
		} )
	},
	{
		"is_tile_worked",
		NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 1 );
			N_GETVALUE_UNWRAP( tile, 0, map::tile::Tile );
			return VALUE( gse::value::Bool,, m_worked_tiles.find( tile ) != m_worked_tiles.end() );
		} )
	},
	{
		"get_pops",
		NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );

			gse::value::array_elements_t elements = {};

			for ( auto& it : m_pops ) {
				elements.push_back( it.second.Wrap( GSE_CALL ) );
			}

			return VALUE( gse::value::Array,, elements );
		} ),
		}
		,
			{ "get_facilities",
			  NATIVE_CALL( this ){
				  N_EXPECT_ARGS_MIN_MAX( 0, 1 );
		bool detailed = false;
		if ( arguments.size() == 1 ) {
			N_GETVALUE( requested, 0, Bool );
			detailed = requested;
		}

			gse::value::object_properties_t result = {};

			for ( auto& it : m_facilities ) {
				int64_t cost;
				try { cost = it.second->GetMineralCost( m_game, m_owner->GetPlayer() ); }
				catch ( const std::overflow_error& error ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
				gse::value::object_properties_t fields = {
					{ "name", VALUE( gse::value::String, , it.second->m_name ) },
					{ "description", VALUE( gse::value::String, , it.second->m_description ) },
					{ "cost", VALUE( gse::value::Int, , cost ) },
				};
				if ( detailed ) {
					fields[ "project" ] = VALUE( gse::value::Bool, , IsSecretProject( it.first ) );
					fields[ "refund" ] = VALUE( gse::value::Int, , it.second->m_cost_rows > 0 ? 5 * it.second->m_cost_rows : cost / 2 );
					fields[ "maintenance" ] = VALUE( gse::value::Int, , it.second->GrantedTo( m_owner->GetPlayer() ) ? 0 : it.second->m_maintenance );
				}
				result[ it.first ] = VALUEEXT( gse::value::Object, GSE_CALL, fields );
			}

			return VALUEEXT( gse::value::Object, GSE_CALL, result );
		} ),
		}
		,
			{ "get_assimilation", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
		return VALUEEXT( gse::value::Object, GSE_CALL, {
														   { "former_owner", VALUE( gse::value::Int, , m_former_owner ) },
														   { "turns", VALUE( gse::value::Int, , std::max< int64_t >( 0, m_assimilation_until - int64_t( m_game->GetTurnId() ) ) ) },
													   } );
		} )
		}
		,
			{ "has_facility",
			  NATIVE_CALL( this ){
				  N_EXPECT_ARGS( 1 );

		N_GETVALUE( id, 0, String );

		return VALUE( gse::value::Bool, , m_facilities.find( id ) != m_facilities.end() );
		} ),
	},
	{
		"get_size",
		NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			return VALUE( gse::value::Int,, m_pops.size() );
		} ),
		}
		,
			{ "has_nearby_resource_improvement", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
		using namespace map::tile;
		constexpr auto improvements = TERRAFORMING_FARM | TERRAFORMING_FOREST | TERRAFORMING_SOIL_ENRICHER | TERRAFORMING_MINE | TERRAFORMING_SOLAR | TERRAFORMING_BOREHOLE | TERRAFORMING_CONDENSER | TERRAFORMING_MIRROR;
		// A cheap prefilter. The scripted vacancy survey owns the exact city
		// radius, yield ranking and job choice when there is improved land nearby.
		for ( const auto* neighbor : m_tile->neighbours ) {
			for ( auto* tile : neighbor->neighbours ) {
				if ( ( tile->terraforming & improvements ) && !tile->base && !tile->CustomHas( "working_pop" ) ) {
					return VALUE( gse::value::Bool, , true );
				}
			}
		}
		return VALUE( gse::value::Bool, , false );
		} ),
		}
		,
			{ "get_workable_tiles",
			  NATIVE_CALL( this ){
				  N_EXPECT_ARGS( 0 );
		return GetWorkableTiles( GSE_CALL );
		} ),
	},
	{
		"get_worked_tiles",
		NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			return GetWorkedTiles( GSE_CALL );
		} ),
	},
	{
		"get_unworked_tiles",
		NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			return GetUnworkedTiles( GSE_CALL );
		} ),
	},
	{
		"get_intake",
		NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			return GetIntake( GSE_CALL );
		} ),
		}
		,
			{ "delivery_base", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
		return VALUE( gse::value::Int, , m_delivery_base );
		} )
		}
		,
			{ "set_delivery_base", NATIVE_CALL( this ){ N_EXPECT_ARGS( 2 );
		N_GETVALUE( previous, 0, Int );
		N_GETVALUE( next, 1, Int );
		m_game->CheckRW( GSE_CALL );
		CheckCustomMutation( GSE_CALL );
		if ( previous < 0 || uint64_t( previous ) != m_delivery_base || next < 0 || uint64_t( next ) > SIZE_MAX || uint64_t( next ) == m_id ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Stale delivery route" );
		}
		m_delivery_base = size_t( next );
		return VALUE( gse::value::Undefined );
		} )
		}
		,
			{ "in_drone_riots", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
		return VALUE( gse::value::Bool, , m_riot_until > 0 && int64_t( m_game->GetTurnId() ) <= m_riot_until );
		} )
		}
		,
			{ "get_unit_support", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
		return GetUnitSupport( GSE_CALL );
		} )
		}
		,
			{ "get_consumption",
			  NATIVE_CALL( this ){
				  N_EXPECT_ARGS( 0 );
		return GetConsumption( GSE_CALL );
		} ),
	},
WRAPIMPL_DYNAMIC_SETTERS( Base )
WRAPIMPL_DYNAMIC_ON_SET( Base )
WRAPIMPL_DYNAMIC_END()

UNWRAPIMPL_PTR( Base )

void Base::GetReachableObjects( std::unordered_set< gc::Object* >& reachable_objects ) {
	gse::Wrappable::GetReachableObjects( reachable_objects );

	GC_DEBUG_BEGIN( "pops" );
	for ( auto& it : m_pops ) {
		it.second.GetReachableObjects( reachable_objects );
	}
	if ( m_unit_production ) {
		GC_REACHABLE( m_unit_production->identity );
		if ( !m_unit_production->citizen.empty() ) { m_unit_production->citizen.mapped().GetReachableObjects( reachable_objects ); }
	}
	GC_DEBUG_END();
}

const PopDef* const Base::GetPopDef( GSE_CALLABLE, const std::string& id ) const {
	auto* def = m_game->GetBM()->GetPopDef( id );
	if ( !def ) {
		GSE_ERROR( gse::EC.INVALID_DEFINITION, "Unknown pop type: " + id );
	}
	return def;
}

gse::value::Array* const Base::GetWorkableTiles( GSE_CALLABLE ) {
	auto* const result = m_game->GetBM()->Trigger( GSE_CALL, "get_base_workable_tiles", ARGS_F( this ) {
		{
			"base",
			Wrap( GSE_CALL )
		},
	}; } );
	ASSERT( result, "GetWorkableTiles result is null" );
	if ( result->type != gse::VT_ARRAY ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "get_base_workable_tiles must return array, got: " + result->ToString() );
	}
	for ( const auto& v : ((gse::value::Array*)result)->value ) {
		if ( v->type != gse::VT_OBJECT || ((gse::value::Object*)v)->object_class != "Tile" ) {
			GSE_ERROR( gse::EC.GAME_ERROR, "get_base_workable_tiles elements must be objects of type Tile, got: " + v->ToString() );
		}
	}
	return (gse::value::Array*)result;
}

gse::value::Array* const Base::GetWorkedTiles( GSE_CALLABLE ) {
	gse::value::array_elements_t result = {};
	for ( const auto& tile : m_worked_tiles ) {
		result.push_back( tile->Wrap( GSE_CALL ) );
	}
	return VALUE( gse::value::Array,, result );
}

gse::value::Array* const Base::GetUnworkedTiles( GSE_CALLABLE ) {
	gse::value::array_elements_t result = {};
	const auto* workable_tiles_v = GetWorkableTiles( GSE_CALL );
	for ( const auto& v : workable_tiles_v->value ) {
		ASSERT( v->type == gse::VT_OBJECT && ((gse::value::Object*)v)->object_class == "Tile", "invalid tile object" );
		auto* tile = (map::tile::Tile*)((gse::value::Object*)v)->wrapobj;
		if ( m_worked_tiles.find( tile ) == m_worked_tiles.end() ) {
			result.push_back( v );
		}
	}
	return VALUE( gse::value::Array,, result );
}

gse::value::Object* const Base::GetIntake( GSE_CALLABLE ) {
	return GetResourcesFromCallback( GSE_CALL, m_game->GetBM(), m_game->GetRM(), "get_base_intake", ARGS_F( this ) {
		{
			"base",
			Wrap( GSE_CALL )
		},
		{
			"player",
			m_owner->Wrap( GSE_CALL )
		},
	}; } );
}

gse::value::Object* const Base::GetConsumption( GSE_CALLABLE ) {
	return GetResourcesFromCallback( GSE_CALL, m_game->GetBM(), m_game->GetRM(), "get_base_consumption", ARGS_F( this ) {
		{
			"base",
			Wrap( GSE_CALL )
		},
		{
			"player",
			m_owner->Wrap( GSE_CALL )
		},
	}; } );
}

void Base::TriggerUpdate() {
	m_game->GetBM()->AddUpdateTrigger( this );
}

}
}
}
