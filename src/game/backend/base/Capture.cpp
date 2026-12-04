#include "Base.h"

#include "BaseManager.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Geometry.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"

#include <algorithm>
#include <limits>

namespace game::backend::base {
namespace {
using Tile = map::tile::Tile;

// The trace locates the restart stack but does not establish a placement
// algorithm. Choose a free land tile furthest from the nearest occupied city.
Tile* RestartSite( Game& game ) {
	auto* map = game.GetMap();
	Tile* selected = nullptr;
	size_t best = 0;
	for ( size_t y = 0; y < map->GetHeight(); ++y ) {
		for ( size_t x = y % 2; x < map->GetWidth(); x += 2 ) {
			auto* tile = map->GetTile( x, y );
			if ( tile->is_water_tile || tile->base || !tile->units.empty() || tile->IsLocked() ) { continue; }
			size_t nearest = std::numeric_limits<size_t>::max();
			for ( const auto& [ id, city ] : game.GetBM()->GetBases() ) {
				const auto& center = city->GetTile()->coord;
				nearest = std::min( nearest, map::tile::GetTileDistance( x, y, center.x, center.y, map->GetWidth() ) );
			}
			if ( !selected || nearest > best ) { selected = tile; best = nearest; }
		}
	}
	return selected;
}
}

bool Base::TryConquest( GSE_CALLABLE, unit::Unit& actor, const bool allow_approach ) {
	auto& game = *m_game;
	auto* tile = GetTile();
	const auto* slot = actor.m_owner;
	const auto& scenario = game.GetVictoryScenario();
	const bool objective = scenario.target_bases.contains( m_id ) && scenario.owner == int64_t( slot->GetIndex() ) && scenario.enemy == int64_t( m_owner->GetIndex() );
	if ( m_pops.empty() || ( m_pops.size() == 1 && !objective ) || tile->IsLocked() || m_owner == slot || slot->GetIndex() >= 7 || m_owner->GetIndex() >= 7 ||
		actor.m_health <= 0 || actor.m_animation_id || actor.GetTile()->IsLocked() || actor.m_def->GetMovementType() != unit::MT_LAND ||
		( actor.m_def->m_id != "ScoutPatrol" && actor.m_def->GetCombat().offense <= 0 ) ) { return false; }
	if ( actor.GetTile()->is_water_tile && !tile->is_water_tile && !actor.m_def->abilities.Has(3) ) { return false; }
	if ( actor.GetTile() != tile && ( !allow_approach || !actor.HasMovesLeft() || !actor.GetTile()->IsAdjactentTo( tile ) ) ) { return false; }
	if ( !game.GetDiplomacy().Query( slot->GetIndex(), m_owner->GetIndex(), diplomacy::State::VENDETTA ) ||
		std::ranges::any_of( tile->units, [slot]( const auto& occupant ){ return occupant.second->m_owner != slot; } ) ) { return false; }
	const auto* defeated = m_owner;
	const auto award = scenario.awards.find( m_id );
	const auto credits = objective && award != scenario.awards.end() && m_former_owner < 0 ? award->second : 0;
	game.WithRW( [&]{ Capture( GSE_CALL, actor ); } );
	if ( defeated == m_owner ) { return false; }
	if ( objective && game.HasNamedHandlers( "scenario_capture" ) ) {
		const auto victor = m_owner->GetIndex(), loser = defeated->GetIndex();
		const bool eradicated = defeated->HasPlayerFlag( slot::PF_ELIMINATED );
		game.GetState()->TriggerObject( &game, "scenario_capture", ARGS_F( this, victor, loser, credits, eradicated ) {
			{ "base", Wrap( GSE_CALL ) }, { "victor", VALUE( gse::value::Int,, victor ) }, { "defeated", VALUE( gse::value::Int,, loser ) },
			{ "credits", VALUE( gse::value::Int,, credits ) }, { "eradicated", VALUE( gse::value::Bool,, eradicated ) },
		}; } );
	} else if ( game.HasNamedHandlers( "faction_eradicated" ) &&
		std::ranges::none_of( game.GetBM()->GetBases(), [defeated]( const auto& entry ){ return entry.second->m_owner == defeated; } ) ) {
		const auto victor = m_owner->GetIndex(), loser = defeated->GetIndex();
		const auto restart = !defeated->HasPlayerFlag( slot::PF_ELIMINATED );
		game.GetState()->TriggerObject( &game, "faction_eradicated", ARGS_F( victor, loser, restart ) {
			{ "victor", VALUE( gse::value::Int,, victor ) }, { "defeated", VALUE( gse::value::Int,, loser ) },
			{ "restart", VALUE( gse::value::Bool,, restart ) },
		}; } );
	}
	return true;
}

