#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>

namespace game {
namespace backend {
namespace map {

// Altitude band contour thresholds for bands 0..7 (band 3 = sea level at 60).
inline constexpr std::array< int, 8 > kAltitudeBandThresholds = {
	0, 20, 40, 60, 80, 100, 120, 140 };

inline constexpr int kSeaLevelBand = 3;
inline constexpr int kMinElevationMeters = -3000;
inline constexpr int kMaxElevationMeters = 3500;
inline constexpr uint32_t kClimateDirtyLandmarkBit = 0x400000u;
inline constexpr uint32_t kClimateDirtyDrawStateBit = 0x1u;

struct TileElevationInput {
	int x = 0;
	int y = 0;
	uint8_t climate = 0;
	uint8_t contour = 0;
	int sea_level = 0;
};

struct TileElevationResult {
	int altitude = 0;
	int contour = 0;
	int ocean = 0;
	int elevation_m = 0;
};

inline int AltitudeFromClimateByte( const uint8_t climate ) {
	return static_cast< int >( ( climate >> 5 ) & 0x7u );
}

inline int IsOceanAltitude( const int altitude ) {
	return altitude < kSeaLevelBand ? 1 : 0;
}

inline int ComputeTileElevationMeters(
	const int x,
	const int y,
	const int altitude,
	const int contour,
	const int sea_level ) {
	const int clamped_alt = std::clamp( altitude, 0, 7 );
	const int threshold = kAltitudeBandThresholds[ static_cast< size_t >( clamped_alt ) ];
	const int64_t jitter = ( contour <= threshold )
		? 10
		: ( static_cast< int64_t >( x ) * 113
			+ static_cast< int64_t >( y ) * 217
			+ static_cast< int64_t >( sea_level ) * 301 )
			% 50;
	const int64_t raw = 50 * ( static_cast< int64_t >( contour ) - kAltitudeBandThresholds[ kSeaLevelBand ] - sea_level )
		+ jitter;
	return static_cast< int >( std::clamp< int64_t >( raw, kMinElevationMeters, kMaxElevationMeters ) );
}

inline TileElevationResult EvaluateTileElevation( const TileElevationInput& input ) {
	const int altitude = AltitudeFromClimateByte( input.climate );
	const int contour = static_cast< int >( input.contour );
	return {
		altitude,
		contour,
		IsOceanAltitude( altitude ),
		ComputeTileElevationMeters( input.x, input.y, altitude, contour, input.sea_level ),
	};
}

struct TileClimateState {
	uint8_t climate = 0;
	uint8_t rocky_flags = 0;
	uint8_t region = 0;
	uint32_t landmarks = 0;
	uint32_t draw_state = 0;
};

struct TileClimateEditInput {
	int x = 0;
	int y = 0;
	TileClimateState initial = {};
	uint8_t rain_to = 0;
	uint8_t rock_to = 0;
	uint8_t region_to = 0;
};

struct TileClimateEditResult {
	TileClimateState after_climate_set = {};
	TileClimateState after_rocky_set = {};
	TileClimateState after_region_set = {};
	int region_at = 0;
};

inline void ApplyTileClimateSet( TileClimateState& state, const uint8_t rain_to ) {
	state.climate = static_cast< uint8_t >(
		( state.climate & ~0x18u ) | ( ( static_cast< uint32_t >( rain_to ) & 0x3u ) << 3 ) );
	state.landmarks |= kClimateDirtyLandmarkBit;
	state.draw_state |= kClimateDirtyDrawStateBit;
}

inline void ApplyTileRockySet( TileClimateState& state, const uint8_t rock_to ) {
	state.rocky_flags = static_cast< uint8_t >(
		( state.rocky_flags & ~0xC0u ) | ( ( static_cast< uint32_t >( rock_to ) & 0x3u ) << 6 ) );
}

inline void ApplyTileRegionSet( TileClimateState& state, const uint8_t region_to ) {
	state.region = region_to;
}

inline int QueryTileRegion( const TileClimateState& state ) {
	return static_cast< int >( state.region );
}

inline TileClimateEditResult EvaluateTileClimateEditSequence( const TileClimateEditInput& input ) {
	TileClimateState state = input.initial;
	TileClimateEditResult result = {};

	ApplyTileClimateSet( state, input.rain_to );
	result.after_climate_set = state;

	ApplyTileRockySet( state, input.rock_to );
	result.after_rocky_set = state;

	ApplyTileRegionSet( state, input.region_to );
	result.after_region_set = state;

	result.region_at = QueryTileRegion( state );
	return result;
}

}
}
}// namespace game::backend::map
