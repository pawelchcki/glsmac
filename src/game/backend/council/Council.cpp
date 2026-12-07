#include "Council.h"

#include <algorithm>
#include <stdexcept>

namespace game::backend::council {
void State::Validate() const {
	const auto slot = []( int64_t value ) { return value >= -1 && value < 7; };
	if ( revision < 0 || !slot( governor ) || !slot( convener ) || !slot( winner ) || proposal < -1 || proposal > 9 || proposal == 6 || proposal == 7 || outcome < -1 || outcome > 1 || last_call < 0 || ( phase != "idle" && phase != "notice" && phase != "ballot" && phase != "result" ) || ( phase == "ballot" && outcome != 0 ) || ( phase == "result" && outcome == 0 ) || ( proposal >= 0 && convener < 0 ) || ( proposal < 0 && ( phase != "idle" || outcome != 0 || convener >= 0 ) ) ) { throw std::invalid_argument( "Invalid Council state" ); }
	for ( auto year : last_motion ) {
		if ( year < 0 ) { throw std::invalid_argument( "Invalid Council call year" ); }
	}
	for ( size_t i = 0; i < seated.size(); ++i ) {
		if ( last_calls[ i ] < 0 || weights[ i ] < 0 || weights[ i ] > 1000000000 || votes[ i ] < -3 || votes[ i ] > 7 || ( proposal != 0 && votes[ i ] > 0 ) || ( !seated[ i ] && ( votes[ i ] != 0 || weights[ i ] != 0 ) ) || ( votes[ i ] > 0 && !seated[ votes[ i ] - 1 ] ) ) {
			throw std::invalid_argument( "Invalid Council seat" );
		}
	}
	const auto seat_count = std::count( seated.begin(), seated.end(), true );
	if ( proposal < 0 ) {
		if ( seat_count != 0 || winner >= 0 || governor >= 0 || revision != 0 ) { throw std::invalid_argument( "Invalid initial Council" ); }
		return;
	}
	if ( seat_count < 2 || !seated[ convener ] || ( winner >= 0 && ( winner != convener || proposal != 1 || outcome != 1 ) ) || ( phase == "notice" && ( proposal != 3 || outcome != -1 || governor >= 0 ) ) ) { throw std::invalid_argument( "Inconsistent Council decision" ); }
	bool pending = false;
	for ( size_t i = 0; i < seated.size(); ++i ) {
		if ( seated[ i ] && votes[ i ] == 0 ) { pending = true; }
		if ( proposal == 0 && ( votes[ i ] == -1 || votes[ i ] == -2 ) ) { throw std::invalid_argument( "Invalid Governor vote" ); }
	}
	if ( pending != ( phase == "ballot" ) || ( !pending && !outcome ) ) { throw std::invalid_argument( "Incomplete Council decision" ); }
}
void Council::Clear() {
	state = {};
	receipt = {};
}
types::Buffer Council::Serialize() const {
	types::Buffer b;
	b.WriteInt( 1 );
	b.WriteString( state.phase );
	for ( auto field : { state.revision, state.proposal, state.governor, state.convener, state.outcome, state.winner, state.last_call, state.climate_steps } ) { b.WriteInt( field ); }
	b.WriteBool( state.charter );
	b.WriteBool( state.trade );
	b.WriteBool( state.salvaged );
	for ( auto n : state.last_motion ) { b.WriteInt( n ); }
	for ( auto n : state.last_calls ) { b.WriteInt( n ); }
	for ( auto n : state.votes ) { b.WriteInt( n ); }
	for ( auto n : state.weights ) { b.WriteInt( n ); }
	for ( auto seated : state.seated ) { b.WriteBool( seated ); }
	return b;
}
void Council::Deserialize( types::Buffer b ) {
	if ( b.ReadInt() != 1 ) { throw std::invalid_argument( "Unknown Council snapshot version" ); }
	State next;
	next.phase = b.ReadString();
	for ( auto field : { &next.revision, &next.proposal, &next.governor, &next.convener, &next.outcome, &next.winner, &next.last_call, &next.climate_steps } ) { *field = b.ReadInt(); }
	next.charter = b.ReadBool();
	next.trade = b.ReadBool();
	next.salvaged = b.ReadBool();
	for ( auto& n : next.last_motion ) { n = b.ReadInt(); }
	for ( auto& n : next.last_calls ) { n = b.ReadInt(); }
	for ( auto& n : next.votes ) { n = b.ReadInt(); }
	for ( auto& n : next.weights ) { n = b.ReadInt(); }
	for ( auto& seated : next.seated ) { seated = b.ReadBool(); }
	if ( b.lenr != b.lenw ) { throw std::invalid_argument( "Trailing Council snapshot data" ); }
	next.Validate();
	state = next;
	receipt = {};
}
}// namespace game::backend::council
