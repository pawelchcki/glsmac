#pragma once

#include "gse/Value.h"
#include "types/Buffer.h"
#include <array>
#include <map>
#include <set>

namespace game::backend {
class Game;
}
namespace game::backend::victory {

struct Result {
	std::string kind;
	int64_t winner = -1;
	int64_t turn = 0;
};
struct Scenario {
	int64_t owner = -1, enemy = -1;
	int64_t final_year = 2600, required_objectives = 9999, points_per_objective = 0, victory_bonus = 0, initial_objectives = 0;
	bool cooperative = true, cheated = false;
	std::set< size_t > target_bases;
	std::map< size_t, int64_t > awards;
};
class State {
public:
	struct Market {
		int64_t deadline = 0, stake = 0;
	};
	std::array< Market, 7 > markets{};
	Scenario scenario;
	Result ending;
	bool continued = false;
	int64_t Objectives( Game& game ) const;
	Result Current( Game& game ) const;
	void Advance( Game& game );
	types::Buffer Serialize() const;
	void Deserialize( types::Buffer buf );
	gse::Value* Wrap( GSE_CALLABLE, Game& game );
};
}// namespace game::backend::victory
