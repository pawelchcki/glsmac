#include "Base.h"
#include "BaseManager.h"
#include "FacilityDef.h"
#include "SecretProjects.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/slot/Slot.h"

namespace game::backend::base {

void Base::ChangeFacility( GSE_CALLABLE, const int64_t caller, const int64_t turn, const std::string& id,
						   const bool install, const bool editor, const int64_t sale_turn ) {
	m_game->CheckRW( GSE_CALL );
	const auto& state = *m_game->GetState();
	if ( !m_game->IsRunning() || !m_game->GetBM() || m_game->GetBM()->GetBase( m_id ) != this || m_tile->IsLocked() || turn <= 0 || uint64_t( turn ) != m_game->GetTurnId() || caller < 0 || ( editor ? caller != 0 || state.m_connection || state.m_settings.local.game_mode != settings::LocalSettings::GM_SINGLEPLAYER : uint64_t( caller ) != m_owner->GetIndex() || m_owner->GetPlayer()->IsTurnCompleted() ) ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Facility management requires an open turn at a live base" );
	}
	auto* def = m_game->GetBM()->GetFacilityDef( id );
	if ( !def || IsSecretProject( id ) || install == m_facilities.contains( id ) || ( install && m_production.choice_id == id ) || sale_turn < 0 || sale_turn > turn ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Facility selection has changed" );
	}
	if ( install && id == "HEADQUARTERS" ) {
		for ( const auto& [ key, city ] : m_game->GetBM()->GetBases() ) {
			if ( city->m_owner == m_owner && city->m_facilities.contains( id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Faction already has a Headquarters" ); }
		}
	}
	if ( !editor && !install && ( m_last_facility_sale == turn || sale_turn != turn ) ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Only one facility can be recycled per base per turn" );
	}
	if ( install ) { m_facilities.emplace( id, def ); }
	else { m_facilities.erase( id ); }
	m_last_facility_sale = sale_turn;
	ProductionChanged();
}

}// namespace game::backend::base
