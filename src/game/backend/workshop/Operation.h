#pragma once

#include <memory>
#include <string>
#include <vector>

#include "game/backend/base/ProductionState.h"

namespace game::backend {
namespace unit {
class Unit;
}

namespace workshop {

struct Request {
	int64_t owner, turn;
	std::string source, target;
	int64_t unit_id;// Zero requests the whole design.
};

struct Quote {
	std::string error;
	int64_t active = 0, in_production = 0, cost = 0, credits = 0;
};

struct RetiredUnitDeleter {
	void operator()( unit::Unit* unit ) const;
};

struct Operation {
	struct ChangedBase {
		size_t id;
		base::ProductionState before, after;
	};
	struct ChangedUnit {
		size_t id;
		std::string before_def;
		float movement;
		bool moved;
		std::string expected;
		std::unique_ptr< unit::Unit, RetiredUnitDeleter > retired;
	};
	Request request;
	std::string event_id;
	int64_t debit = 0;
	std::vector< ChangedBase > bases;
	std::vector< ChangedUnit > units;
};

}// namespace workshop
}// namespace game::backend
