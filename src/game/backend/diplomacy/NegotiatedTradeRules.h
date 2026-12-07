#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "game/backend/diplomacy/TreatyTransitionRules.h"
#include "game/backend/event/GameRulesAndEvents.h"

namespace game::backend::diplomacy {

struct TradeEvent {
	bool is_console_refresh = false;
	std::string dialog{};
	std::array< int, 3 > numbers{ -1, -1, -1 };
};

struct ExchangeGateInput {
	int first = 1;
	int second = 2;
	std::array< uint32_t, 2 > status{ 0, 0 };
	int friction = 0;
	int hostility = 0;
	int captured = 0;
	std::string rival;
};

inline bool EvaluateExchangeHostilityGateRefusal( const ExchangeGateInput& input ) {
	if ( ( input.status[ 0 ] & kTreatyBitPact ) != 0 ) {
		return false;
	}
	if ( ( input.status[ 1 ] & ( 0x00000020u | 0x00008000u ) ) != 0 ) {
		return true;
	}
	if ( input.captured != 0 ) {
		return true;
	}
	if ( input.friction >= 18 ) {
		return true;
	}
	if ( input.hostility != 0 && input.rival != "UNIV" ) {
		return true;
	}
	return false;
}

struct TradeMapTileInput {
	uint32_t visible = 0;
	uint32_t items = 0;
	std::array< uint32_t, 7 > known{};
};

struct TradeMapTileOutput {
	uint32_t visible = 0;
	std::array< uint32_t, 7 > known{};
};

struct MapTradeInput {
	int first = 1;
	int second = 2;
	uint32_t seed = 0;
	std::array< uint32_t, 2 > status{ 0, 0 };
	int friction = 0;
	int patience = 0;
	std::array< uint32_t, 2 > history{ 0, 0 };
	std::vector< TradeMapTileInput > tiles;
};

struct MapTradeResult {
	int map_trade_flag = 0;
	int patience = 0;
	std::array< uint32_t, 2 > history{ 0, 0 };
	uint32_t final_seed = 0;
	std::vector< TradeEvent > events;
	std::vector< TradeMapTileOutput > tiles;
};

inline MapTradeResult EvaluateMapTrade( const MapTradeInput& input ) {
	MapTradeResult result;
	result.patience = input.patience;
	result.history = input.history;
	result.final_seed = input.seed;
	result.tiles.reserve( input.tiles.size() );
	for ( const auto& tile : input.tiles ) {
		result.tiles.push_back( TradeMapTileOutput{
			.visible = tile.visible,
			.known = tile.known,
		} );
	}

	const int max_friction = ( ( input.status[ 0 ] & kTreatyBitPact ) != 0 ) ? 4 : 0;
	if ( input.friction <= max_friction ) {
		const uint32_t first_bit = ( input.first >= 0 && input.first < 32 ) ? ( 1u << input.first ) : 0u;
		const uint32_t second_bit = ( input.second >= 0 && input.second < 32 ) ? ( 1u << input.second ) : 0u;
		result.history[ 0 ] |= result.history[ 1 ] | second_bit;
		result.history[ 1 ] |= result.history[ 0 ] | first_bit;
		result.patience += 2;
		result.map_trade_flag = 1;

		for ( size_t i = 0; i < input.tiles.size(); ++i ) {
			const auto& src = input.tiles[ i ];
			auto& dst = result.tiles[ i ];
			const uint32_t vis = dst.visible;
			if ( ( vis & first_bit ) != 0 ) {
				dst.visible = vis | second_bit;
				if ( input.first >= 1 && input.first <= 7 && input.second >= 1 && input.second <= 7 ) {
					dst.known[ static_cast< size_t >( input.second - 1 ) ] |=
						( src.items & dst.known[ static_cast< size_t >( input.first - 1 ) ] );
				}
			}
			else if ( ( vis & second_bit ) != 0 ) {
				dst.visible = vis | first_bit;
				if ( input.first >= 1 && input.first <= 7 && input.second >= 1 && input.second <= 7 ) {
					dst.known[ static_cast< size_t >( input.first - 1 ) ] |=
						( src.items & dst.known[ static_cast< size_t >( input.second - 1 ) ] );
				}
			}
		}

		result.events.push_back( TradeEvent{
			.is_console_refresh = false,
			.dialog = "TRADEMAPS",
			.numbers = { -1, -1, -1 },
		} );
	}
	else {
		result.map_trade_flag = 0;
		result.events.push_back( TradeEvent{
			.is_console_refresh = false,
			.dialog = "REJMAPS",
			.numbers = { -1, -1, -1 },
		} );
	}
	return result;
}

struct ExchangeTechRow {
	int tech = -1;
	uint32_t owners = 0;
	std::array< int, 4 > weights{ 0, 0, 0, 0 };
};

struct TechExchangeInput {
	int first = 1;
	int second = 2;
	bool no_trade = false;
	std::vector< ExchangeTechRow > rows;
};

struct TechExchangeSlot {
	int tech = -1;
	int score = 0;
};

struct TechExchangeResult {
	std::array< TechExchangeSlot, 2 > offered{};
	std::array< TechExchangeSlot, 4 > wanted{};
};

inline TechExchangeResult EvaluateTechExchange( const TechExchangeInput& input ) {
	TechExchangeResult result;
	if ( input.no_trade ) {
		return result;
	}

	const uint32_t first_bit = ( input.first >= 0 && input.first < 32 ) ? ( 1u << input.first ) : 0u;
	const uint32_t second_bit = ( input.second >= 0 && input.second < 32 ) ? ( 1u << input.second ) : 0u;

	std::vector< TechExchangeSlot > offered;
	std::vector< TechExchangeSlot > wanted;
	for ( const auto& row : input.rows ) {
		if ( row.tech == 88 ) {
			continue;
		}
		const int weight_sum = row.weights[ 0 ] + row.weights[ 1 ] + row.weights[ 2 ] + row.weights[ 3 ];
		const int score = ( row.tech == 0 ) ? ( 8 * weight_sum + 12 ) : weight_sum;
		const bool first_owns = ( row.owners & first_bit ) != 0;
		const bool second_owns = ( row.owners & second_bit ) != 0;
		if ( second_owns && !first_owns ) {
			offered.push_back( TechExchangeSlot{ .tech = row.tech, .score = score } );
		}
		if ( first_owns && !second_owns ) {
			wanted.push_back( TechExchangeSlot{ .tech = row.tech, .score = score } );
		}
	}

	auto cmp = []( const TechExchangeSlot& a, const TechExchangeSlot& b ) {
		if ( a.score != b.score ) {
			return a.score > b.score;
		}
		return a.tech > b.tech;
	};
	std::sort( offered.begin(), offered.end(), cmp );
	std::sort( wanted.begin(), wanted.end(), cmp );

	for ( size_t i = 0; i < result.offered.size() && i < offered.size(); ++i ) {
		result.offered[ i ] = offered[ i ];
	}
	for ( size_t i = 0; i < result.wanted.size() && i < wanted.size(); ++i ) {
		result.wanted[ i ] = wanted[ i ];
	}
	return result;
}

struct TechPurchaseInput {
	int first = 1;
	int second = 2;
	uint32_t seed = 0;
	int turn = 1;
	int counter = 4;
	int offered = -1;
	int wants = -1;
	uint32_t owners = 0;
	std::array< int, 4 > weights{ 0, 0, 0, 0 };
	std::array< int, 2 > energy{ 0, 0 };
	std::array< uint32_t, 2 > status{ 0, 0 };
	bool high_price = false;
	bool rival_hostile = false;
	std::string rival;
};

struct TechPurchaseResult {
	int returned = 0;
	std::array< int, 2 > energy{ 0, 0 };
	uint32_t final_seed = 0;
	std::vector< TradeEvent > events;
};

inline TechPurchaseResult EvaluateTechPurchase( const TechPurchaseInput& input ) {
	TechPurchaseResult result;
	result.energy = input.energy;
	result.final_seed = input.seed;

	if ( input.offered < 0 || input.counter == 1 ) {
		return result;
	}
	if ( input.rival == "UNIV" && input.wants >= 0 ) {
		return result;
	}

	const int weight_sum = input.weights[ 0 ] + input.weights[ 1 ] + input.weights[ 2 ] + input.weights[ 3 ];
	int base = weight_sum * ( ( input.turn + 7 ) / 8 );
	if ( input.rival_hostile ) {
		base *= 2;
	}
	if ( input.high_price ) {
		base = ( base * 3 ) / 2;
	}
	if ( ( input.status[ 0 ] & kTreatyBitPact ) != 0 ) {
		base /= 4;
	}
	const int owner_count = std::popcount( input.owners );
	if ( owner_count > 1 ) {
		base /= ( owner_count - 1 );
	}
	const int price = std::max( 100, ( ( base / 25 ) + 1 ) * 25 );

	if ( input.energy[ 0 ] < price ) {
		if ( input.counter == 5 ) {
			const int draw = game::backend::event::StepGameLcgRand( result.final_seed, 3 );
			result.events.push_back( TradeEvent{
				.is_console_refresh = false,
				.dialog = "BUYTECHHIGH" + std::to_string( draw ),
				.numbers = { price, -1, -1 },
			} );
			result.returned = 1;
		}
		return result;
	}

	const int draw = game::backend::event::StepGameLcgRand( result.final_seed, 3 );
	result.events.push_back( TradeEvent{
		.is_console_refresh = false,
		.dialog = "BUYTECH" + std::to_string( draw ),
		.numbers = { price, -1, -1 },
	} );
	result.returned = 1;
	return result;
}

struct EnergyTradeInput {
	int first = 1;
	int second = 2;
	uint32_t seed = 0;
	int counter = 6;
	int choice = 0;
	int patience = 0;
	int reputation = 0;
	std::array< uint32_t, 2 > status{ 0, 0 };
	std::array< int, 2 > energy{ 0, 0 };
	std::array< int, 2 > balance{ 0, 0 };
	std::array< int, 2 > payment{ 0, 0 };
	std::array< int, 2 > commerce{ 0, 0 };
	std::array< int, 2 > rank{ 0, 0 };
	std::array< int, 2 > tech_rank{ 0, 0 };
	std::string rival;
};

struct EnergyTradeResult {
	int returned = 0;
	int patience = 0;
	int rival_energy_value = 0;
	uint32_t final_seed = 0;
	std::array< int, 2 > energy{ 0, 0 };
	std::array< int, 2 > balance{ 0, 0 };
	std::array< int, 2 > payment{ 0, 0 };
	std::vector< TradeEvent > events;
};

inline int ComputeRivalEnergyValue( int rival_energy ) {
	if ( rival_energy <= 0 ) {
		return 0;
	}
	const int scaled = rival_energy / 20;
	int root = static_cast< int >( std::sqrt( static_cast< double >( scaled ) ) );
	while ( ( root + 1 ) * ( root + 1 ) <= scaled ) {
		++root;
	}
	while ( root * root > scaled ) {
		--root;
	}
	return std::max( 1, root );
}

inline EnergyTradeResult EvaluateEnergyTrade( const EnergyTradeInput& input ) {
	EnergyTradeResult result;
	result.energy = input.energy;
	result.balance = input.balance;
	result.payment = input.payment;
	result.patience = input.patience;
	result.final_seed = input.seed;
	result.rival_energy_value = ComputeRivalEnergyValue( input.energy[ 1 ] );

	if ( input.counter == 4 ) {
		result.events.push_back( TradeEvent{
			.is_console_refresh = false,
			.dialog = "REJSELLNONE",
			.numbers = { -1, -1, -1 },
		} );
		return result;
	}

	if ( input.counter == 1 && ( input.status[ 1 ] & kTreatyBitPact ) != 0 && input.energy[ 1 ] > 2 * input.energy[ 0 ] && input.rank[ 1 ] >= 2 * input.rank[ 0 ] && input.tech_rank[ 1 ] > input.tech_rank[ 0 ] && input.patience <= 1 && input.rival != "MORGAN" ) {
		result.energy[ 0 ] += result.energy[ 1 ];
		result.energy[ 1 ] = 0;
		result.patience += 2;
		const int draw = game::backend::event::StepGameLcgRand( result.final_seed, 3 );
		result.events.push_back( TradeEvent{ .is_console_refresh = true } );
		result.events.push_back( TradeEvent{
			.is_console_refresh = false,
			.dialog = "ENERGYFREEBIE" + std::to_string( draw ),
			.numbers = { -1, -1, -1 },
		} );
		result.returned = 0;
		return result;
	}

	const uint32_t rival_status = input.status[ 1 ];
	const bool eligible = ( ( rival_status & kTreatyBitTreaty ) != 0 ) && ( ( rival_status & ( kTreatyBitVendetta | kTreatyBitInfiltrator ) ) == 0 ) && input.balance[ 0 ] == 0 && input.balance[ 1 ] == 0 && ( input.energy[ 0 ] <= input.energy[ 1 ] || input.rival == "MORGAN" );
	const int com1 = input.commerce[ 1 ];
	const int divisor = std::max( 2, 5 - com1 );
	const int loan = input.energy[ 1 ] / divisor;

	if ( !eligible || loan < 10 ) {
		const int draw = game::backend::event::StepGameLcgRand( result.final_seed, 3 );
		result.events.push_back( TradeEvent{
			.is_console_refresh = false,
			.dialog = "REJENERGY" + std::to_string( draw ),
			.numbers = { -1, -1, -1 },
		} );
		result.returned = 0;
		return result;
	}

	const int max_turns = std::max( 20, 100 - 10 * input.reputation );
	const int rep_half = input.reputation / 2;
	const int pact_discount = ( ( input.status[ 0 ] & kTreatyBitPact ) != 0 ) ? 2 : 0;
	const int mult = 13 + com1 + rep_half - pact_discount;
	const int total = ( loan * mult ) / 10;

	int payment = 1;
	int turns = total;
	std::string dialog = "ENERGYLOAN1";
	if ( total > max_turns ) {
		turns = max_turns;
		payment = ( total + turns - 1 ) / turns;
		dialog = "ENERGYLOAN2";
	}

	result.events.push_back( TradeEvent{
		.is_console_refresh = false,
		.dialog = dialog,
		.numbers = { loan, payment, turns },
	} );

	if ( input.choice == 1 ) {
		result.energy[ 0 ] += loan;
		result.energy[ 1 ] -= loan;
		result.balance[ 0 ] = payment * turns;
		result.payment[ 0 ] = payment;
		result.events.push_back( TradeEvent{ .is_console_refresh = true } );
		result.returned = 1;
	}
	return result;
}

}// namespace game::backend::diplomacy
