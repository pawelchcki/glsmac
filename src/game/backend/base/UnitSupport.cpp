#include "UnitSupport.h"
#include "Base.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "game/backend/unit/Def.h"
#include "gse/value/Array.h"
#include "gse/value/Object.h"
#include "gse/value/Int.h"

namespace game::backend::base {

gse::value::Object* Base::GetUnitSupport(GSE_CALLABLE) const {
	gse::value::array_elements_t roster;
	int chargeable = 0, police = 0, enhanced = 0;
	auto* player = m_owner->GetPlayer();
	const auto ratings = player->GetCurrentSocialRatings();
	const auto* manager = m_game->GetUM();
	if (manager) {
		for (const auto& [id, unit] : manager->GetUnits()) {
			if (unit->m_owner != m_owner) { continue; }
			const auto& definition = *unit->m_def;
			const auto* design = player->GetWorkshop().FindChoice(definition.m_id);
			const auto has_ability = [&definition, design](int ability) {
				return definition.abilities.Has(ability) || (design && (design->ability1 == ability || design->ability2 == ability));
			};
			if (unit->GetTerraformHome() == static_cast<int64_t>(m_id)) {
				roster.push_back(unit->Wrap(GSE_CALL));
				if (!unit->CanConvoy() && definition.m_id != "ProbeTeam" && !has_ability(16)) { ++chargeable; }
			}
			if (unit->GetTile() == m_tile && definition.GetCombat().kind != "civilian" &&
				definition.GetMovementType() == unit::MT_LAND && unit->m_health >= unit::Unit::MINIMUM_HEALTH_TO_KEEP) {
				++police;
				if (has_ability(22)) { ++enhanced; }
			}
		}
	}
	const int assigned = std::min(police, PoliceLimit(ratings[social::Police]));
	const int suppression = (assigned + std::min(assigned, enhanced)) * (ratings[social::Police] >= 3 ? 2 : 1);
	return VALUEEXT(gse::value::Object, GSE_CALL, {
		{"units", VALUE(gse::value::Array,, roster)},
		{"minerals", VALUE(gse::value::Int,, MineralSupport(ratings[social::Support], m_pops.size(), chargeable))},
		{"police", VALUE(gse::value::Int,, assigned)},
		{"suppression", VALUE(gse::value::Int,, suppression)},
	});
}

}
