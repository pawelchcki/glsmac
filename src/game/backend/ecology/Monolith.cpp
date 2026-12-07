#include "game/backend/unit/Unit.h"

#include "game/backend/Game.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/UnitManager.h"
#include <limits>

namespace game::backend::unit {

int64_t Unit::UseMonolith( GSE_CALLABLE, bool upgrade ) {
	CheckLive( GSE_CALL );
	m_um->m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	if ( !( m_tile->features & map::tile::FEATURE_MONOLITH ) || m_tile->IsLocked() || m_health < MINIMUM_HEALTH_TO_KEEP || ( upgrade ? m_monolith_upgrade || m_morale >= MORALE_MAX : m_health >= StaticDef::HEALTH_MAX ) ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "This monolith effect is unavailable" );
	}
	if ( m_monolith_receipt.token == std::numeric_limits< int64_t >::max() ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Monolith receipt counter exhausted" );
	}
	const auto token = m_monolith_receipt.token + 1;
	m_monolith_receipt = { token, static_cast< int64_t >( m_um->m_game->GetTurnId() ), m_tile,
						   m_morale, m_morale + ( upgrade ? 1 : 0 ), m_health, upgrade ? m_health : StaticDef::HEALTH_MAX, m_monolith_upgrade };
	m_health = m_monolith_receipt.expected_health;
	m_morale = m_monolith_receipt.expected_morale;
	m_monolith_upgrade |= upgrade;
	m_um->RefreshUnit( GSE_CALL, this );
	return token;
}

void Unit::UndoMonolith( GSE_CALLABLE, int64_t token ) {
	CheckLive( GSE_CALL );
	m_um->m_game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	const auto& receipt = m_monolith_receipt;
	if ( token <= 0 || token != receipt.token || receipt.tile != m_tile || receipt.turn != m_um->m_game->GetTurnId() || receipt.expected_health != m_health || receipt.expected_morale != m_morale ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Monolith receipt is stale" );
	}
	m_morale = receipt.morale;
	m_health = receipt.health;
	m_monolith_upgrade = receipt.upgraded;
	m_monolith_receipt.tile = nullptr;
	m_um->RefreshUnit( GSE_CALL, this );
}

}// namespace game::backend::unit
