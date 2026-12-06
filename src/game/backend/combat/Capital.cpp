#include "game/backend/Game.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Undefined.h"

namespace game::backend {

void Game::BindCombat( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	const auto restore = [ this ]( GSE_CALLABLE, size_t city_id, const std::string& record ) {
		return NATIVE_CALL( handle = m_um->m_ready_handle, turn = GetTurnId(), city_id, record, used = std::make_shared< bool >( false ) ) {
			N_EXPECT_ARGS( 0 );
			auto* manager = *handle;
			if ( !manager || *used || manager->m_game->GetTurnId() != turn ) { GSE_ERROR( gse::EC.INVALID_CALL, "Capital receipt expired" ); }
			auto* game = manager->m_game;
			game->CheckRW( GSE_CALL );
			gse::Wrappable::CheckCustomMutation( GSE_CALL );
			auto* bm = game->GetBM();
			if ( bm->GetBase( city_id ) ) { GSE_ERROR( gse::EC.INVALID_CALL, "Capital identity is occupied" ); }
			std::vector< types::Buffer > records{ types::Buffer( record ) };
			auto staged = bm->DecodeSnapshotBases( GSE_CALL, records, base::Base::GetNextId() );
			auto* restored = staged.front().release();
			// Restoring the existing city must not run a new settlement's startup events.
			bm->m_registered_base_names.insert( restored->m_name );
			bm->m_bases.emplace( city_id, restored );
			bm->QueueBaseUpdate( restored, base::BaseManager::BUO_SPAWN );
			bm->QueueBaseUpdate( restored, base::BaseManager::BUO_REFRESH );
			*used = true;
			return VALUE( gse::value::Undefined );
		});
	};
	const auto restore_faction = [ this ]( GSE_CALLABLE, size_t owner ) {
		return NATIVE_CALL( handle = m_um->m_ready_handle, turn = GetTurnId(), owner, used = std::make_shared< bool >( false ) ) {
			N_EXPECT_ARGS( 0 );
			auto* manager = *handle;
			if ( !manager || *used || manager->m_game->GetTurnId() != turn ) { GSE_ERROR( gse::EC.INVALID_CALL, "Capital loss receipt expired" ); }
			auto* game = manager->m_game;
			game->CheckRW( GSE_CALL );
			gse::Wrappable::CheckCustomMutation( GSE_CALL );
			auto& defeated = game->GetState()->m_slots->GetSlot( owner );
			if ( !defeated.HasPlayerFlag( slot::PF_ELIMINATED ) ) { GSE_ERROR( gse::EC.INVALID_CALL, "Elimination was already reversed" ); }
			*used = true;
			defeated.UnsetPlayerFlag( slot::PF_ELIMINATED );
			return VALUE( gse::value::Undefined );
		});
	};
	// A size-one capital disappears on entry. Confirm elimination only when
	// the seizure report is acknowledged and the loser still has no cities.
	properties[ "confirm_capital_loss" ] = NATIVE_CALL( this, restore_faction ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( owner, 0, Int );
		CheckRW( GSE_CALL );
		gse::Wrappable::CheckCustomMutation( GSE_CALL );
		if ( !IsRunning() || owner < 0 || owner >= 7 || size_t( owner ) >= m_state->m_slots->GetSlots().size() ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Invalid defeated faction" );
		}
		auto& slot = m_state->m_slots->GetSlot( owner );
		if ( slot.GetState() != slot::Slot::SS_PLAYER || slot.HasPlayerFlag( slot::PF_ELIMINATED ) ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Faction is unavailable" );
		}
		for ( const auto& entry : m_bm->GetBases() ) {
			if ( entry.second->m_owner == &slot ) { GSE_ERROR( gse::EC.INVALID_CALL, "Faction still owns a base" ); }
		}
		slot.SetPlayerFlag( slot::PF_ELIMINATED );
		return restore_faction( GSE_CALL, owner );
	});

	properties[ "seize_small_capital" ] = NATIVE_CALL( this, restore ) {
		N_EXPECT_ARGS( 2 );
		N_GETVALUE( actor_id, 0, Int );
		N_GETVALUE( city_id, 1, Int );
		CheckRW( GSE_CALL );
		gse::Wrappable::CheckCustomMutation( GSE_CALL );
		auto* actor = m_um->GetUnit( actor_id );
		auto* city = m_bm->GetBase( city_id );
		if ( !IsRunning() || !actor || !city || !actor->NeedsOrders() || city->m_owner == actor->m_owner || !actor->GetTile()->IsAdjactentTo( city->GetTile() ) || !city->GetTile()->units.empty() || city->GetTile()->IsLocked() || !city->m_facilities.contains( "HEADQUARTERS" ) || city->m_pops.size() != 1 ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Capital is unavailable for seizure" );
		}
		const auto record = base::Base::Serialize( city ).ToString();
		m_bm->DespawnBase( GSE_CALL, city_id );
		return restore( GSE_CALL, city_id, record );
	});
}
}// namespace game::backend
