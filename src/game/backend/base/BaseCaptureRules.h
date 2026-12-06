#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <span>
#include <vector>

namespace game::backend::base {

enum class CaptureObjectiveMode : int {
	None = 0,
	MarkedBase = 1,
	AllBases = 2,
	ProjectBases = 3,
};

struct BaseCaptureInput {
	int population = 1;
	std::span< const int > other_base_pops = {};
	int defender_credits = 0;
	int captor_credits = 0;
	int market_reserve = 0;
	int market_deadline = 0;
	std::span< const int > facilities = {};
	uint32_t rng_seed = 0;
	bool visible = false;
	bool probe = false;
	bool recapture = false;
	CaptureObjectiveMode objective = CaptureObjectiveMode::None;
	bool host_project = false;
	bool protected_home = false;
	int shared_techs = 0;
	int defender_only_techs = 0;
	bool spoils_of_war = false;
	bool faction_techsteal = false;
	bool follow_acquisition = false;
	int current_turn = 50;
};

struct CapturedBaseSnapshot {
	int x = 0;
	int y = 0;
	int owner = 0;
	int former_owner = 0;
	int population = 0;
	int assimilation_turns = 0;
	int nerve_staple_turns = 0;
	std::vector< int > facilities = {};
};

struct CaptureTechPickerRequest {
	int captor = 1;
	int mode = 0;
	int source = 2;
};

struct CaptureTechAcquisitionResult {
	int captor = 1;
	int selected = 9999;
	int source = 2;
	int tech_77_owners = 0;
	int tech_77_source = 0;
};

struct BaseCaptureResult {
	int energy_quote = 0;
	int defender_credits = 0;
	int captor_credits = 0;
	int market_reserve = 0;
	int market_deadline = 0;
	int captor_bases = 0;
	int defender_bases = 0;
	int genome_project_base = -1;
	int merchant_exchange_base = -1;
	int captor_research = 13;
	std::optional< CaptureTechPickerRequest > tech_picker = std::nullopt;
	std::optional< CaptureTechAcquisitionResult > acquisition = std::nullopt;
	std::vector< CapturedBaseSnapshot > bases = {};
};

inline int ComputeCaptureEnergyPlunderQuote(
	const int defender_credits,
	const int target_population,
	const int total_defender_population ) {
	if ( defender_credits <= 0 ) {
		return 0;
	}
	return static_cast< int >(
		( static_cast< int64_t >( defender_credits ) * target_population )
		/ ( total_defender_population + 1 ) );
}

inline int NextCaptureCrtRand( uint32_t& seed ) {
	seed = seed * 214013u + 2531011u;
	return static_cast< int >( ( seed >> 16 ) & 0x7FFFu );
}

inline BaseCaptureResult EvaluateBaseCapture( const BaseCaptureInput& input ) {
	constexpr int kFacilityHeadquarters = 1;
	constexpr int kFacilityChildrensCreche = 3;
	constexpr int kFacilityPerimeterDefense = 6;
	constexpr int kFacilityPunishmentSphere = 26;
	constexpr int kMaxOrdinaryFacilityId = 41;
	constexpr int kHqRelocationCost = 1000;
	constexpr int kCaptorFaction = 1;
	constexpr int kDefenderFaction = 2;
	constexpr int kInitialCaptorResearch = 13;

	BaseCaptureResult result;

	int total_defender_pop = input.population;
	for ( const int other_pop : input.other_base_pops ) {
		total_defender_pop += other_pop;
	}

	result.energy_quote = ComputeCaptureEnergyPlunderQuote(
		input.defender_credits,
		input.population,
		total_defender_pop );

	const int initial_defender_credits = input.defender_credits;
	result.defender_credits = input.defender_credits - result.energy_quote;
	result.captor_credits = input.captor_credits + result.energy_quote;
	result.market_reserve = input.market_reserve;
	result.market_deadline = input.market_deadline;

	std::array< bool, kMaxOrdinaryFacilityId + 1 > installed = {};
	for ( const int fid : input.facilities ) {
		if ( fid >= 1 && fid <= kMaxOrdinaryFacilityId ) {
			installed[ static_cast< size_t >( fid ) ] = true;
		}
	}

	std::vector< std::vector< int > > other_facilities( input.other_base_pops.size() );
	if ( installed[ kFacilityHeadquarters ] ) {
		if ( !input.other_base_pops.empty() && initial_defender_credits >= kHqRelocationCost ) {
			size_t best_idx = 0;
			for ( size_t i = 1; i < input.other_base_pops.size(); ++i ) {
				if ( input.other_base_pops[ i ] > input.other_base_pops[ best_idx ] ) {
					best_idx = i;
				}
			}
			other_facilities[ best_idx ].push_back( kFacilityHeadquarters );
			result.defender_credits -= kHqRelocationCost;
		}
		else if ( result.market_deadline > input.current_turn && result.market_reserve > 0 ) {
			const int captor_share = result.market_reserve / 2;
			result.captor_credits += captor_share;
			result.defender_credits += result.market_reserve - captor_share;
			result.market_reserve = 0;
			result.market_deadline = 0;
		}
	}
	result.defender_credits = std::max( 0, result.defender_credits );

	const bool is_objective =
		input.objective == CaptureObjectiveMode::AllBases
		|| input.objective == CaptureObjectiveMode::MarkedBase
		|| ( input.objective == CaptureObjectiveMode::ProjectBases && input.host_project );

	bool destroyed = false;
	int new_population = input.population;
	if ( !input.probe && !input.recapture && !input.protected_home && !is_objective ) {
		if ( input.population > 1 ) {
			new_population = input.population - 1;
		}
		else if ( input.visible ) {
			destroyed = true;
			new_population = 0;
		}
	}

	uint32_t seed = input.rng_seed;
	std::vector< int > surviving_facilities;
	if ( !destroyed ) {
		if ( input.recapture ) {
			for ( const int fid : input.facilities ) {
				if ( fid != kFacilityHeadquarters ) {
					surviving_facilities.push_back( fid );
				}
			}
		}
		else if ( input.probe ) {
			for ( const int fid : input.facilities ) {
				if ( fid != kFacilityHeadquarters
					 && fid != kFacilityChildrensCreche
					 && fid != kFacilityPerimeterDefense ) {
					surviving_facilities.push_back( fid );
				}
			}
		}
		else {
			for ( int fid = 1; fid <= kMaxOrdinaryFacilityId; ++fid ) {
				if ( fid == kFacilityPunishmentSphere ) {
					if ( installed[ static_cast< size_t >( fid ) ] ) {
						surviving_facilities.push_back( fid );
					}
					continue;
				}
				const int draw = NextCaptureCrtRand( seed );
				if ( !installed[ static_cast< size_t >( fid ) ] ) {
					continue;
				}
				if ( fid == kFacilityHeadquarters
					 || fid == kFacilityChildrensCreche
					 || fid == kFacilityPerimeterDefense ) {
					continue;
				}
				if ( draw % 3 != 0 ) {
					surviving_facilities.push_back( fid );
				}
			}
		}
	}

	static constexpr std::array< std::pair< int, int >, 2 > kOtherBaseCoords = { {
		{ 2, 2 },
		{ 10, 4 },
	} };

	if ( !destroyed ) {
		CapturedBaseSnapshot target;
		target.x = 6;
		target.y = 4;
		target.owner = kCaptorFaction;
		target.former_owner = input.recapture ? kCaptorFaction : kDefenderFaction;
		target.population = new_population;
		target.assimilation_turns = input.recapture ? 0 : 50;
		target.nerve_staple_turns = 0;
		target.facilities = std::move( surviving_facilities );
		result.bases.push_back( std::move( target ) );
	}

	for ( size_t i = 0; i < input.other_base_pops.size(); ++i ) {
		CapturedBaseSnapshot other;
		other.x = kOtherBaseCoords[ i ].first;
		other.y = kOtherBaseCoords[ i ].second;
		other.owner = kDefenderFaction;
		other.former_owner = kDefenderFaction;
		other.population = input.other_base_pops[ i ];
		other.assimilation_turns = 0;
		other.nerve_staple_turns = 0;
		other.facilities = std::move( other_facilities[ i ] );
		result.bases.push_back( std::move( other ) );
	}

	CapturedBaseSnapshot captor_hq;
	captor_hq.x = 12;
	captor_hq.y = 2;
	captor_hq.owner = kCaptorFaction;
	captor_hq.former_owner = kCaptorFaction;
	captor_hq.population = 8;
	captor_hq.assimilation_turns = 0;
	captor_hq.nerve_staple_turns = 0;
	captor_hq.facilities = { kFacilityHeadquarters };
	result.bases.push_back( std::move( captor_hq ) );

	result.captor_bases = destroyed ? 1 : 2;
	result.defender_bases = static_cast< int >( input.other_base_pops.size() );
	result.genome_project_base = input.host_project ? ( destroyed ? -2 : 0 ) : -1;
	result.merchant_exchange_base = static_cast< int >( result.bases.size() ) - 1;

	result.captor_research = kInitialCaptorResearch;
	if ( input.spoils_of_war || input.faction_techsteal ) {
		result.tech_picker = CaptureTechPickerRequest{ kCaptorFaction, 0, kDefenderFaction };
		if ( input.follow_acquisition ) {
			CaptureTechAcquisitionResult acq;
			acq.captor = kCaptorFaction;
			acq.source = kDefenderFaction;
			if ( input.defender_only_techs > 0 ) {
				acq.selected = 77;
				acq.tech_77_owners = ( 1 << kCaptorFaction ) | ( 1 << kDefenderFaction );
				acq.tech_77_source = kDefenderFaction;
			}
			else {
				acq.selected = 9999;
				acq.tech_77_owners = 0;
				acq.tech_77_source = 0;
			}
			result.acquisition = acq;
		}
	}
	else {
		const int tech_ranking = 2 * input.shared_techs;
		const int64_t bonus =
			( static_cast< int64_t >( new_population + 1 )
			  * input.defender_only_techs
			  * ( tech_ranking + 3 ) )
			/ 8;
		result.captor_research += static_cast< int >( bonus );
	}

	return result;
}

}// namespace game::backend::base
