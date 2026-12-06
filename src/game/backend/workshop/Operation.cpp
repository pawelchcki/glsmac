#include "Operation.h"

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/base/production/Unit.h"
#include "game/backend/event/Event.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Object.h"
#include <algorithm>
#include <limits>

namespace game::backend {

void workshop::RetiredUnitDeleter::operator()( unit::Unit* unit ) const { delete unit; }

namespace {
unit::StaticDef* Design( const Player* player, unit::UnitManager* um, const std::string& choice_id ) {
	const auto* choice = player->GetProductionChoice( choice_id );
	if ( !choice || choice->GetType() != base::production::Production::PT_UNIT ) { return nullptr; }
	const auto* recipe = static_cast< const base::production::Unit* >( choice );
	auto* def = um->GetUnitDef( recipe->unit_id );
	return def && def->m_type == unit::DT_STATIC ? static_cast< unit::StaticDef* >( def ) : nullptr;
}

int64_t UpgradePrice( const unit::StaticDef& from, const unit::StaticDef& to ) {
	const auto& old = from.GetCombat();
	const auto& next = to.GetCombat();
	if ( old.kind != "conventional" || next.kind != old.kind || old.reactor != next.reactor || from.m_movement_type != to.m_movement_type || from.m_movement_per_turn != to.m_movement_per_turn || next.offense < old.offense || next.defense < old.defense || ( next.offense == old.offense && next.defense == old.defense ) ) { return 0; }
	// The traced price for a 2-1-1 is 30 per built unit and for a 2-2-1 is 40.
	// Current/queued orders cost no energy to replace.
	return 10 * ( next.offense + next.defense );
}
}// namespace

void Game::PresentWorkshopNotice( GSE_CALLABLE, const event::Event* event, gse::Value* applied ) {
	const auto& name = event->GetEventName();
	if ( ( name != "advance_research" && name != "credit_research_income" && name != "process_base_production" ) || !applied || applied->type != gse::VT_OBJECT ) { return; }
	auto* notice = static_cast< gse::value::Object* >( applied )->Get( "notice" );
	if ( !notice || notice->type != gse::VT_OBJECT ) { return; }
	auto* report = static_cast< gse::value::Object* >( notice );
	const auto channel = name != "process_base_production" ? "workshop_proposal" : report->value.contains( "city_item" ) ? "city_production_built"
																														 : "workshop_built";
	try {
		Trigger( GSE_CALL, channel, report );
	}
	catch ( const std::exception& error ) {
		MTModule::Log( "Workshop listener failed: " + std::string( error.what() ) );
	}
}

workshop::Quote Game::WorkshopQuote( const workshop::Request& r ) const {
	workshop::Quote q;
	if ( !IsRunning() || !m_state || !m_um || !m_bm || r.turn <= 0 || uint64_t( r.turn ) != GetTurnId() || r.owner < 0 || uint64_t( r.owner ) >= m_state->m_slots->GetCount() || r.unit_id < 0 || ( r.unit_id && r.target.empty() ) ) {
		q.error = "Invalid Workshop owner, turn or unit";
		return q;
	}
	const auto& slot = m_state->m_slots->GetSlot( r.owner );
	if ( slot.GetState() != slot::Slot::SS_PLAYER || slot.GetPlayer()->IsTurnCompleted() ) {
		q.error = "Workshop owner is unavailable";
		return q;
	}
	const auto* player = slot.GetPlayer();
	auto* from = Design( player, m_um, r.source );
	auto* to = r.target.empty() ? nullptr : Design( player, m_um, r.target );
	if ( !from || ( !r.target.empty() && !to ) ) {
		q.error = "Workshop design is unavailable";
		return q;
	}
	if ( to && player->GetWorkshop().faction ) {
		const auto* target = player->GetWorkshop().FindChoice( r.target );
		const auto* source = player->GetWorkshop().FindChoice( r.source );
		if ( !target || !source || !target->prototyped || target->obsolete || source->chassis != target->chassis ) {
			q.error = "Upgrade requires a completed, in-service design of the same chassis";
			return q;
		}
	}
	q.credits = player->GetEnergyCredits();
	const int64_t price = to ? UpgradePrice( *from, *to ) : 0;
	if ( to && price == 0 ) {
		q.error = "Design is not an eligible upgrade";
		return q;
	}

	for ( const auto& [ id, unit ] : m_um->GetUnits() ) {
		if ( unit->m_owner != &slot || unit->m_def->m_id != from->m_id || ( r.unit_id && id != uint64_t( r.unit_id ) ) ) { continue; }
		auto* tile = unit->GetTile();
		if ( !tile || tile->IsLocked() || !tile->units.count( id ) || tile->units.at( id ) != unit || unit->m_animation_id || m_um->m_pending_movements.count( id ) ) {
			q.error = "A Workshop unit is busy";
			return q;
		}
		if ( !unit->CarriedUnits().empty() ) {
			if ( !to ) {
				q.error = "Cannot retire a transport carrying units";
				return q;
			}
			const auto passengers = unit->Passengers().size();
			const int base_capacity = ( to->GetMovementType() == unit::MT_WATER && ( to->abilities.weapon == 19 || to->m_id == "TransportFoil" ) )
				? ( to->abilities.chassis == 4 ? 4 : 2 ) * to->GetCombat().reactor
				: 0;
			const int next_capacity = to->abilities.Has( 19 ) ? base_capacity * 3 / 2 : base_capacity;
			const bool carries_air = unit->CarriedUnits().size() > passengers;
			if ( int( passengers ) > next_capacity || ( carries_air && !to->abilities.Has( 7 ) ) ) {
				q.error = "Cannot upgrade a loaded transport to an incompatible design";
				return q;
			}
		}
		if ( r.unit_id && ( !unit->NeedsOrders() || !tile->base || tile->base->m_owner != &slot ) ) {
			q.error = "Individual upgrade requires a ready unit at a friendly base";
			return q;
		}
		++q.active;
	}
	if ( to && !q.active ) {
		q.error = "No eligible built units";
		return q;
	}
	q.cost = price * q.active;
	for ( const auto& [ id, base ] : m_bm->GetBases() ) {
		if ( base->m_owner != &slot ) { continue; }
		const auto& state = base->GetProductionState();
		q.in_production += ( state.choice_id == r.source ) + std::count( state.waiting.begin(), state.waiting.end(), r.source );
	}
	return q;
}

int64_t Game::ApplyWorkshopOperation( GSE_CALLABLE, const workshop::Request& r, int64_t expected_cost, int64_t expected_credits ) {
	CheckRW( GSE_CALL );
	const auto quote = WorkshopQuote( r );
	if ( !quote.error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, quote.error ); }
	if ( quote.cost != expected_cost || quote.credits != expected_credits || quote.cost > quote.credits ) { GSE_ERROR( gse::EC.GAME_ERROR, "Workshop quote changed or exceeds available energy" ); }
	if ( m_next_workshop_operation == std::numeric_limits< int64_t >::max() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Workshop receipts exhausted" ); }
	auto& slot = m_state->m_slots->GetSlot( r.owner );
	auto* player = slot.GetPlayer();
	auto* from = Design( player, m_um, r.source );
	auto* to = Design( player, m_um, r.target );
	workshop::Operation record{ r, m_applying_event_id };
	for ( const auto& [ id, unit ] : m_um->GetUnits() ) {
		if ( unit->m_owner == &slot && unit->m_def->m_id == from->m_id && ( !r.unit_id || id == uint64_t( r.unit_id ) ) ) {
			record.units.push_back( { id, from->m_id, unit->m_movement, unit->m_moved_this_turn, {}, {} } );
		}
	}
	if ( !r.unit_id ) {
		for ( const auto& [ id, base ] : m_bm->GetBases() ) {
			if ( base->m_owner != &slot ) { continue; }
			const auto& before = base->m_production;
			auto after = before;
			if ( after.choice_id == r.source ) {
				after.choice_id = to ? r.target : "STOCKPILE_ENERGY";
				if ( !player->GetProductionChoice( after.choice_id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Replacement city project unavailable" ); }
			}
			if ( to ) { std::replace( after.waiting.begin(), after.waiting.end(), r.source, r.target ); }
			else { std::erase( after.waiting, r.source ); }
			if ( !( before == after ) ) { record.bases.push_back( { id, before, std::move( after ) } ); }
		}
	}
	const auto token = ++m_next_workshop_operation;
	auto& op = m_workshop_operations.emplace( token, std::move( record ) ).first->second;
	const auto unit_updates = m_um->m_unit_updates;
	const auto base_updates = m_bm->m_base_updates;
	const auto updated_bases = m_bm->m_updated_bases;
	try {
		if ( quote.cost ) { op.debit = player->ChangeEnergy( GSE_CALL, -quote.cost, quote.credits, r.turn ); }
		for ( auto& changed : op.units ) {
			auto* unit = m_um->GetUnit( changed.id );
			if ( to ) {
				unit->m_def = to;
				if ( r.unit_id ) {
					unit->m_movement = 0;
					unit->m_moved_this_turn = true;
				}
				changed.expected = unit::Unit::Serialize( unit ).ToString();
				m_um->QueueUnitUpdate( unit, unit::UnitManager::UUO_REDESIGN );
			}
			else {
				m_um->QueueUnitUpdate( unit, unit::UnitManager::UUO_DESPAWN );
				unit->GetTile()->units.erase( changed.id );
				m_um->m_units.erase( changed.id );
				changed.retired.reset( unit );
			}
		}
		for ( const auto& change : op.bases ) {
			auto* base = m_bm->GetBase( change.id );
			base->m_production = change.after;
			base->ProductionChanged();
		}
	}
	catch ( ... ) {
		for ( const auto& change : op.bases ) { m_bm->GetBase( change.id )->m_production = change.before; }
		for ( auto& change : op.units ) {
			if ( change.retired ) {
				auto* unit = change.retired.release();
				unit->GetTile()->units.emplace( change.id, unit );
				m_um->m_units.emplace( change.id, unit );
			}
			else if ( to ) {
				auto* unit = m_um->GetUnit( change.id );
				unit->m_def = from;
				unit->m_movement = change.movement;
				unit->m_moved_this_turn = change.moved;
			}
		}
		if ( op.debit ) { player->RollbackEnergy( GSE_CALL, op.debit ); }
		m_um->m_unit_updates = unit_updates;
		m_bm->m_base_updates = base_updates;
		m_bm->m_updated_bases = updated_bases;
		m_workshop_operations.erase( token );
		throw;
	}
	return token;
}

void Game::UndoWorkshopOperation( GSE_CALLABLE, int64_t token ) {
	CheckRW( GSE_CALL );
	const auto it = m_workshop_operations.find( token );
	if ( it == m_workshop_operations.end() || it != std::prev( m_workshop_operations.end() ) || !IsRunning() || uint64_t( it->second.request.turn ) != GetTurnId() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unknown or stale Workshop receipt" ); }
	auto& op = it->second;
	auto& slot = m_state->m_slots->GetSlot( op.request.owner );
	for ( const auto& change : op.bases ) {
		auto* base = m_bm->GetBase( change.id );
		if ( !base || base->m_owner != &slot || !( base->m_production == change.after ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Workshop city changed" ); }
	}
	for ( const auto& change : op.units ) {
		auto* unit = m_um->GetUnit( change.id );
		if ( !m_um->GetUnitDef( change.before_def ) || ( change.retired ? ( unit || change.retired->GetTile()->units.count( change.id ) ) : ( !unit || unit->m_owner != &slot || unit::Unit::Serialize( unit ).ToString() != change.expected ) ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Workshop unit changed" ); }
	}
	if ( op.debit ) { slot.GetPlayer()->RollbackEnergy( GSE_CALL, op.debit ); }
	for ( auto& change : op.units ) {
		auto* from = m_um->GetUnitDef( change.before_def );
		if ( change.retired ) {
			auto* unit = change.retired.release();
			unit->m_def = from;
			unit->GetTile()->units.emplace( change.id, unit );
			m_um->m_units.emplace( change.id, unit );
			m_um->QueueUnitUpdate( unit, unit::UnitManager::UUO_SPAWN );
		}
		else {
			auto* unit = m_um->GetUnit( change.id );
			unit->m_def = from;
			unit->m_movement = change.movement;
			unit->m_moved_this_turn = change.moved;
			m_um->QueueUnitUpdate( unit, unit::UnitManager::UUO_REDESIGN );
		}
	}
	for ( const auto& change : op.bases ) {
		auto* base = m_bm->GetBase( change.id );
		base->m_production = change.before;
		base->ProductionChanged();
	}
	m_workshop_operations.erase( it );
}

}// namespace game::backend
