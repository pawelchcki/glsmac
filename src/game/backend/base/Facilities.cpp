#include "Base.h"

#include "BaseManager.h"
#include "game/backend/Game.h"
#include "gse/callable/Native.h"

namespace game::backend::base {

void Base::RelocateHeadquarters() {
	m_previous_headquarters = 0;
	for ( const auto& [ id, city ] : m_game->GetBM()->GetBases() ) {
		if ( city != this && city->m_owner == m_owner && city->m_facilities.erase( "HEADQUARTERS" ) ) {
			m_previous_headquarters = id;
			city->ProductionChanged();
			break;
		}
	}
}

void Base::RestoreHeadquarters( GSE_CALLABLE ) {
	if ( !m_previous_headquarters ) { return; }
	auto* previous = m_game->GetBM()->GetBase( m_previous_headquarters );
	if ( !previous || previous->m_owner != m_owner || previous->m_facilities.contains( "HEADQUARTERS" ) ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Former headquarters is no longer available" );
	}
	previous->m_facilities.emplace( "HEADQUARTERS", m_facilities.at( "HEADQUARTERS" ) );
	previous->ProductionChanged();
	m_previous_headquarters = 0;
}

}// namespace game::backend::base
