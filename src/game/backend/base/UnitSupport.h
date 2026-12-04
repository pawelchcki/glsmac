#pragma once

#include <algorithm>
#include <cstddef>

namespace game::backend::unit {
class Unit;
}

namespace game::backend::base {

bool RequiresMineralSupport( const unit::Unit& unit );

inline int FreeSupport( int rating, int population ) {
	if ( rating >= 3 ) { return std::max( 4, population ); }
	if ( rating <= -3 ) { return 0; }
	return rating == 2 ? 4 : ( rating >= 0 ? 2 : 1 );
}

inline int MineralSupport( int rating, int population, int chargeable ) {
	return std::max( 0, chargeable - FreeSupport( rating, population ) ) * ( rating <= -3 ? 2 : 1 );
}

inline int PoliceLimit( int rating ) {
	if ( rating < -1 ) { return 0; }
	return std::clamp( rating + 1, 1, 3 );
}

}// namespace game::backend::base
