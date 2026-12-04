#include "Policy.h"

#include <algorithm>
#include <numeric>

namespace game::backend::social {

const std::array< std::array< Model, 4 >, 4 > catalog = { {
	{ {
		{ "Frontier", "", {} },
		{ "Police State", "Doctrine: Loyalty", { 0, -2, 2, 0, 0, 2, 0, 0, 0, 0, 0 } },
		{ "Democratic", "Ethical Calculus", { 0, 2, -2, 0, 0, 0, 2, 0, 0, 0, 0 } },
		{ "Fundamentalist", "Secrets of the Human Brain", { 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, -2 } },
	} },
	{ {
		{ "Simple", "", {} },
		{ "Free Market", "Industrial Economics", { 2, 0, 0, 0, 0, -5, 0, -3, 0, 0, 0 } },
		{ "Planned", "Planetary Networks", { 0, -2, 0, 0, 0, 0, 2, 0, 0, 1, 0 } },
		{ "Green", "Centauri Empathy", { 0, 2, 0, 0, 0, 0, -2, 2, 0, 0, 0 } },
	} },
	{ {
		{ "Survival", "", {} },
		{ "Power", "Advanced Military Algorithms", { 0, 0, 2, 0, 2, 0, 0, 0, 0, -2, 0 } },
		{ "Knowledge", "Cyberethics", { 0, 1, 0, 0, 0, 0, 0, 0, -2, 0, 2 } },
		{ "Wealth", "Industrial Automation", { 1, 0, 0, 0, -2, 0, 0, 0, 0, 1, 0 } },
	} },
	{ {
		{ "None", "", {} },
		{ "Cybernetic", "Digital Sentience", { 0, 2, 0, 0, 0, -3, 0, 2, 0, 0, 2 } },
		{ "Eudaimonic", "Eudaimonia", { 2, 0, 0, 0, -2, 0, 2, 0, 0, 2, 0 } },
		{ "Thought Control", "The Will to Power", { 0, 0, -3, 0, 2, 2, 0, 0, 2, 0, 0 } },
	} },
} };

bool Valid( const Models& models ) {
	return std::all_of( models.begin(), models.end(), []( int model ) { return model >= 0 && model < 4; } );
}

bool Valid( const Allocation& allocation ) {
	return std::all_of( allocation.begin(), allocation.end(), []( int rate ) {
			   return rate >= 0 && rate <= 100 && rate % 10 == 0;
		   } )
		&& std::accumulate( allocation.begin(), allocation.end(), 0 ) == 100;
}

Ratings Totals( const Profile& profile, const Models& models ) {
	Ratings totals = profile.base;
	for ( size_t category = 0; category < models.size(); ++category ) {
		const auto& effects = catalog[ category ].at( models[ category ] ).modifiers;
		const auto bit = 1u << ( 4 * category + models[ category ] );
		for ( size_t factor = 0; factor < totals.size(); ++factor ) {
			auto effect = effects[ factor ];
			if ( effect < 0 ) {
				if ( profile.impunity & bit ) { effect = 0; }
				if ( profile.penalty & bit ) { effect *= 2; }
			}
			totals[ factor ] += effect;
		}
	}
	for ( size_t factor = 0; factor < totals.size(); ++factor ) {
		if ( totals[ factor ] < 0 ) {
			if ( profile.immunity[ factor ] ) { totals[ factor ] = 0; }
			else if ( profile.robust[ factor ] ) { totals[ factor ] /= 2; }
		}
	}
	return totals;
}

int AdditionalCost( const State& state, const Models& draft, const bool free_switch ) {
	int changes = 0;
	for ( size_t i = 0; i < draft.size(); ++i ) {
		if ( state.current[ i ] != draft[ i ] ) { ++changes; }
	}
	if ( free_switch || !changes ) { return 0; }
	// The observed paid change costs 24. Multiple categories use the sum of
	// single-category prices until a non-linear tariff is established.
	return int( std::max< int64_t >( 0, changes * 24 - state.paid ) );
}

void State::Activate( const int64_t turn ) {
	if ( submitted_turn > 0 && submitted_turn < turn ) {
		current = pending;
		paid = 0;
		submitted_turn = 0;
	}
}

}// namespace game::backend::social
