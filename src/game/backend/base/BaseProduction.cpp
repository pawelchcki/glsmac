#include "Base.h"

#include "BaseManager.h"
#include "SecretProjects.h"
#include "FacilityDef.h"
#include "production/Unit.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/Random.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Object.h"
#include "gse/value/Undefined.h"
#include <algorithm>
#include <limits>

namespace game::backend::base {

// Application launch policy: naval workers use their water city or the first
// friendly unlocked adjacent water tile in the stable compass order. This is
// not a claim about the original disabled Sea Formers production template.
map::tile::Tile* Base::GetUnitProductionTile( const unit::Def* def ) const {
	if ( !m_tile || !def ) { return nullptr; }
	const auto allowed = [ & ]( map::tile::Tile* tile ) {
		if ( !tile || tile->IsLocked() || ( tile->base && tile->base->m_owner != m_owner ) ) { return false; }
		for ( const auto& entry : tile->units ) { if ( entry.second->m_owner != m_owner ) { return false; } }
		return true;
	};
	if ( def->GetMovementType() == unit::MT_LAND ) { return ( !m_tile->is_water_tile || def->m_id == "ScoutPatrol" ) && !m_tile->IsLocked() ? m_tile : nullptr; }
	if ( def->GetMovementType() == unit::MT_AIR && workshop::Catalog::Slot( def->m_id ) >= 64 ) { return allowed( m_tile ) ? m_tile : nullptr; }
	if ( def->GetMovementType() != unit::MT_WATER || ( !def->CanTerraform() && def->abilities.weapon != 19 && workshop::Catalog::Slot( def->m_id ) < 64 ) ) { return nullptr; }
	if ( m_tile->is_water_tile ) { return allowed( m_tile ) ? m_tile : nullptr; }
	for ( auto* tile : { m_tile->W, m_tile->NW, m_tile->N, m_tile->NE, m_tile->E, m_tile->SE, m_tile->S, m_tile->SW } ) {
		if ( tile && tile->is_water_tile && allowed( tile ) ) {
			return def->abilities.chassis >= 0 && allowed( m_tile ) ? m_tile : tile;
		}
	}
	return nullptr;
}

Base::ProductionResult Base::CompleteUnitProduction( GSE_CALLABLE, const ProductionState& next ) {
	auto* um = m_game->GetUM();
	auto* bm = m_game->GetBM();
	if ( !m_game->IsRunning() || !um || m_tile->IsLocked() || m_tile->base != this || m_next_production_receipt == std::numeric_limits< int64_t >::max() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Base cannot complete a unit now" ); }
	const auto* recipe = static_cast< const production::Unit* >( m_owner->GetPlayer()->GetProductionChoice( m_production.choice_id ) );
	auto* def = static_cast< unit::StaticDef* >( um->GetUnitDef( recipe->unit_id ) );
	auto* destination = GetUnitProductionTile( def );
	if ( !destination ) { GSE_ERROR( gse::EC.GAME_ERROR, "Produced unit has no valid launch tile" ); }
	auto record = std::make_unique< UnitProductionRecord >();
	record->token = m_next_production_receipt + 1;
	record->previous = m_production;
	record->previous_rng = m_game->GetRandom()->GetStateString();
	record->previous_unit_id = unit::Unit::GetNextId();
	record->unit_id = record->previous_unit_id;
	if ( um->GetUnit( record->unit_id ) || destination->units.count( record->unit_id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Next production unit identity is already occupied" ); }

	// Only a charged colony recipe removes the most recently added citizen.
	// Keep its map node alive so undo preserves its exact identity. Ordinary
	// land-unit recipes leave population and worker links attached throughout.
	auto citizen = m_pops.end();
	if ( recipe->population_cost && m_pops.size() > size_t( recipe->population_cost ) ) { citizen = std::prev( m_pops.end() ); }
	auto* worked = citizen != m_pops.end() ? citizen->second.CustomGet( "worked_tile" ) : nullptr;
	if ( worked ) {
		if ( worked->type != gse::VT_OBJECT || static_cast< gse::value::Object* >( worked )->object_class != "Tile" ) { GSE_ERROR( gse::EC.GAME_ERROR, "Produced unit's citizen has an invalid worker assignment" ); }
		record->worked = map::tile::Tile::Unwrap( worked );
		const auto* backlink = record->worked->CustomGet( "working_pop" );
		if ( !m_worked_tiles.count( record->worked ) || !backlink || backlink->type != gse::VT_OBJECT || static_cast< const gse::value::Object* >( backlink )->wrapobj != &citizen->second ) { GSE_ERROR( gse::EC.GAME_ERROR, "Produced unit's worker backlink is inconsistent" ); }
	}
	const auto base_updates = bm->m_base_updates;
	const auto updated_bases = bm->m_updated_bases;
	const auto unit_updates = um->m_unit_updates;
	const auto pending_events = m_game->m_pending_events.size();
	const auto frontend_requests = m_game->m_pending_frontend_requests->size();
	std::unique_ptr< unit::Unit > created;
	try {
		if ( citizen != m_pops.end() ) { record->citizen = m_pops.extract( citizen ); }
		if ( record->worked ) {
			record->worked_node = m_worked_tiles.extract( record->worked );
			record->worked->CustomUnset( "working_pop" );
		}
		auto& catalog = m_owner->GetPlayer()->m_workshop;
		const auto* design = catalog.FindChoice( m_production.choice_id );
		const bool authored = design && design->slot >= 64;
		const bool first = authored && !design->prototyped;
		const bool trained = design && ( design->ability1 == 14 || design->ability2 == 14 );
		const bool command_center = def->GetMovementType() == unit::MT_LAND && ( m_facilities.contains( "COMMAND_CENTER" ) || HasFactionProject( m_game, m_owner, "COMMAND_NEXUS" ) );
		const unit::morale_t morale = 1 + int( first ) + int( trained ) + ( command_center ? 2 : 0 );
		if ( first ) {
			record->previous_catalog = catalog;
			catalog.Complete( m_production.choice_id );
			record->expected_catalog = catalog;
		}
		m_production = next;
		// The three recorded computer homes choose their next project at
		// completion. Keep the choice in the production receipt and its undo.
		if (record->previous.waiting.empty() && recipe->unit_id == "ColonyPod" && m_owner->GetPlayer()->GetRole() == Player::PR_COMPUTER) {
			if (m_faction->m_id == "HIVE") { m_production.choice_id = record->previous.choice_id; }
			else if ((m_faction->m_id == "UNIVERSITY" || m_faction->m_id == "PEACEKEEPERS") &&
				m_owner->GetPlayer()->GetProductionChoice("SCOUT_PATROL")) { m_production.choice_id = "SCOUT_PATROL"; }
		}
		if ( record->previous.waiting.empty() && m_owner->GetPlayer()->GetRole() == Player::PR_COMPUTER &&
			m_faction->m_id == "UNIVERSITY" && recipe->unit_id == "ScoutPatrol" &&
			!m_facilities.contains( "RECYCLING_TANKS" ) && m_owner->GetPlayer()->GetProductionChoice( "RECYCLING_TANKS" ) ) {
			const auto* tanks = bm->GetFacilityDef( "RECYCLING_TANKS" );
			if ( tanks && tanks->IsAvailable( m_game, m_owner->GetPlayer() ) ) { m_production.choice_id = "RECYCLING_TANKS"; }
		}
		if ( record->previous.waiting.empty() && m_owner->GetPlayer()->GetRole() == Player::PR_COMPUTER &&
			m_owner->GetPlayer()->GetProductionChoice( "COLONY_POD" ) ) {
			const bool scout = recipe->unit_id == "ScoutPatrol";
			const bool field_unit = recipe->unit_id == "Formers" || ( design && design->weapon == 0 &&
				( design->chassis == 1 || design->armor == 1 ) );
			if ( ( scout && ( m_faction->m_id == "HIVE" || m_faction->m_id == "SPARTANS" ) ) || field_unit ) {
				m_production.choice_id = "COLONY_POD";
			}
			if ( m_faction->m_id == "MORGANITES" && design && design->chassis == 0 && design->armor == 1 &&
				!m_facilities.contains( "RECYCLING_TANKS" ) && m_owner->GetPlayer()->GetProductionChoice( "RECYCLING_TANKS" ) ) {
				const auto* tanks = bm->GetFacilityDef( "RECYCLING_TANKS" );
				const bool reinforced = std::ranges::any_of( um->GetUnits(), [&]( const auto& entry ) {
					return entry.second->m_owner == m_owner && entry.second->m_def == def && entry.second->GetTerraformHome() == int64_t( m_id );
				} );
				if ( reinforced && tanks && tanks->IsAvailable( m_game, m_owner->GetPlayer() ) ) { m_production.choice_id = "RECYCLING_TANKS"; }
			}
		}
		if ( def->abilities.weapon == 19 && ( m_faction->m_flags & faction::Faction::FF_NAVAL ) && m_owner->GetPlayer()->GetRole() == Player::PR_COMPUTER &&
			record->previous.waiting.empty() && m_production.choice_id == record->previous.choice_id ) {
			for ( const auto& [slot, candidate] : catalog.designs ) {
				const auto choice = "WORKSHOP_" + std::to_string( slot );
				if ( !candidate.obsolete && candidate.chassis == 3 && candidate.weapon == 17 && m_owner->GetPlayer()->GetProductionChoice( choice ) ) {
					m_production.choice_id = choice;
					break;
				}
			}
		}
		created = std::make_unique< unit::Unit >( GSE_CALL, um, record->unit_id, def, m_owner, destination, def->m_movement_per_turn, morale, 1.0f, false );
		created->SetHomeFromProduction( this );
		if ( m_delivery_base ) {
			const auto* delivery = bm->GetBase(m_delivery_base);
			if ( delivery && delivery->m_owner == m_owner ) { created->SetDeliveryDestination(*delivery->GetTile(), m_game->GetTurnId()); }
		}
		record->identity = static_cast< gse::value::Object* >( created->Wrap( GSE_CALL ) );
		// Lifecycle listeners may observe the completed state and consume random
		// draws. Native field/custom setters and event queueing are guarded;
		// arbitrary script closure state is outside this native transaction.
		const auto write_depth = m_game->m_rw_counter.exchange( 0 );
		try { const gse::Wrappable::CustomMutationGuard custom_guard; um->SpawnUnit( GSE_CALL, created.get() ); }
		catch ( ... ) { m_game->m_rw_counter = write_depth; throw; }
		m_game->m_rw_counter = write_depth;
		ProductionChanged();
		record->expected_base = Serialize( this ).ToString();
		record->expected_unit = unit::Unit::Serialize( created.get() ).ToString();
		record->expected_rng = m_game->GetRandom()->GetStateString();
		record->next_unit_id = unit::Unit::GetNextId();
		ProductionResult result { record->previous, "", record->token, first, authored ? record->unit_id : 0 };
		m_next_production_receipt = record->token;
		m_unit_production = std::move( record );
		created.release();
		return result;
	} catch ( ... ) {
		if ( record->previous_catalog ) { m_owner->GetPlayer()->m_workshop = std::move( *record->previous_catalog ); }
		if ( created ) { um->m_units.erase( created->m_id ); destination->units.erase( created->m_id ); created.reset(); }
		m_production = record->previous;
		if ( !record->citizen.empty() ) {
			auto* pop = &m_pops.insert( std::move( record->citizen ) ).position->second;
			if ( record->worked ) {
				m_worked_tiles.insert( std::move( record->worked_node ) );
				record->worked->CustomSet( "working_pop", pop->Wrap( GSE_CALL ) );
			}
		}
		bm->m_base_updates = base_updates; bm->m_updated_bases = updated_bases; um->m_unit_updates = unit_updates;
		m_game->m_pending_events.resize( pending_events );
		while ( m_game->m_pending_frontend_requests->size() > frontend_requests ) { m_game->m_pending_frontend_requests->pop_back(); }
		m_game->GetRandom()->SetState( util::random::Random::GetStateFromString( record->previous_rng ) );
		unit::Unit::SetNextId( record->previous_unit_id );
		throw;
	}
}

void Base::RollbackUnitProduction( GSE_CALLABLE, const int64_t receipt ) {
	m_game->CheckRW( GSE_CALL );
	if ( !m_unit_production || m_unit_production->token != receipt ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unknown unit production receipt" ); }
	auto& record = *m_unit_production;
	auto* um = m_game->GetUM();
	auto* produced = um->GetUnit( record.unit_id );
	if ( ( record.expected_catalog && !( m_owner->GetPlayer()->m_workshop == *record.expected_catalog ) ) || !produced || record.identity->wrapobj != produced || produced->m_animation_id || unit::Unit::Serialize( produced ).ToString() != record.expected_unit || Serialize( this ).ToString() != record.expected_base || m_game->GetRandom()->GetStateString() != record.expected_rng || unit::Unit::GetNextId() != record.next_unit_id || ( !record.citizen.empty() && m_pops.count( record.citizen.key() ) ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unit production receipt is stale" ); }
	if ( record.worked && ( record.worked->CustomHas( "working_pop" ) || m_worked_tiles.count( record.worked ) ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Produced unit's former worker tile is no longer free" ); }
	// All receipt validation precedes removal. Native undo intentionally avoids
	// extensible lifecycle callbacks while the unit/citizen graph is changing.
	if ( record.worked ) { record.worked->CustomSet( "working_pop", record.citizen.mapped().Wrap( GSE_CALL ) ); }
	if ( !record.citizen.empty() ) { m_pops.insert( std::move( record.citizen ) ); }
	if ( record.worked ) { m_worked_tiles.insert( std::move( record.worked_node ) ); }
	um->QueueUnitUpdate( produced, unit::UnitManager::UUO_DESPAWN );
	produced->GetTile()->units.erase( produced->m_id );
	um->m_units.erase( produced->m_id );
	delete produced;
	if ( record.previous_catalog ) { m_owner->GetPlayer()->m_workshop = std::move( *record.previous_catalog ); }
	m_production = record.previous;
	m_game->GetRandom()->SetState( util::random::Random::GetStateFromString( record.previous_rng ) );
	unit::Unit::SetNextId( record.previous_unit_id );
	m_unit_production.reset();
	ProductionChanged();
}

}
