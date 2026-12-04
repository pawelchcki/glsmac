#include "game/backend/Game.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/tile/Tile.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Undefined.h"

namespace game::backend {

void Game::BindCombat( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	const auto restore = [this](GSE_CALLABLE, size_t city_id, const std::string& record) {
		return NATIVE_CALL(handle=m_um->m_ready_handle,turn=GetTurnId(),city_id,record,used=std::make_shared<bool>(false)) {
			N_EXPECT_ARGS(0); auto* manager = *handle;
			if (!manager || *used || manager->m_game->GetTurnId() != turn) { GSE_ERROR(gse::EC.INVALID_CALL,"Capital receipt expired"); }
			auto* game = manager->m_game; game->CheckRW(GSE_CALL); gse::Wrappable::CheckCustomMutation(GSE_CALL);
			auto* bm = game->GetBM();
			std::vector<types::Buffer> records{types::Buffer(record)};
			auto staged = bm->DecodeSnapshotBases(GSE_CALL,records,base::Base::GetNextId());
			auto* restored = staged.front().release();
			// Restoring the existing city must not run a new settlement's startup events.
			bm->m_registered_base_names.insert(restored->m_name);
			bm->m_bases.emplace(city_id,restored);
			bm->QueueBaseUpdate(restored,base::BaseManager::BUO_SPAWN);
			bm->QueueBaseUpdate(restored,base::BaseManager::BUO_REFRESH);
			*used = true; return VALUE(gse::value::Undefined);
		});
	};
	properties["seize_small_capital"] = NATIVE_CALL(this,restore) {
		N_EXPECT_ARGS(2); N_GETVALUE(actor_id,0,Int); N_GETVALUE(city_id,1,Int);
		CheckRW(GSE_CALL); gse::Wrappable::CheckCustomMutation(GSE_CALL);
		auto* actor = m_um->GetUnit(actor_id);
		auto* city = m_bm->GetBase(city_id);
		if (!IsRunning() || !actor || !city || !actor->NeedsOrders() || city->m_owner == actor->m_owner ||
			!actor->GetTile()->IsAdjactentTo(city->GetTile()) || !city->GetTile()->units.empty() ||
			city->GetTile()->IsLocked() || !city->m_facilities.contains("HEADQUARTERS") || city->m_pops.size() != 1) {
			GSE_ERROR(gse::EC.INVALID_CALL,"Capital is unavailable for seizure");
		}
		const auto record = base::Base::Serialize(city).ToString();
		m_bm->DespawnBase(GSE_CALL,city_id);
		return restore(GSE_CALL, city_id, record);
	});
}
}
