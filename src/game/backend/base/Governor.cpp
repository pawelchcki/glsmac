#include "Base.h"
#include "BaseManager.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/slot/Slot.h"

namespace game::backend::base {

void Base::SetGovernor( GSE_CALLABLE, const int64_t caller, const int64_t turn, const Governor& next ) {
	m_game->CheckRW( GSE_CALL );
	if ( !next.IsValid() || !m_game->IsRunning() || turn <= 0 || uint64_t( turn ) != m_game->GetTurnId() || caller < 0 || uint64_t( caller ) != m_owner->GetIndex() || m_owner->GetPlayer()->IsTurnCompleted() || m_game->GetBM()->GetBase( m_id ) != this ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Invalid governor settings, owner or turn" );
	}
	m_governor = next;
	ProductionChanged();
}

std::string Base::NextGovernorProduction() const {
	if ( m_owner->GetPlayer()->GetRole() == Player::PR_COMPUTER ) { return {}; }
	if ( m_production.choice_id == "COLONY_POD" && ( m_governor.flags & 143 ) == 129 && ( m_governor.options & ( 1 << 15 ) ) ) { return "COLONY_POD"; }
	if (
		m_production.choice_id != "SCOUT_PATROL" || ( m_governor.flags & 15 ) != 8 ) { return {}; }
	// Turning off the Conquer governor leaves its current Scout on repeat.
	if ( !( m_governor.flags & 128 ) || !( m_governor.options & 16 ) ) { return "SCOUT_PATROL"; }
	if ( ( m_governor.options & ( 1 << 15 ) ) && m_owner->GetPlayer()->GetProductionChoice( "COLONY_POD" ) ) { return "COLONY_POD"; }
	return "SCOUT_PATROL";
}

}// namespace game::backend::base
