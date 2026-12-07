#pragma once

#include <cstdint>

namespace game::backend::rules {

// Checkbox order in the Classic setup form. Blind Research and Do or Die
// also have legacy accessors and wire fields.
enum class CustomRule {
	Transcendence,
	Conquest,
	DiplomaticVictory,
	EconomicVictory,
	CooperativeVictory,
	DoOrDie,
	LookFirst,
	TechStagnation,
	SpoilsOfWar,
	BlindResearch,
	IntenseRivalry,
	NoUnitySurvey,
	NoUnityScattering,
	NoRandomEvents,
	TimeWarp,
	IronMan,
	RandomPersonalities,
	RandomAgendas
};
constexpr int64_t RuleBit( CustomRule rule ) { return int64_t{ 1 } << static_cast< int >( rule ); }
constexpr int64_t STANDARD_RULES = 31 | RuleBit( CustomRule::BlindResearch ) | RuleBit( CustomRule::NoUnitySurvey );
constexpr int64_t ALL_RULES = ( 1 << 18 ) - 1;

}// namespace game::backend::rules
