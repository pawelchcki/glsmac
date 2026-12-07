#include "Research.h"

#include <stdexcept>

#include "Table.h"

namespace game::backend::technology {

const Research::State& Research::Get( size_t player ) const {
	return m_players.at( player );
}

void Research::Set( size_t player, const State& state ) {
	if ( state.target < Table::NONE || state.target >= Table::COUNT || state.priorities > 15 || state.science < 0 || state.income_turn < 0 || state.discoveries < 0 || state.ranking < 0 || state.report_stage < NONE || state.report_stage > GALLERY || state.report_technology < Table::NONE || state.report_technology >= Table::COUNT || ( ( state.report_stage == NONE ) != ( state.report_technology == Table::NONE ) ) ) {
		throw std::out_of_range( "Invalid research state" );
	}
	m_players.at( player ) = state;
}

void Research::Clear() {
	m_players = {};
}

types::Buffer Research::Serialize() const {
	types::Buffer buffer;
	buffer.WriteInt( 4 );
	buffer.WriteInt( PLAYERS );
	for ( const auto& state : m_players ) {
		buffer.WriteInt( state.target ); buffer.WriteInt( state.priorities );
		buffer.WriteInt( state.science ); buffer.WriteInt( state.income_turn );
		buffer.WriteInt( state.discoveries );
		buffer.WriteInt( state.ranking );
		buffer.WriteInt( state.report_technology );
		buffer.WriteInt( state.report_stage );
	}
	return buffer;
}

void Research::Deserialize( types::Buffer buffer ) {
	const auto version = buffer.ReadInt();
	if ( ( version < 1 || version > 4 ) || buffer.ReadInt() != PLAYERS ) { throw std::runtime_error( "Invalid research snapshot header" ); }
	// The Workshop v3 layout has five integers per player. Research v3
	// added a sixth (ranking) under the same version on its branch.
	const bool workshop_v3 = version == 3 && buffer.lenw - buffer.lenr == 5 * PLAYERS * ( buffer.lenr / 2 );
	Research replacement;
	for ( size_t player = 0; player < PLAYERS; ++player ) {
		const auto target = buffer.ReadInt(); const auto priorities = buffer.ReadInt();
		if ( priorities < 0 || priorities > 15 ) { throw std::out_of_range( "Invalid research priorities" ); }
		const auto science = version >= 2 ? buffer.ReadInt() : 0;
		const auto income_turn = version >= 2 ? buffer.ReadInt() : 0;
		const auto discoveries = version >= 3 ? buffer.ReadInt() : 0;
		const auto ranking = version >= 3 && !workshop_v3 ? buffer.ReadInt() : 0;
		const auto report = version >= 4 ? buffer.ReadInt() : Table::NONE;
		const auto stage = version >= 4 ? buffer.ReadInt() : NONE;
		replacement.Set( player, { target, static_cast< uint8_t >( priorities ), science, income_turn, discoveries, ranking, report, stage } );
	}
	if ( buffer.lenr != buffer.lenw ) { throw std::runtime_error( "Trailing research snapshot data" ); }
	*this = replacement;
}

}
