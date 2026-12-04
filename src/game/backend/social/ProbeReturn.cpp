#include "game/backend/unit/Unit.h"

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/UnitManager.h"
#include <algorithm>
#include <limits>

namespace game::backend::unit {

int64_t Unit::ReturnProbe( GSE_CALLABLE, const int64_t target_id, const int64_t home_id ) {
	CheckLive( GSE_CALL );
	auto* game = m_um->m_game;
	game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	const auto* target = game->GetBM()->GetBase( target_id );
	const auto* home = game->GetBM()->GetBase( home_id );
	if ( m_def->m_id != "ProbeTeam" || ( m_owner->GetPlayer()->GetRole() != Player::PR_COMPUTER && m_owner->GetIndex() != game->GetSlotNum() ) || !target || !home || target->m_owner == m_owner || home->m_owner != m_owner || !home->m_facilities.contains( "HEADQUARTERS" ) || !m_tile->IsAdjactentTo( target->GetTile() ) || m_tile->IsLocked() || home->GetTile()->IsLocked() || m_animation_id || !NeedsOrders() || m_probe_return.token == std::numeric_limits< int64_t >::max() ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Probe return is unavailable" );
	}
	const auto token = m_probe_return.token + 1;
	m_probe_return = { token, game->GetTurnId(), m_tile, home->GetTile(), m_morale, m_movement, m_moved_this_turn };
	SetTile( GSE_CALL, home->GetTile() );
	m_morale = std::min( MORALE_MAX, m_morale + 1 );
	m_movement = 0;
	m_moved_this_turn = true;
	m_um->RefreshUnit( GSE_CALL, this );
	return token;
}

void Unit::UndoProbeReturn( GSE_CALLABLE, const int64_t token ) {
	CheckLive( GSE_CALL );
	m_um->m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	const auto& r = m_probe_return;
	if ( token <= 0 || token != r.token || r.turn != m_um->m_game->GetTurnId() || r.home != m_tile || !r.from || r.from->IsLocked() || m_tile->IsLocked() || m_animation_id || m_movement != 0 || !m_moved_this_turn || m_morale != std::min( MORALE_MAX, r.morale + 1 ) ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Probe return receipt is stale" );
	}
	SetTile( GSE_CALL, r.from );
	m_morale = r.morale;
	m_movement = r.movement;
	m_moved_this_turn = r.moved;
	m_probe_return.home = nullptr;
	m_um->RefreshUnit( GSE_CALL, this );
}

}// namespace game::backend::unit
