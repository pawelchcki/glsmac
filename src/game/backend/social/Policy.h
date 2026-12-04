#pragma once

#include <array>
#include <cstdint>
#include <string_view>

namespace game::backend::social {

enum Factor { Economy,
			  Efficiency,
			  Support,
			  Talent,
			  Morale,
			  Police,
			  Growth,
			  Planet,
			  Probe,
			  Industry,
			  Research,
			  FactorCount };
using Ratings = std::array< int, FactorCount >;
using Models = std::array< int, 4 >;
using Allocation = std::array< int, 3 >;
using Choices = std::array< std::array< bool, 4 >, 4 >;

struct Model {
	std::string_view name, technology;
	Ratings modifiers;
};
extern const std::array< std::array< Model, 4 >, 4 > catalog;

// Category/model coordinates in a faction's agenda and opposition.
struct Preference {
	int category = -1, model = -1;
	bool operator==( const Preference& ) const = default;
};

struct Profile {
	Ratings base = {};
	std::array< bool, FactorCount > immunity = {}, robust = {};
	uint16_t impunity = 0, penalty = 0;
	Preference agenda, opposition;
	bool operator==( const Profile& ) const = default;
};

struct State {
	Models current = {}, pending = {};
	Allocation allocation = { 50, 0, 50 };
	int64_t paid = 0, submitted_turn = 0;
	bool operator==( const State& ) const = default;
	void Activate( int64_t turn );
};

bool Valid( const Models& models );
bool Valid( const Allocation& allocation );
Ratings Totals( const Profile& profile, const Models& models );
int AdditionalCost( const State& state, const Models& draft, bool free_switch );

}// namespace game::backend::social
