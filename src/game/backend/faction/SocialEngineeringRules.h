#pragma once

#include <array>
#include <cstdint>
#include <optional>
#include <string_view>

namespace game::backend::faction {

enum class SocialFactor : int {
	Economy = 0,
	Effic = 1,
	Support = 2,
	Talent = 3,
	Morale = 4,
	Police = 5,
	Growth = 6,
	Planet = 7,
	Probe = 8,
	Industry = 9,
	Research = 10,
	Count = 11,
};

constexpr int kSocialFactorCount = static_cast< int >( SocialFactor::Count );
constexpr int kSocialCategoryCount = 4;
constexpr int kSocialModelsPerCategory = 4;

using SocialRatings = std::array< int, kSocialFactorCount >;
using SocialModels = std::array< int, kSocialCategoryCount >;

enum class StockFactionId : int {
	Gaians = 0,
	Hive = 1,
	Univ = 2,
	Morgan = 3,
	Spartans = 4,
	Believe = 5,
	Peace = 6,
	Cyborg = 7,
	Pirates = 8,
	Drone = 9,
	Angels = 10,
	Fungboy = 11,
	Caretake = 12,
	Usurper = 13,
	Count = 14,
};

constexpr int kStockFactionCount = static_cast< int >( StockFactionId::Count );

struct StockFactionProfile {
	std::string_view key;
	SocialRatings innate_ratings;
	uint32_t immunity_mask;// bit i -> immunity to negative total in SocialFactor i
	uint32_t impunity_mask;// bit (4 * category + model) -> ignore negative model modifiers
	bool is_alien;
};

constexpr uint32_t SocialFactorBit( const SocialFactor factor ) {
	return 1u << static_cast< int >( factor );
}

constexpr uint32_t SocialModelBit( const int category, const int model ) {
	return 1u << ( 4 * category + model );
}

// Stock SMACX social engineering model modifier matrix:
// [category][model][factor] in order:
//   Economy, Effic, Support, Talent, Morale, Police, Growth, Planet, Probe, Industry, Research
inline constexpr std::array< std::array< SocialRatings, kSocialModelsPerCategory >, kSocialCategoryCount >
	kStockSocialModelEffects = { {
		// Category 0: Politics (Frontier, Police State, Democratic, Fundamentalist)
		{ {
			{ 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },
			{ 0, -2, 2, 0, 0, 2, 0, 0, 0, 0, 0 },
			{ 0, 2, -2, 0, 0, 0, 2, 0, 0, 0, 0 },
			{ 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, -2 },
		} },
		// Category 1: Economics (Simple, Free Market, Planned, Green)
		{ {
			{ 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },
			{ 2, 0, 0, 0, 0, -5, 0, -3, 0, 0, 0 },
			{ 0, -2, 0, 0, 0, 0, 2, 0, 0, 1, 0 },
			{ 0, 2, 0, 0, 0, 0, -2, 2, 0, 0, 0 },
		} },
		// Category 2: Values (Survival, Power, Knowledge, Wealth)
		{ {
			{ 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },
			{ 0, 0, 2, 0, 2, 0, 0, 0, 0, -2, 0 },
			{ 0, 1, 0, 0, 0, 0, 0, 0, -2, 0, 2 },
			{ 1, 0, 0, 0, -2, 0, 0, 0, 0, 1, 0 },
		} },
		// Category 3: Future Society (None, Cybernetic, Eudaimonic, Thought Control)
		{ {
			{ 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },
			{ 0, 2, 0, 0, 0, -3, 0, 2, 0, 0, 2 },
			{ 2, 0, 0, 0, -2, 0, 2, 0, 0, 2, 0 },
			{ 0, 0, -3, 0, 2, 2, 0, 0, 2, 0, 0 },
		} },
	} };

// Stock 14 SMAC + SMAX faction profiles (7 original + 7 expansion).
inline constexpr std::array< StockFactionProfile, kStockFactionCount > kStockFactionProfiles = { {
	// Original 7 factions
	{ "gaians", { 0, 2, 0, 0, -1, -1, 0, 1, 0, 0, 0 }, 0u, 0u, false },
	{ "hive", { -2, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0 }, SocialFactorBit( SocialFactor::Effic ), 0u, false },
	{ "univ", { 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 2 }, 0u, 0u, false },
	{ "morgan", { 1, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0 }, 0u, 0u, false },
	{ "spartans", { 0, 0, 0, 0, 2, 1, 0, 0, 0, -1, 0 }, 0u, 0u, false },
	{ "believe", { 0, 0, 2, 0, 0, 0, 0, -1, 1, 0, -2 }, 0u, 0u, false },
	{ "peace", { 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0 }, 0u, 0u, false },
	// Expansion 7 factions
	{ "cyborg", { 0, 2, 0, 0, 0, 0, -1, 0, 0, 0, 2 }, 0u, SocialModelBit( 3, 1 ), false },
	{ "pirates", { 0, -1, 0, 0, 0, 0, -1, 0, 0, 0, 0 }, 0u, 0u, false },
	{ "drone", { 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, -2 }, 0u, 0u, false },
	{ "angels", { 0, 0, 0, 0, 0, -1, 0, 0, 2, 0, 0 }, 0u, 0u, false },
	{ "fungboy", { -1, 0, 0, 0, 0, 0, 0, 2, 0, -1, 0 }, 0u, 0u, false },
	{ "caretake", { 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0 }, 0u, 0u, true },
	{ "usurper", { 0, 0, 0, 0, 1, 0, 1, -1, 0, 0, 0 }, 0u, 0u, true },
} };

inline std::optional< StockFactionId > ParseStockFactionId( const std::string_view name ) {
	for ( int index = 0; index < kStockFactionCount; ++index ) {
		if ( kStockFactionProfiles[ index ].key == name ) {
			return static_cast< StockFactionId >( index );
		}
	}
	return std::nullopt;
}

inline const StockFactionProfile& StockFactionProfileFor( const StockFactionId faction ) {
	return kStockFactionProfiles[ static_cast< int >( faction ) ];
}

inline SocialRatings ComputeStockSocialRatings(
	const StockFactionId faction,
	const SocialModels& proposed ) {
	const auto& profile = StockFactionProfileFor( faction );
	SocialRatings totals = profile.innate_ratings;

	for ( int category = 0; category < kSocialCategoryCount; ++category ) {
		const int model = proposed[ category ];
		const auto& effects = kStockSocialModelEffects[ category ][ model ];
		const bool has_impunity = ( profile.impunity_mask & SocialModelBit( category, model ) ) != 0;
		for ( int factor = 0; factor < kSocialFactorCount; ++factor ) {
			int effect = effects[ factor ];
			if ( effect < 0 && has_impunity ) {
				effect = 0;
			}
			totals[ factor ] += effect;
		}
	}

	for ( int factor = 0; factor < kSocialFactorCount; ++factor ) {
		if ( totals[ factor ] < 0 && ( profile.immunity_mask & ( 1u << factor ) ) != 0 ) {
			totals[ factor ] = 0;
		}
	}

	return totals;
}

inline int ComputeSocialUpheavalCredits(
	const StockFactionId faction,
	const SocialModels& current,
	const SocialModels& proposed,
	const bool human,
	const int difficulty ) {
	int changes = 0;
	for ( int category = 0; category < kSocialCategoryCount; ++category ) {
		if ( current[ category ] != proposed[ category ] ) {
			++changes;
		}
	}
	if ( changes == 0 ) {
		return 0;
	}

	// Non-human controllers quote at Librarian (3) difficulty; human uses its
	// difficulty setting (0..5). Base cost scales as difficulty * (changes + 1)^3.
	const int effective_difficulty = human ? difficulty : 3;
	const int factor = changes + 1;
	int cost = effective_difficulty * factor * factor * factor;
	if ( StockFactionProfileFor( faction ).is_alien ) {
		cost += cost / 2;
	}
	return cost;
}

struct StockSocialInput {
	StockFactionId faction = StockFactionId::Gaians;
	SocialModels current = { 0, 0, 0, 0 };
	SocialModels proposed = { 0, 0, 0, 0 };
	bool human = true;
	int difficulty = 0;
};

struct StockSocialResult {
	SocialRatings innate_ratings = {};
	SocialRatings ratings = {};
	int upheaval_credits = 0;
};

inline StockSocialResult EvaluateStockSocial( const StockSocialInput& input ) {
	StockSocialResult result;
	result.innate_ratings = StockFactionProfileFor( input.faction ).innate_ratings;
	result.ratings = ComputeStockSocialRatings( input.faction, input.proposed );
	result.upheaval_credits = ComputeSocialUpheavalCredits(
		input.faction,
		input.current,
		input.proposed,
		input.human,
		input.difficulty );
	return result;
}

}// namespace game::backend::faction
