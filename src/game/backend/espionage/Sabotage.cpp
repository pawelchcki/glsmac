#include "game/backend/Game.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/base/SecretProjects.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"

namespace game::backend {

void Game::BindEspionage( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	properties[ "probe_disrupt_city" ] = NATIVE_CALL( this ) {
		N_EXPECT_ARGS( 3 );
		N_GETVALUE( actor_id, 0, Int );
		N_GETVALUE( base_id, 1, Int );
		N_GETVALUE( action, 2, String );
		CheckRW( GSE_CALL );
		gse::Wrappable::CheckCustomMutation( GSE_CALL );
		const auto* team = m_um->GetUnit( actor_id );
		auto* city = m_bm->GetBase( base_id );
		if ( !IsRunning() || !team || !city || team->m_def->m_id != "ProbeTeam" || !team->NeedsOrders() || team->m_owner->GetIndex() != GetSlotNum() || team->m_owner == city->m_owner || city->m_owner->GetIndex() >= 7 || team->GetTile()->IsLocked() || city->GetTile()->IsLocked() || !team->GetTile()->IsAdjactentTo( city->GetTile() ) ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Stale probe target" );
		}
		if ( action == "assassinate" ) {
			const auto owner = city->m_owner->GetIndex();
			auto research = m_research.Get( owner );
			research.science = 0;
			return ApplyResearch( GSE_CALL, owner, research );
		}
		if ( action != "riot" ) { GSE_ERROR( gse::EC.INVALID_CALL, "Unknown probe mission" ); }
		const auto previous = city->m_riot_until;
		city->m_riot_until = int64_t( GetTurnId() ) + 1;
		city->ProductionChanged();
		return (gse::Value*)VALUE( gse::value::Int, , previous );
	} );
	properties[ "undo_probe_riot" ] = NATIVE_CALL( this ) {
		N_EXPECT_ARGS( 3 );
		N_GETVALUE( id, 0, Int );
		N_GETVALUE( turn, 1, Int );
		N_GETVALUE( previous, 2, Int );
		CheckRW( GSE_CALL );
		gse::Wrappable::CheckCustomMutation( GSE_CALL );
		auto* city = m_bm->GetBase( id );
		if ( !city || int64_t( GetTurnId() ) != turn || previous < 0 || previous > turn + 1 || city->m_riot_until != turn + 1 ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Stale drone riot receipt" );
		}
		city->m_riot_until = previous;
		city->ProductionChanged();
		return VALUE( gse::value::Undefined );
	} );
	for ( const bool undo : { false, true } ) {
		properties[ undo ? "undo_probe_sabotage" : "probe_sabotage" ] = NATIVE_CALL( this, undo ) {
			N_EXPECT_ARGS( ( undo ? 5 : 4 ) );
			N_GETVALUE( actor_id, 0, Int );
			N_GETVALUE( base_id, 1, Int );
			N_GETVALUE( selected, 2, String );
			N_GETVALUE( production, 3, String );
			CheckRW( GSE_CALL );
			gse::Wrappable::CheckCustomMutation( GSE_CALL );
			auto* actor = m_um->GetUnit( actor_id );
			auto* base = m_bm->GetBase( base_id );
			if ( !IsRunning() || !actor || !base || actor->m_def->m_id != "ProbeTeam" || actor->m_owner->GetIndex() != GetSlotNum() || actor->m_owner == base->m_owner || !actor->NeedsOrders() || actor->GetTile()->IsLocked() || base->GetTile()->IsLocked() || !actor->GetTile()->IsAdjactentTo( base->GetTile() ) || base->m_facilities.contains( "HEADQUARTERS" ) ) {
				GSE_ERROR( gse::EC.INVALID_CALL, "Probe sabotage target changed" );
			}
			int64_t previous = 0;
			if ( undo ) {
				N_GETVALUE( saved, 4, Int );
				previous = saved;
			}
			if ( selected == "production" ) {
				if ( production.empty() || production != base->m_production.choice_id || ( undo && ( base->m_production.minerals != 0 || previous < 0 || previous > 1000000 ) ) ) {
					GSE_ERROR( gse::EC.INVALID_CALL, "Sabotage production changed" );
				}
				if ( undo ) { base->m_production.minerals = previous; }
				else {
					previous = base->m_production.minerals;
					base->m_production.minerals = 0;
				}
			}
			else {
				const auto* def = m_bm->GetFacilityDef( selected );
				if ( !def || selected == "HEADQUARTERS" || selected == "HUNTER_SEEKER" || base::IsSecretProject( selected ) || base->m_facilities.contains( selected ) == undo ) {
					GSE_ERROR( gse::EC.INVALID_CALL, "Sabotage facility changed" );
				}
				if ( undo ) { base->m_facilities.emplace( selected, def ); }
				else { base->m_facilities.erase( selected ); }
			}
			base->ProductionChanged();
			return VALUE( gse::value::Int, , previous );
		} );
	}
}

}// namespace game::backend
