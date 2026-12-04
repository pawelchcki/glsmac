#pragma once

#include "game/backend/State.h"

namespace game::backend::turn {

// The stock two-player scenario assigns the seats in faction order.
inline void StartDogpile( GSE_CALLABLE, State& state ) {
	auto& map = state.m_settings.global.map;
	map.type = settings::MapSettings::MT_CUSTOM;
	map.size_x = 64;
	map.size_y = 64;
	map.preset_level = settings::MapSettings::CUSTOM_SIZE;
	state.AddHotseatPlayers( GSE_CALL, "HIVE", "Yang", "SPARTANS", "Santiago" );
	state.m_stock_scenario = "dogpile";
}

}// namespace game::backend::turn
