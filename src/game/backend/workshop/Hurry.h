#pragma once

#include <cstdint>
#include <limits>
#include <stdexcept>

namespace game::backend::workshop {

// Full-payment unit quotes: 7 outstanding minerals cost 32 credits,
// 9 cost 44 and 15 cost 82 in the recorded city production dialogs.
inline int64_t UnitHurryPrice( int64_t missing ) {
	if ( missing <= 0 || missing > std::numeric_limits< int64_t >::max() / missing ) {
		throw std::out_of_range( "Unsupported unit hurry mineral balance" );
	}
	return 4 * missing + missing * missing / 10;
}

}// namespace game::backend::workshop
