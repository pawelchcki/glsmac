#pragma once

#include <algorithm>
#include <cstdint>
#include <span>

namespace game {
namespace backend {
namespace map {

enum class TileSurface {
	Bare,
	Fungus,
	Monolith,
	Base,
	Road,
	Farm,
	Mine,
	RoadMine,
	FarmMine,
	RoadFarmMine,
	Solar,
	FarmSolar,
	Forest,
	FarmSoil,
	FarmCondenser,
	FarmSoilCondenser,
	Borehole,
	Mirror,
	Kelp,
	Platform,
	Tidal,
	KelpPlatform,
	KelpTidal,
};

enum class TileBonus {
	None = 0,
	Nutrient = 1,
	Mineral = 2,
	Energy = 3,
};

enum class TileLandmark {
	None,
	Crater,
	Volcano,
	Jungle,
	Uranium,
	Sargasso,
	Ruins,
	Dunes,
	Freshwater,
	Mesa,
	Canyon,
	Geothermal,
	Ridge,
	BoreholeCluster,
	Nexus,
	Unity,
	Fossil,
};

enum class ContextBaseFacilities {
	None,
	Hq,
	Tanks,
	HqTanks,
	Forest,// Tree Farm + Hybrid Forest
	Sea,   // Aquafarm + Subsea Trunkline + Thermocline Transducer
};

struct ResourceTriple {
	int nutrients = 0;
	int minerals = 0;
	int energy = 0;
};

struct TileYieldQuery {
	int altitude = 3; // 0..2 ocean (0..1 deep, 2 shelf), 3..7 land
	int rainfall = 0; // 0..2 land climate (arid/moist/rainy)
	int rockiness = 0;// 0..2 land rockiness (flat/rolling/rocky)
	TileSurface surface = TileSurface::Bare;
	TileBonus bonus = TileBonus::None;
	bool river = false;
	TileLandmark landmark = TileLandmark::None;
	int landmark_code = 0;// 0..20
	bool landmark_disabled = false;
	std::span< const int > techs;
	int planet = 0; // -4..4
	int economy = 0;// -3..5
	ContextBaseFacilities facilities = ContextBaseFacilities::None;
	int mirror_neighbors = 0;// 0..3
	bool manifold_project = false;
};

struct TileYieldResult {
	int bonus_type = 0;
	ResourceTriple fungus_potential;
	ResourceTriple yields;
	ResourceTriple reduction;
	int base_energy_cache = 0;
};

namespace detail {

inline bool HasTechSlot( std::span< const int > techs, int slot ) {
	for ( const int owned : techs ) {
		if ( owned == slot ) {
			return true;
		}
	}
	return false;
}

inline void ApplyResourceCap( int& value, int& reduction, bool cap_lifted, bool is_bonus, bool bypass = false ) {
	if ( !cap_lifted && !is_bonus && !bypass && value > 2 ) {
		reduction += value - 2;
		value = 2;
	}
}

}// namespace detail

// Evaluate tile bonus classification, faction fungus tech potential, worked
// nutrient/mineral/energy yields, cap/roadless reduction accumulators, and
// base-center energy cache.
inline TileYieldResult EvaluateTileYields( const TileYieldQuery& q ) {
	TileYieldResult result;
	const bool is_sea = q.altitude < 3;
	const bool is_deep_ocean = q.altitude < 2;

	// 1. Tile bonus classifier (explicit markers ignored in deep ocean).
	result.bonus_type = is_deep_ocean ? 0 : static_cast< int >( q.bonus );

	// 2. Technology-effects fungus potential recomputation.
	for ( const int slot : q.techs ) {
		if ( slot == 6 || slot == 63 ) {
			result.fungus_potential.nutrients += 1;
		}
		if ( slot == 56 || slot == 57 || slot == 74 ) {
			result.fungus_potential.minerals += 1;
		}
		if ( slot == 28 || slot == 47 || slot == 64 ) {
			result.fungus_potential.energy += 1;
		}
	}

	const bool cap_n_lifted = detail::HasTechSlot( q.techs, 49 );// Gene Splicing
	const bool cap_m_lifted = detail::HasTechSlot( q.techs, 60 );// Ecological Engineering
	const bool cap_e_lifted = detail::HasTechSlot( q.techs, 59 );// Environmental Economics
	const bool adv_eco_eng = detail::HasTechSlot( q.techs, 62 ); // Advanced Ecological Engineering

	const bool has_hq = q.facilities == ContextBaseFacilities::Hq || q.facilities == ContextBaseFacilities::HqTanks;
	const bool has_tanks = q.facilities == ContextBaseFacilities::Tanks || q.facilities == ContextBaseFacilities::HqTanks;
	const bool has_forest_fac = q.facilities == ContextBaseFacilities::Forest;
	const bool has_sea_fac = q.facilities == ContextBaseFacilities::Sea;

	// Landmark bonuses.
	int lm_n = 0;
	int lm_m = 0;
	int lm_e = 0;
	if ( q.landmark == TileLandmark::Freshwater && is_sea ) {
		lm_n += 1;// Freshwater Sea ignores the landmark disable bit.
	}
	if ( !q.landmark_disabled ) {
		switch ( q.landmark ) {
			case TileLandmark::Crater:
				if ( q.landmark_code < 9 ) {
					lm_m += 1;
				}
				break;
			case TileLandmark::Volcano:
				if ( q.landmark_code < 9 ) {
					lm_m += 1;
					lm_e += 1;
				}
				break;
			case TileLandmark::Jungle:
				if ( !is_sea ) {
					lm_n += 1;
				}
				break;
			case TileLandmark::Uranium:
			case TileLandmark::Geothermal:
			case TileLandmark::Ridge:
				lm_e += 1;
				break;
			case TileLandmark::Canyon:
				lm_m += 1;
				break;
			case TileLandmark::Fossil:
				if ( q.landmark_code < 6 ) {
					lm_m += 1;
				}
				break;
			default:
				break;
		}
	}

	const bool is_fungus = q.surface == TileSurface::Fungus && !is_deep_ocean;
	const bool is_monolith = q.surface == TileSurface::Monolith;
	const bool is_base = q.surface == TileSurface::Base;
	const bool is_borehole = q.surface == TileSurface::Borehole;
	const bool is_forest = q.surface == TileSurface::Forest;

	const bool has_farm = q.surface == TileSurface::Farm
		|| q.surface == TileSurface::FarmMine
		|| q.surface == TileSurface::RoadFarmMine
		|| q.surface == TileSurface::FarmSolar
		|| q.surface == TileSurface::FarmSoil
		|| q.surface == TileSurface::FarmCondenser
		|| q.surface == TileSurface::FarmSoilCondenser;
	const bool has_mine = q.surface == TileSurface::Mine
		|| q.surface == TileSurface::RoadMine
		|| q.surface == TileSurface::FarmMine
		|| q.surface == TileSurface::RoadFarmMine;
	const bool has_road = q.surface == TileSurface::Road
		|| q.surface == TileSurface::RoadMine
		|| q.surface == TileSurface::RoadFarmMine;
	const bool has_soil = q.surface == TileSurface::FarmSoil
		|| q.surface == TileSurface::FarmSoilCondenser;
	const bool has_condenser = q.surface == TileSurface::FarmCondenser
		|| q.surface == TileSurface::FarmSoilCondenser;
	const bool has_solar = q.surface == TileSurface::Solar
		|| q.surface == TileSurface::FarmSolar
		|| q.surface == TileSurface::Mirror;
	const bool has_kelp = q.surface == TileSurface::Kelp
		|| q.surface == TileSurface::KelpPlatform
		|| q.surface == TileSurface::KelpTidal;
	const bool has_platform = q.surface == TileSurface::Platform
		|| q.surface == TileSurface::KelpPlatform;
	const bool has_tidal = q.surface == TileSurface::Tidal
		|| q.surface == TileSurface::KelpTidal;

	const int planet_penalty = std::min( 0, q.planet );

	// ---- Nutrients (crop_yield) ----
	int n = 0;
	int red_n = 0;
	if ( is_base ) {
		n = 2 + ( has_tanks ? 1 : 0 ) + ( result.bonus_type == 1 ? 2 : 0 ) + lm_n;
	}
	else if ( is_monolith ) {
		n = 2 + ( result.bonus_type == 1 ? 2 : 0 );
		if ( q.manifold_project && q.planet >= 1 ) {
			n += 1;
		}
		detail::ApplyResourceCap( n, red_n, cap_n_lifted, result.bonus_type == 1 );
	}
	else if ( is_fungus ) {
		n = std::max( 0, result.fungus_potential.nutrients + planet_penalty );
		if ( q.manifold_project && q.planet >= 1 ) {
			n += 1;
		}
	}
	else if ( is_borehole ) {
		n = 0;
	}
	else if ( is_forest ) {
		n = 1 + ( has_forest_fac ? 2 : 0 ) + ( result.bonus_type == 1 ? 2 : 0 ) + lm_n;
		detail::ApplyResourceCap( n, red_n, cap_n_lifted, result.bonus_type == 1 );
	}
	else if ( is_sea ) {
		n = 1;
		if ( has_kelp ) {
			n += 2;
			if ( has_sea_fac ) {
				n += 1;
			}
		}
		if ( result.bonus_type == 1 ) {
			n += 2;
		}
		n += lm_n;
		if ( has_platform && n > 1 ) {
			n -= 1;
		}
		detail::ApplyResourceCap( n, red_n, cap_n_lifted, result.bonus_type == 1 );
	}
	else {
		if ( q.rockiness == 2 ) {
			n = 0;
		}
		else {
			n = q.rainfall + ( has_farm ? 1 : 0 );
		}
		if ( result.bonus_type == 1 ) {
			n += 2;
		}
		n += lm_n;
		if ( has_mine && n > 1 ) {
			n -= 1;
		}
		if ( has_condenser ) {
			n = ( n * 3 ) / 2;
		}
		if ( has_soil ) {
			n = ( n * 3 ) / 2;
		}
		detail::ApplyResourceCap( n, red_n, cap_n_lifted, result.bonus_type == 1, has_condenser );
	}

	// ---- Minerals (mine_yield) ----
	int m = 0;
	int red_m = 0;
	if ( is_base ) {
		m = 1 + ( has_tanks ? 1 : 0 ) + ( result.bonus_type == 2 ? 2 : 0 ) + lm_m;
	}
	else if ( is_monolith ) {
		m = 2 + ( result.bonus_type == 2 ? 2 : 0 );
		if ( q.manifold_project && q.planet >= 2 ) {
			m += 1;
		}
		detail::ApplyResourceCap( m, red_m, cap_m_lifted, result.bonus_type == 2 );
	}
	else if ( is_fungus ) {
		m = std::max( 0, result.fungus_potential.minerals + planet_penalty );
		if ( q.manifold_project && q.planet >= 2 ) {
			m += 1;
		}
	}
	else if ( is_borehole ) {
		m = 6 + ( result.bonus_type == 2 ? 2 : 0 ) + lm_m;
		detail::ApplyResourceCap( m, red_m, cap_m_lifted, result.bonus_type == 2 );
	}
	else if ( is_forest ) {
		m = 2 + ( result.bonus_type == 2 ? 2 : 0 ) + lm_m;
		detail::ApplyResourceCap( m, red_m, cap_m_lifted, result.bonus_type == 2 );
	}
	else if ( is_sea ) {
		m = 0;
		if ( has_platform ) {
			m += 1 + ( adv_eco_eng ? 1 : 0 ) + ( has_sea_fac ? 1 : 0 );
		}
		if ( result.bonus_type == 2 ) {
			m += 2;
		}
		m += lm_m;
		detail::ApplyResourceCap( m, red_m, cap_m_lifted, result.bonus_type == 2 );
	}
	else {
		m = ( q.rockiness == 0 ) ? 0 : 1;
		if ( result.bonus_type == 2 ) {
			m += 2;
		}
		m += lm_m;
		if ( has_mine ) {
			int inc = 1 + ( q.rockiness == 2 ? 2 : 0 ) + ( ( result.bonus_type == 2 || lm_m > 0 ) ? 1 : 0 );
			if ( !has_road && inc > 1 ) {
				const int penalty = inc / 2;
				inc -= penalty;
				red_m += penalty;
			}
			m += inc;
		}
		detail::ApplyResourceCap( m, red_m, cap_m_lifted, result.bonus_type == 2 );
	}

	// ---- Energy (energy_yield) ----
	int e = 0;
	int red_e = 0;
	int base_energy_cache = 0;
	if ( is_base ) {
		e = 1 + ( has_tanks ? 1 : 0 ) + ( has_hq ? 1 : 0 )
			+ ( ( q.river && !is_sea ) ? 1 : 0 )
			+ ( result.bonus_type == 3 ? 2 : 0 )
			+ lm_e;
		if ( q.economy <= -3 ) {
			e -= 2;
		}
		else if ( q.economy == -2 ) {
			e -= 1;
		}
		else if ( q.economy == 1 || q.economy == 2 ) {
			e += 1;
		}
		else if ( q.economy == 3 ) {
			e += 3;
		}
		else if ( q.economy >= 4 ) {
			e += 5;
		}
		e = std::max( 0, e );
		base_energy_cache = e;
	}
	else {
		if ( is_fungus ) {
			e = std::max( 0, result.fungus_potential.energy + planet_penalty );
			if ( q.manifold_project ) {
				if ( q.planet >= 0 ) {
					e += 1;
				}
				if ( q.planet >= 3 ) {
					e += 1;
				}
			}
		}
		else {
			if ( is_monolith ) {
				e = 2 + ( ( q.river && !is_sea ) ? 1 : 0 ) + ( result.bonus_type == 3 ? 2 : 0 ) + lm_e;
				if ( q.manifold_project ) {
					if ( q.planet >= 0 ) {
						e += 1;
					}
					if ( q.planet >= 3 ) {
						e += 1;
					}
				}
			}
			else if ( is_borehole ) {
				e = 6 + ( ( q.river && !is_sea ) ? 1 : 0 ) + ( result.bonus_type == 3 ? 2 : 0 ) + lm_e;
			}
			else if ( is_forest ) {
				e = 1 + ( has_forest_fac ? 1 : 0 ) + ( q.river ? 1 : 0 ) + ( result.bonus_type == 3 ? 2 : 0 ) + lm_e;
			}
			else if ( is_sea ) {
				e = 0;
				if ( has_tidal ) {
					e += 3 + ( has_sea_fac ? 1 : 0 );
				}
				if ( result.bonus_type == 3 ) {
					e += 2;
				}
				e += lm_e;
			}
			else {
				e = 0;
				if ( has_solar ) {
					e += ( q.altitude - 2 ) + q.mirror_neighbors;
				}
				if ( q.river ) {
					e += 1;
				}
				if ( result.bonus_type == 3 ) {
					e += 2;
				}
				e += lm_e;
			}
			if ( q.economy >= 2 ) {
				e += 1;
			}
			detail::ApplyResourceCap( e, red_e, cap_e_lifted, result.bonus_type == 3 );
		}
	}

	result.yields = { n, m, e };
	result.reduction = { red_n, red_m, red_e };
	result.base_energy_cache = base_energy_cache;
	return result;
}

}
}
}// namespace game::backend::map
