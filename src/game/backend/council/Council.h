#pragma once

#include "gse/Value.h"
#include "types/Buffer.h"
#include <array>
#include <cstdint>
#include <string>

namespace game::backend {
class Game;
}
namespace game::backend::council {

struct State {
	int64_t revision = 0, proposal = -1, governor = -1, convener = -1, outcome = 0, winner = -1;
	int64_t last_call = 0, climate_steps = 0;
	std::string phase = "idle";
	bool charter = true, trade = false, salvaged = false;
	std::array< int64_t, 10 > last_motion = {};
	std::array< int64_t, 7 > votes = {}, weights = {}, last_calls = {};
	std::array< bool, 7 > seated = {};
	void Validate() const;
};
class Council {
public:
	State state;
	struct Receipt {
		State previous;
		int64_t token = 0, turn = 0, diplomacy_revision = 0, terrain = 0;
		std::array< int64_t, 7 > energy = {};
		std::array< std::array< bool, 7 >, 7 > contacts_added = {};
		bool introduced = false;
	} receipt;
	int64_t next_token = 0;
	void Clear();
	types::Buffer Serialize() const;
	void Deserialize( types::Buffer buffer );
};
gse::Value* Wrap( GSE_CALLABLE, Council& council, Game& game );
}// namespace game::backend::council
