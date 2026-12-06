#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <span>

namespace game::backend::ecology {

enum EcoTileItemBit : uint32_t {
	kEcoItemRoad = 1u << 0,
	kEcoItemMagtube = 1u << 1,
	kEcoItemMine = 1u << 2,
	kEcoItemSolar = 1u << 3,
	kEcoItemFarm = 1u << 4,
	kEcoItemSoilEnricher = 1u << 5,
	kEcoItemForest = 1u << 6,
	kEcoItemCondenser = 1u << 7,
	kEcoItemEchelonMirror = 1u << 8,
	kEcoItemThermalBorehole = 1u << 9,
};

struct EcoFacilities {
	bool tree_farm = false;
	bool hybrid_forest = false;
	bool robotic_assembly_plant = false;
	bool nanoreplicator = false;
	bool quantum_converter = false;
	bool genejack_factory = false;
	bool centauri_preserve = false;
	bool temple_of_planet = false;
};

struct EcoTile {
	int slot = 0;
	bool worked = false;
	uint32_t items = 0;
};

struct BaseEcoDamageInput {
	int minerals = 0;
	int clean_mineral_modifier = 0;
	int planet = 0;
	int difficulty = 3;
	int native_life = 1;
	int tech_ranking = 0;
	int transcendent_techs = 0;
	int convoy_in = 0;
	int convoy_out = 0;
	int unit_upkeep = 0;
	EcoFacilities facilities = {};
	std::span< const EcoTile > tiles = {};
};

struct BaseEcoDamageResult {
	int terraform_weight = 0;
	int mineral_intake = 0;
	int mineral_consumption = 0;
	int mineral_inefficiency = 0;
	int mineral_surplus = 0;
	int final_mineral_surplus = 0;
	int eco_damage = 0;
};

// Compute signed terraforming weight over the 21-square base radius.
// Having both Tree Farm and Hybrid Forest eliminates terraforming eco-weight.
// Having exactly one halves each tile's contribution (truncating toward zero).
inline int ComputeTerraformWeight(
	const EcoFacilities& facilities,
	const std::span< const EcoTile > tiles ) {
	if ( facilities.tree_farm && facilities.hybrid_forest ) {
		return 0;
	}
	const bool half_terraform = facilities.tree_farm || facilities.hybrid_forest;
	constexpr uint32_t kNonForestMask =
		kEcoItemRoad | kEcoItemMagtube | kEcoItemMine | kEcoItemSolar | kEcoItemFarm | kEcoItemSoilEnricher | kEcoItemCondenser | kEcoItemEchelonMirror | kEcoItemThermalBorehole;

	int total = 0;
	for ( const auto& tile : tiles ) {
		const int basic_count = std::popcount( tile.items & kNonForestMask );
		int weight = basic_count * ( tile.worked ? 2 : 1 );
		if ( tile.items & kEcoItemCondenser ) {
			weight += 4;
		}
		if ( tile.items & kEcoItemEchelonMirror ) {
			weight += 6;
		}
		if ( tile.items & kEcoItemThermalBorehole ) {
			weight += 8;
		}
		if ( tile.items & kEcoItemForest ) {
			weight -= 1;
		}
		if ( half_terraform ) {
			weight /= 2;
		}
		total += weight;
	}
	return total;
}

inline BaseEcoDamageResult EvaluateBaseEcoDamage( const BaseEcoDamageInput& input ) {
	static constexpr std::array< int, 6 > kDifficultyFactors = { 2, 3, 3, 3, 5, 5 };

	BaseEcoDamageResult result;
	result.terraform_weight = ComputeTerraformWeight( input.facilities, input.tiles );

	const int base_minerals = input.minerals + input.convoy_in;
	const int mineral_halves = 2
		+ static_cast< int >( input.facilities.robotic_assembly_plant )
		+ static_cast< int >( input.facilities.nanoreplicator )
		+ static_cast< int >( input.facilities.quantum_converter )
		+ static_cast< int >( input.facilities.genejack_factory );

	result.mineral_intake = ( base_minerals * mineral_halves ) / 2;
	result.mineral_consumption = input.convoy_out + input.unit_upkeep;
	result.mineral_inefficiency = 0;
	result.mineral_surplus = result.mineral_intake - result.mineral_consumption;
	result.final_mineral_surplus = result.mineral_surplus;

	const int clean_limit = 16 + input.clean_mineral_modifier;
	const int eco_divisor = 1
		+ static_cast< int >( input.facilities.centauri_preserve )
		+ static_cast< int >( input.facilities.temple_of_planet )
		+ static_cast< int >( input.facilities.nanoreplicator );

	// Arithmetic right shift (floor division by 8) matches signed terraforming
	// offset, including negative weights from forests. Clean-mineral capacity
	// offsets terraforming damage first; any remaining capacity offsets mineral
	// intake before facility division, while residual terraforming damage is
	// not divided by eco-facilities.
	const int terraform_damage = result.terraform_weight >> 3;
	const int residual_terraform = std::max( 0, terraform_damage - clean_limit );
	const int remaining_clean = std::max( 0, clean_limit - terraform_damage );
	const int mineral_damage = std::max( 0, result.mineral_intake - remaining_clean ) / eco_divisor;
	const int combined_damage = residual_terraform + mineral_damage;

	const int clamped_planet = std::max( -3, input.planet );
	const int planet_factor = std::max( 1, 3 - clamped_planet );
	const int difficulty_factor = kDifficultyFactors[ std::clamp( input.difficulty, 0, 5 ) ];
	const int native_life_factor = input.native_life + 1;
	const int tech_factor = input.tech_ranking - input.transcendent_techs;

	const int64_t numerator =
		static_cast< int64_t >( combined_damage )
		* planet_factor
		* native_life_factor
		* difficulty_factor
		* tech_factor;
	result.eco_damage = static_cast< int >( ( numerator + 300 ) / 600 );
	return result;
}

}// namespace game::backend::ecology
