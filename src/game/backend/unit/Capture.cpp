#include "Def.h"
#include "Unit.h"
#include "UnitManager.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Geometry.h"
#include "game/backend/slot/Slot.h"
#include "gse/value/Int.h"

namespace game::backend::unit {

int Unit::FieldSubversionCost() const {
	const auto& combat = m_def->GetCombat();
	const int equipment = std::max( 1, combat.offense ) + std::max( 1, combat.defense );
	return ( 7 * equipment * combat.reactor / 2 ) * ( m_def->abilities.Has( 12 ) ? 2 : 1 );
}

void Unit::SetAllegiance( GSE_CALLABLE, slot::Slot* owner, int64_t home ) {
	auto* number = VALUE( gse::value::Int, , owner->GetIndex() );
	m_owner = owner;
	m_terraform_home = home;
	for ( auto* wrapper : m_wrapobjs ) { wrapper->Assign( "owner", number ); }
	m_um->RecreateView( this );
}

int64_t Unit::CaptureTarget( GSE_CALLABLE, int64_t target_id, bool marine ) {
	CheckLive( GSE_CALL );
	m_um->m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	auto* target = m_um->GetUnit( target_id );
	auto& game = *m_um->m_game;
	if ( !target || target->m_owner == m_owner || target->m_owner->GetIndex() >= 7 || target->m_boarded || !target->CarriedUnits().empty() || !target->m_work.action.empty() || !target->m_automation.command.empty() || m_tile->IsLocked() || target->m_tile->IsLocked() || !m_tile->IsAdjactentTo( target->m_tile ) || ( marine ? !m_def->abilities.Has( 26 ) || target->m_def->GetMovementType() != MT_WATER : m_def->m_id != "ProbeTeam" || !NeedsOrders() || target->m_tile->base || target->m_tile->units.size() != 1 ) ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Field capture no longer available" );
	}
	auto* payer = m_owner->GetPlayer();
	const int cost = target->FieldSubversionCost();
	if ( !marine && payer->GetEnergyCredits() < cost ) { GSE_ERROR( gse::EC.INVALID_CALL, "Insufficient energy for subversion" ); }
	auto home = m_terraform_home;
	if ( !home ) {
		size_t nearest = SIZE_MAX;
		for ( const auto& [ id, base ] : game.GetBM()->GetBases() ) {
			if ( base->m_owner != m_owner ) { continue; }
			const auto xy = base->GetTile()->coord;
			const auto distance = map::tile::GetTileDistance( xy.x, xy.y, m_tile->coord.x, m_tile->coord.y, game.GetMap()->GetWidth() );
			if ( distance < nearest ) {
				nearest = distance;
				home = id;
			}
		}
	}
	CaptureReceipt receipt{};
	receipt.token = m_capture.token + 1;
	receipt.target = target->m_order_handle;
	receipt.turn = game.GetTurnId();
	receipt.origin = m_tile;
	receipt.owner = target->m_owner;
	receipt.home = target->m_terraform_home;
	receipt.movement = m_movement;
	receipt.moved = m_moved_this_turn;
	receipt.order = target->m_order;
	if ( !marine ) { receipt.energy = payer->ChangeEnergy( GSE_CALL, -cost, payer->GetEnergyCredits(), receipt.turn ); }
	target->SetAllegiance( GSE_CALL, m_owner, home );
	target->SetOrder( order_t::NO_ORDERS );
	if ( !marine ) {
		SetTile( GSE_CALL, target->m_tile );
		m_movement = 0;
		m_moved_this_turn = true;
		m_um->RecreateView( this );
	}
	receipt.actor_state = Serialize( this ).ToString();
	receipt.target_state = Serialize( target ).ToString();
	m_capture = std::move( receipt );
	return m_capture.token;
}

void Unit::UndoCapture( GSE_CALLABLE, int64_t token ) {
	CheckLive( GSE_CALL );
	m_um->m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	auto& r = m_capture;
	auto* target = r.target ? *r.target : nullptr;
	if ( token <= 0 || !target || token != r.token || m_um->m_game->GetTurnId() != r.turn || Serialize( this ).ToString() != r.actor_state || Serialize( target ).ToString() != r.target_state ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Field capture receipt is stale" );
	}
	if ( r.energy ) { m_owner->GetPlayer()->RollbackEnergy( GSE_CALL, r.energy ); }
	target->SetAllegiance( GSE_CALL, r.owner, r.home );
	target->SetOrder( r.order );
	if ( m_tile != r.origin ) {
		SetTile( GSE_CALL, r.origin );
		m_um->RecreateView( this );
	}
	m_movement = r.movement;
	m_moved_this_turn = r.moved;
	r.target.reset();
}

}// namespace game::backend::unit
