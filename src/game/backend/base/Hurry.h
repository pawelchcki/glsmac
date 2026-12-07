#pragma once

#include <cstdint>
#include <stdexcept>

namespace game::backend::base {

enum class HurryKind { Unit,
					   Facility,
					   Project };

// Work in whole credits. Scaling a partial payment must truncate only after
// multiplying by the entire outstanding mineral balance.
inline int64_t HurryPrice( HurryKind kind, int64_t total, int64_t stored, int64_t row ) {
	if ( total <= stored || stored < 0 || total > 1000000000 || row < 1 || row > 1000000 ) {
		throw std::overflow_error( "Invalid hurry mineral balance" );
	}
	const auto missing = total - stored;
	if ( kind == HurryKind::Unit ) {
		const auto price = 4 * missing + missing * missing / 10;
		return stored ? price : 2 * price;
	}
	if ( kind == HurryKind::Facility ) { return missing * ( stored < row ? 4 : 2 ); }
	// The early-project premiums drop independently at one and four rows.
	const auto rate = 8 * ( stored < row ? 2 : 1 ) * ( stored < 4 * row ? 2 : 1 );
	return missing * rate;
}

inline int64_t HurryMinerals( int64_t payment, int64_t price, int64_t missing ) {
	if ( payment < 0 || price <= 0 || payment > price || missing <= 0 ) { throw std::invalid_argument( "Invalid hurry payment" ); }
	return static_cast< int64_t >( ( static_cast< __int128 >( payment ) * missing ) / price );
}

}// namespace game::backend::base