bool Base::TryRivalConquest( GSE_CALLABLE, Game& game, unit::Unit& actor ) {
	// Resolve an exposed base during the invader's orders. Capture spends its
	// movement, and a faction losing its last base can miss its upcoming turn.
	for ( const auto& [ id, city ] : game.GetBM()->GetBases() ) {
		if ( city->TryConquest( GSE_CALL, actor, true ) ) { return true; }
	}
	return false;
}

void Base::Capture( GSE_CALLABLE, unit::Unit& invader ) {
	auto* prior = m_owner;
	auto* conqueror = invader.m_owner;
	auto* um = m_game->GetUM();
	auto* bm = m_game->GetBM();
	Base* remaining = nullptr;
	for ( const auto& [ id, city ] : bm->GetBases() ) {
		if ( city != this && city->m_owner == prior && ( !remaining || city->m_pops.size() > remaining->m_pops.size() ) ) { remaining = city; }
	}
	const auto& scenario = m_game->GetVictoryScenario();
	const bool target = scenario.target_bases.contains( m_id ) && scenario.owner == int64_t( conqueror->GetIndex() ) && scenario.enemy == int64_t( prior->GetIndex() );
	const bool restart = !remaining && !target && !m_game->GetState()->m_settings.global.rules.DoOrDie();
	std::vector<unit::StaticDef*> replacements;
	Tile* site = nullptr;
	if ( restart ) {
		site = RestartSite( *m_game );
		for ( const auto* id : { "ColonyPod", "ColonyPod", "Formers", "ScoutPatrol" } ) {
			auto* def = um->GetUnitDef( id );
			if ( !site || !def || def->m_type != unit::DT_STATIC ) { return; }
			replacements.push_back( static_cast<unit::StaticDef*>( def ) );
		}
	}

	if ( invader.GetTile() != m_tile ) { invader.SetTile( GSE_CALL, m_tile ); um->RecreateView( &invader ); }
	// The undefended hostile base is occupied before ownership, spoils and
	// eradication are resolved. Keep the two factions' encounter history at
	// this boundary. The last-base resolution below clears their commlinks.
	auto& relations = m_game->GetDiplomacy();
	constexpr uint32_t hostile_encounter = 0x80008100u;
	relations.SetFlags( conqueror->GetIndex(), prior->GetIndex(), hostile_encounter, true );
	relations.SetFlags( prior->GetIndex(), conqueror->GetIndex(), hostile_encounter, true );
	if ( m_game->HasNamedHandlers( "base_capture_entry" ) ) {
		m_game->GetState()->TriggerObject( m_game, "base_capture_entry", ARGS_F( this, &invader ) {
			{ "base", Wrap( GSE_CALL ) }, { "unit", invader.Wrap( GSE_CALL ) },
		}; } );
	}

	const auto turn = m_game->GetTurnId();
	auto* victor = conqueror->GetPlayer();
	// The observed net payment at the last-base transfer is twenty credits.
	const auto award = scenario.awards.find( m_id );
	const auto credits = target ? ( award != scenario.awards.end() && m_former_owner < 0 ? award->second : 0 ) : ( remaining ? 0 : 20 );
	if ( m_game->GetState()->m_settings.global.rules.Enabled(rules::CustomRule::SpoilsOfWar) ) {
		auto& techs = m_game->GetTechnologyTable();
		for ( int id = 0; id < technology::Table::COUNT; ++id ) {
			if ( techs.HasTech(id, prior->GetIndex()+1) && !techs.HasTech(id, conqueror->GetIndex()+1) ) {
				auto row = techs.Get(id); row.owners |= uint8_t(2u << conqueror->GetIndex()); techs.Set(id,row); break;
			}
		}
	}
	if ( credits ) { victor->ChangeEnergy( GSE_CALL, credits, victor->GetEnergyCredits(), turn ); }
	if ( target ) {
		// In the Conquer route entry heals the Rover and keeps the remaining
		// movement from the ordinary step. The captured population survives.
		invader.m_health = 1.0f;
		um->RefreshUnit( GSE_CALL, &invader );
	} else {
		invader.m_movement = 0;
		const auto& last = *m_pops.rbegin();
		if ( auto* worked = m_pops.at( last.first ).CustomGet( "worked_tile" ) ) {
			auto* tile = Tile::Unwrap( worked ); tile->CustomUnset( "working_pop" ); m_worked_tiles.erase( tile );
		}
		RemovePop( last.first );
	}
	invader.m_moved_this_turn = true;
	m_former_owner = prior->GetIndex();
	m_assimilation_until = turn + 50;
	m_delivery_base = 0;
	m_owner = conqueror; m_faction = victor->GetFaction();
	const auto headquarters = m_facilities.extract( "HEADQUARTERS" );
	if ( remaining && !headquarters.empty() ) {
		remaining->m_facilities.emplace( "HEADQUARTERS", headquarters.mapped() );
		remaining->ProductionChanged();
	}
	if ( target && victor->GetProductionChoice( "SCOUT_PATROL" ) ) { m_production.choice_id = "SCOUT_PATROL"; }
	if ( !victor->GetProductionChoice( m_production.choice_id ) ) { m_production.choice_id = victor->GetProductionChoice( "SCOUT_PATROL" ) ? "SCOUT_PATROL" : ""; }
	m_production.minerals = 0; m_production.waiting.clear(); m_production.last_processed_turn = turn; m_production.last_hurry_turn = 0;
	m_unit_production.reset();
	CustomSet( "accumulated_nutrients", VALUE( gse::value::Int,, 0 ) );
	bm->RecreateView( this ); TriggerUpdate();

	std::vector<size_t> retired;
	for ( const auto& [ id, unit ] : um->GetUnits() ) {
		if ( unit->m_owner == prior ) {
			if ( !remaining ) { retired.push_back( id ); }
			else if ( unit->GetTerraformHome() == int64_t( m_id ) ) { unit->LoseCapturedHome( remaining ); }
		}
	}
	for ( const auto id : retired ) { um->DespawnUnit( GSE_CALL, id ); }
	if ( !remaining ) {
		// At the recorded last-city transfer both commlinks are lost. Preserve
		// vendetta in each direction and the defeated faction's grievance bits.
		auto outgoing = relations.Get( conqueror->GetIndex(), prior->GetIndex() );
		auto incoming = relations.Get( prior->GetIndex(), conqueror->GetIndex() );
		outgoing.status = diplomacy::State::VENDETTA;
		incoming.status = diplomacy::State::VENDETTA | 0x2020u;
		relations.Set( conqueror->GetIndex(), prior->GetIndex(), outgoing );
		relations.Set( prior->GetIndex(), conqueror->GetIndex(), incoming );
		if ( restart ) {
			for ( auto* def : replacements ) {
				auto* unit = new unit::Unit( GSE_CALL, um, unit::Unit::GetNextId(), def, prior, site, def->m_movement_per_turn, 1, 1.0f, false );
				um->SpawnUnit( GSE_CALL, unit );
			}
		} else { prior->SetPlayerFlag( slot::PF_ELIMINATED ); }
		m_game->Message( prior->GetPlayer()->GetFaction()->m_name + ( restart ? " escaped in a Colony Pod." : " has been eradicated." ) );
	}
}

}
