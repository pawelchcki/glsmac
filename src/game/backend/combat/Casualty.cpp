#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "game/backend/unit/Def.h"
#include "game/backend/Game.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Tile.h"
#include "gse/value/Undefined.h"

namespace game::backend::unit {

// Ordinary casualties can use the spawn event. Work receipts, home bases,
// automation epochs and one-time upgrades need the complete native record.
gse::Value* Unit::CasualtyRestorer( GSE_CALLABLE, bool complete ) {
	CheckLive(GSE_CALL);
	if (!complete && !m_terraform_home && !m_monolith_upgrade && m_work.action.empty() &&
		!m_automation.epoch && !m_height_recovery) { return VALUE(gse::value::Undefined); }
	const auto record = Serialize(this).ToString();
	const auto recipe = Def::Serialize(m_def).ToString();
	return NATIVE_CALL(handle = m_um->m_ready_handle, id = m_id, name = m_def->m_id, pos = m_tile->coord,
		turn = m_um->m_game->GetTurnId(), record, recipe, used = std::make_shared<bool>(false)) {
		N_EXPECT_ARGS(0); auto* manager = *handle;
		if (!manager || *used || manager->m_game->GetTurnId() != turn || manager->GetUnit(id)) {
			GSE_ERROR(gse::EC.INVALID_CALL, "Casualty receipt is stale");
		}
		manager->m_game->CheckRW(GSE_CALL); CheckCustomMutation(GSE_CALL);
		auto* map = manager->GetMap();
		if (!map || pos.x >= map->GetWidth() || pos.y >= map->GetHeight()) { GSE_ERROR(gse::EC.INVALID_CALL,"Casualty map changed"); }
		auto* def = manager->GetUnitDef(name); auto* tile = manager->GetMap()->GetTile(pos.x,pos.y);
		if (!def || Def::Serialize(def).ToString() != recipe || tile->units.contains(id) || tile->IsLocked()) {
			GSE_ERROR(gse::EC.INVALID_CALL, "Casualty definition or tile changed");
		}
		types::Buffer bytes(record);
		std::unique_ptr<Unit> unit(Deserialize(GSE_CALL, bytes, manager));
		std::unique_ptr<Def> decoded(unit->m_def); unit->m_def = def;
		manager->m_units.emplace(id, unit.get()); manager->QueueUnitUpdate(unit.get(), UnitManager::UUO_SPAWN);
		unit.release(); *used = true;
		return VALUE(gse::value::Undefined);
	});
}
}
