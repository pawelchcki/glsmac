#include "State.h"

#include "game/backend/technology/Table.h"
#include <algorithm>
#include <limits>
#include <stdexcept>
#include <utility>

namespace game::backend::diplomacy {
namespace {
// IDs form part of version 1. Append new stages to preserve saved sessions.
const std::vector< std::string > stages = {
	"closed", "incoming", "greeting", "frequency", "barter", "acquisition", "appeal", "demand",
	"expenses", "reciprocal", "maps", "blood_truce", "truce_ack", "treaty", "treaty_ack", "commerce",
	"business", "proposal", "gift", "some_research", "gift_unit", "gift_base", "energy_amount",
	"gift_received", "loan_terms", "loan_offer", "pact_terms", "pact_accepted", "pact_maps", "pact_summary",
	"pact_refused", "threat_reply", "farewell", "pact_cancel", "pact_retained", "pact_dissolved",
	"withdrawal", "joint_attack", "joint_terms", "joint_price", "joint_accepted", "battle_maps",
	"battle_deferred", "call_off_vendetta", "call_off_pledge", "call_off_refused",
	"confirm_treaty_cancel", "confirm_vendetta", "confirm_surrender", "surrendered", "vendetta_declared", "treaty_cancelled",
	"territory_withdraw", "territory_refused" };

int64_t Read( types::Buffer& buffer, int64_t minimum, int64_t maximum ) {
	const int64_t value = buffer.ReadInt();
	if ( value < minimum || value > maximum ) { throw std::invalid_argument( "Invalid diplomacy snapshot field" ); }
	return value;
}
}// namespace
types::Buffer State::Serialize() const {
	types::Buffer buffer;
	buffer.WriteInt( 2 );
	buffer.WriteInt( m_sunspot_until );
	for ( int i = 0; i < 7; ++i ) {
		buffer.WriteInt( m_personality[ i ] );
		buffer.WriteInt( m_strategy[ i ] );
		for ( const auto& r : m_relationships[ i ] ) {
			buffer.WriteInt( r.status );
			buffer.WriteInt( r.agenda );
			buffer.WriteInt( r.native_counter );
			buffer.WriteInt( r.friction );
			buffer.WriteInt( r.patience );
			buffer.WriteInt( r.last_spoke );
			buffer.WriteInt( r.visits );
			buffer.WriteInt( r.surrendered );
		}
	}
	const auto it = std::find( stages.begin(), stages.end(), m_session.stage );
	if ( it == stages.end() ) { throw std::logic_error( "Unregistered diplomacy stage" ); }
	buffer.WriteInt( it - stages.begin() );
	buffer.WriteInt( m_session.actor );
	buffer.WriteInt( m_session.peer );
	buffer.WriteInt( m_session.target );
	buffer.WriteInt( m_session.offered_tech );
	buffer.WriteInt( m_session.requested_tech );
	buffer.WriteInt( m_session.loan );
	buffer.WriteInt( m_session.incoming );
	buffer.WriteInt( loans.size() );
	for ( const auto& loan : loans ) {
		buffer.WriteInt( loan.borrower );
		buffer.WriteInt( loan.lender );
		buffer.WriteInt( loan.installment );
		buffer.WriteInt( loan.payments_left );
	}
	return buffer;
}
void State::Deserialize( types::Buffer buffer ) {
	const auto version = Read( buffer, 1, 2 );
	State next;
	next.SetSunspotUntil( Read( buffer, 0, INT64_MAX ) );
	for ( int i = 0; i < 7; ++i ) {
		next.SetPersonality( i, Read( buffer, 0, 2047 ) );
		next.SetStrategy( i, Read( buffer, 0, 8191 ) );
		for ( auto& r : next.m_relationships[ i ] ) {
			r.status = Read( buffer, 0, UINT32_MAX );
			r.agenda = Read( buffer, 0, UINT32_MAX );
			r.native_counter = Read( buffer, INT32_MIN, INT32_MAX );
			r.friction = Read( buffer, INT32_MIN, INT32_MAX );
			r.patience = Read( buffer, INT32_MIN, INT32_MAX );
			r.last_spoke = Read( buffer, -1, INT64_MAX );
			r.visits = Read( buffer, 0, UINT32_MAX );
			r.surrendered = Read( buffer, 0, 1 );
		}
	}
	auto& s = next.m_session;
	s.stage = stages[ Read( buffer, 0, stages.size() - 1 ) ];
	s.actor = Read( buffer, -1, 6 );
	s.peer = Read( buffer, -1, 6 );
	s.target = Read( buffer, -1, 6 );
	s.offered_tech = Read( buffer, -1, technology::Table::COUNT - 1 );
	s.requested_tech = Read( buffer, -1, technology::Table::COUNT - 1 );
	s.loan = Read( buffer, 0, INT64_MAX );
	s.incoming = Read( buffer, 0, 1 );
	if ( version >= 2 ) {
		const auto count = Read( buffer, 0, 42 );
		bool seen[ 7 ][ 7 ] = {};
		for ( int i = 0; i < count; ++i ) {
			const int borrower = Read( buffer, 0, 6 ), lender = Read( buffer, 0, 6 );
			if ( borrower == lender || seen[ borrower ][ lender ] ) { throw std::invalid_argument( "Invalid diplomacy loan" ); }
			seen[ borrower ][ lender ] = true;
			const auto installment = Read( buffer, 1, Installment( INT64_MAX / 3 ) );
			next.loans.push_back( { borrower, lender, installment, int( Read( buffer, 1, LOAN_TERM ) ) } );
		}
	}
	const bool closed = s.stage == "closed";
	const bool targeted = s.stage == "frequency" || s.stage == "joint_terms" || s.stage == "joint_price" || s.stage == "joint_accepted" || s.stage == "call_off_pledge" || s.stage == "call_off_refused";
	if ( buffer.lenw != buffer.lenr || ( closed && ( s.actor != -1 || s.peer != -1 || s.target != -1 || s.incoming || s.loan || s.requested_tech != -1 || s.offered_tech != -1 ) ) || ( !closed && ( s.actor < 0 || s.peer < 0 || s.actor == s.peer ) ) || ( targeted && s.target < 0 ) || ( s.target >= 0 && ( s.target == s.actor || s.target == s.peer ) ) ) {
		throw std::invalid_argument( "Invalid diplomacy conversation in snapshot" );
	}
	*this = std::move( next );
}
}// namespace game::backend::diplomacy
