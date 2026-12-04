#include "game/backend/unit/Unit.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/UnitManager.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/slot/Slots.h"
#include <algorithm>
#include <limits>

namespace game::backend::unit {

int64_t Unit::Subvert( GSE_CALLABLE, int64_t unit_id, int64_t base_id, int64_t home_id ) {
	CheckLive( GSE_CALL );
	auto* game = m_um->m_game;
	game->CheckRW( GSE_CALL ); CheckCustomMutation( GSE_CALL );
	auto* victim = unit_id > 0 ? m_um->GetUnit( unit_id ) : nullptr;
	auto* base = base_id > 0 ? game->GetBM()->GetBase( base_id ) : nullptr;
	auto* home = game->GetBM()->GetBase( home_id );
	if ( !game->IsStarted() || m_def->m_id != "ProbeTeam" || m_owner->GetIndex() != game->GetSlotNum() ||
		!NeedsOrders() || !home || home->m_owner != m_owner || (victim == nullptr) == (base == nullptr) ||
		m_tile->IsLocked() || m_animation_id || m_subversion_token == std::numeric_limits<int64_t>::max() ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Subversion is unavailable" );
	}
	auto* dest = base ? base->GetTile() : victim->GetTile();
	auto* donor = base ? base->m_owner : victim->m_owner;
	if ( donor == m_owner || donor->GetIndex() >= 7 || dest->IsLocked() || !m_tile->IsAdjactentTo( dest ) ||
		( victim && ( dest->base || dest->units.size() != 1 ) ) ||
		( base && base->m_facilities.contains("HEADQUARTERS") ) ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Subversion target changed" );
	}
	for ( const auto& id_city : game->GetBM()->GetBases() ) {
		const auto* city = id_city.second;
		if ( city->m_owner == donor && city->m_facilities.contains("HUNTER_SEEKER") ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Target protected by Hunter-Seeker Algorithm" );
		}
	}
	auto receipt = std::make_unique<SubversionReceipt>(SubversionReceipt{
		m_subversion_token + 1, game->GetTurnId(), base ? base->m_id : 0, home->m_id, donor->GetIndex(), base ? base->m_faction : nullptr,
		m_tile, m_movement, m_moved_this_turn, {}, {}, {}, {}
	});
	for ( const auto& [id, captive] : dest->units ) {
		if ( captive->m_owner != donor || captive->m_animation_id || !captive->m_work.action.empty() ||
			!captive->m_automation.command.empty() || (base && captive->m_def->m_id == "ProbeTeam") ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Target garrison is unavailable" );
		}
		receipt->captives.push_back({id, captive->m_terraform_home, {}});
	}
	if ( base ) {
		receipt->previous_production = base->GetProductionState();
		auto production = receipt->previous_production;
		const auto unavailable = [this](const std::string& choice) {
			return !m_owner->GetPlayer()->GetProductionChoice(choice);
		};
		std::erase_if(production.waiting, unavailable);
		if (!production.choice_id.empty() && unavailable(production.choice_id)) {
			production.choice_id.clear();
			if (!production.waiting.empty()) {
				production.choice_id = production.waiting.front();
				production.waiting.erase(production.waiting.begin());
			}
		}
		base->m_owner = m_owner; base->m_faction = m_owner->GetPlayer()->GetFaction();
		try { base->RestoreProduction(GSE_CALL,production,""); }
		catch (...) {
			base->m_owner = donor; base->m_faction = receipt->previous_faction;
			throw;
		}
		game->GetBM()->RecreateView(base);
		receipt->expected_base = base::Base::Serialize(base).ToString();
	}
	for ( auto& record : receipt->captives ) {
		auto* captive = m_um->GetUnit(record.id);
		captive->m_terraform_home = 0;
		captive->Transfer(GSE_CALL, m_owner);
		captive->m_terraform_home = base ? base_id : home_id;
		record.expected = Serialize(captive).ToString();
		m_um->RecreateView(captive);
	}
	SetTile(GSE_CALL, dest);
	m_movement = 0; m_moved_this_turn = true;
	m_um->RecreateView(this);
	receipt->expected_actor = Serialize(this).ToString();
	m_subversion = std::move(receipt);
	return ++m_subversion_token;
}

void Unit::UndoSubversion( GSE_CALLABLE, int64_t token ) {
	CheckLive(GSE_CALL); auto* game = m_um->m_game;
	game->CheckRW(GSE_CALL); CheckCustomMutation(GSE_CALL);
	if ( !m_subversion || m_subversion->token != token || m_subversion->turn != game->GetTurnId() ||
		m_subversion->origin->IsLocked() || m_tile->IsLocked() || Serialize(this).ToString() != m_subversion->expected_actor ) {
		GSE_ERROR(gse::EC.INVALID_CALL, "Subversion receipt is stale");
	}
	const auto& receipt = *m_subversion;
	auto* base = receipt.base ? game->GetBM()->GetBase(receipt.base) : nullptr;
	if (receipt.base && (!base || base::Base::Serialize(base).ToString() != receipt.expected_base)) {
		GSE_ERROR(gse::EC.INVALID_CALL, "Captured base changed");
	}
	for ( const auto& record : receipt.captives ) {
		auto* unit = m_um->GetUnit(record.id);
		if (!unit || unit->m_animation_id || Serialize(unit).ToString() != record.expected) {
			GSE_ERROR(gse::EC.INVALID_CALL, "Captured garrison changed");
		}
	}
	auto* donor = &game->GetState()->m_slots->GetSlot(receipt.donor);
	if (base) {
		base->m_owner = donor; base->m_faction = receipt.previous_faction;
		try { base->RestoreProduction(GSE_CALL,receipt.previous_production,""); }
		catch (...) {
			base->m_owner = m_owner; base->m_faction = m_owner->GetPlayer()->GetFaction();
			throw;
		}
		game->GetBM()->RecreateView(base);
	}
	for ( const auto& record : receipt.captives ) {
		auto* unit = m_um->GetUnit(record.id);
		unit->m_terraform_home = 0;
		unit->Transfer(GSE_CALL, donor); unit->m_terraform_home = record.home;
		m_um->RecreateView(unit);
	}
	SetTile(GSE_CALL, receipt.origin); m_movement = receipt.movement; m_moved_this_turn = receipt.moved;
	m_um->RecreateView(this); m_subversion.reset();
}

}
