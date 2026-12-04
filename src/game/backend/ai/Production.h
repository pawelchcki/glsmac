#pragma once

#include <algorithm>
#include <string_view>

namespace game::backend::ai {

// The stock Citizen military completions cost 9/10/11 minerals per row
// with positive/neutral/negative INDUSTRY. The Transcend start has half
// the neutral row price. Intermediate AI discounts are campaign policy.
inline int DifficultyFactor( std::string_view difficulty, int rule ) {
	const int discount = difficulty == "Specialist" ? 1 : difficulty == "Talent" ? 2
		: difficulty == "Librarian"                                              ? 3
		: difficulty == "Thinker"                                                ? 4
		: difficulty == "Transcend"                                              ? 5
																				 : 0;
	return std::max( 1, ( rule * ( 10 - discount ) + 9 ) / 10 );
}

inline int MineralFactor( std::string_view difficulty, int rule, int industry ) {
	return ( DifficultyFactor( difficulty, rule ) * ( 10 - std::clamp( industry, -3, 5 ) ) + 9 ) / 10;
}

inline bool OpeningRetool( std::string_view faction, std::string_view previous, std::string_view project, std::string_view unit_name ) {
	if ( previous != "ColonyPod" ) { return false; }
	return ( faction == "HIVE" && project == "ScoutPatrol" ) || ( faction == "MORGANITES" && ( unit_name == "Synthmetal Garrison" || unit_name == "Synthmetal Sentinels" ) ) || ( faction == "SPARTANS" && unit_name == "Scout Rover" );
}

}// namespace game::backend::ai
