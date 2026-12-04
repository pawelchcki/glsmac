#pragma once

#include <cstdint>

namespace game::backend::base {

struct Governor {
	static constexpr int64_t initial_flags = 192;
	static constexpr int64_t initial_options = 262137;
	int64_t flags = initial_flags;
	int64_t options = initial_options;

	bool IsValid() const {
		return flags >= 0 && ( flags & ~207LL ) == 0 && options >= 0 && options < ( 1 << 19 ) && bool( flags & 128 ) == bool( options & 1 );
	}
};

}// namespace game::backend::base
