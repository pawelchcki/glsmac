#include "State.h"

#include <algorithm>
#include <limits>
#include <stdexcept>

namespace game::backend::diplomacy {
namespace {
bool Playable( int slot ) { return slot >= 0 && slot < 7; }
void Require( bool condition, const char* message ) {
	if ( !condition ) { throw std::invalid_argument( message ); }
}
template< typename T >
bool Contains( const std::vector< T >& list, const T& value ) {
	return std::find( list.begin(), list.end(), value ) != list.end();
}
int Tradable( const Context& c, int giver, int recipient ) {
	for ( const int tech : c.technologies[ giver ] ) {
		if ( !Contains( c.technologies[ recipient ], tech ) ) { return tech; }
	}
	return -1;
}
bool CanGive( const Context& c, int from, int to, int tech ) {
	return Contains( c.technologies[ from ], tech ) && !Contains( c.technologies[ to ], tech );
}
bool CanPay( const Context& c, int from, int to, int64_t amount ) {
	return amount >= 0 && c.credits[ from ] >= amount && c.credits[ to ] >= 0 && c.credits[ to ] <= std::numeric_limits< int64_t >::max() - amount;
}
void Increase( int32_t& value, int amount = 1 ) {
	value = static_cast< int32_t >( std::min< int64_t >( int64_t( value ) + amount, std::numeric_limits< int32_t >::max() ) );
}
const std::vector< std::string > notices = { "acquisition", "treaty_ack", "commerce", "gift_received",
											 "pact_accepted", "pact_maps", "pact_summary", "pact_refused", "threat_reply", "farewell",
											 "pact_retained", "pact_dissolved", "withdrawal", "joint_accepted", "battle_deferred",
											 "call_off_pledge", "call_off_refused", "truce_ack", "surrendered", "vendetta_declared", "treaty_cancelled", "territory_withdraw", "territory_refused" };
}// namespace

const Relationship& State::Get( int from, int to ) const {
	Require( Playable( from ) && to >= -1 && to < 7, "Invalid directed relationship" );
	return m_relationships[ from ][ to + 1 ];
}
void State::Set( int from, int to, const Relationship& value ) {
	Get( from, to );
	m_relationships[ from ][ to + 1 ] = value;
}
uint32_t State::Query( int from, int to, uint32_t mask ) const { return Get( from, to ).status & mask; }
void State::SetFlags( int from, int to, uint32_t mask, bool enabled ) {
	auto r = Get( from, to );
	r.status = enabled ? r.status | mask : r.status & ~mask;
	if ( enabled && ( mask & 0x40 ) ) { r.native_counter = 50; }
	Set( from, to, r );
}
void State::Both( uint32_t bits, bool enabled ) {
	SetFlags( m_session.actor, m_session.peer, bits, enabled );
	SetFlags( m_session.peer, m_session.actor, bits, enabled );
}
void State::SetPersonality( int player, int mask ) {
	Require( Playable( player ) && mask >= 0 && mask < ( 1 << 11 ), "Invalid faction personality" );
	m_personality[ player ] = mask;
}
void State::SetStrategy( int player, int mask ) {
	Require( Playable( player ) && mask >= 0 && mask < ( 1 << 13 ), "Invalid faction strategy" );
	m_strategy[ player ] = mask;
}
int State::Personality( int player ) const { return m_personality.at( player ); }
int State::Strategy( int player ) const { return m_strategy.at( player ); }
void State::SetSunspotUntil( int64_t turn ) {
	Require( turn >= 0, "Invalid Sunspot turn" );
	m_sunspot_until = turn;
}
void State::AdvanceTurn() {
	for ( auto& row : m_relationships ) {
		for ( auto& r : row ) {
			if ( r.native_counter > 0 ) { --r.native_counter; }
			r.status &= ~uint32_t( 0x300 );
			if ( r.patience > 0 ) { --r.patience; }
		}
	}
}
void State::Clear() { *this = State{}; }

void State::Start( int actor, int peer, bool incoming, const Context& c ) {
	Require( m_session.stage == "closed", "Another conversation is active" );
	Require( Playable( actor ) && Playable( peer ) && actor != peer && c.live[ actor ] && c.live[ peer ], "Invalid participants" );
	Require( c.turn > m_sunspot_until, "Commlink disrupted by sunspot activity" );
	Require( incoming ? !Query( actor, peer, COMMLINK ) : Query( actor, peer, COMMLINK ), "Frequency unavailable for this call" );
	m_session.actor = actor;
	m_session.peer = peer;
	m_session.incoming = incoming;
	m_session.stage = incoming ? "incoming" : "greeting";
	if ( incoming ) { m_relationships[ actor ][ peer + 1 ].last_spoke = c.turn; }
}
void State::Close( const Context& c ) {
	for ( const bool reverse : { false, true } ) {
		auto& r = reverse ? m_relationships[ m_session.peer ][ m_session.actor + 1 ] : m_relationships[ m_session.actor ][ m_session.peer + 1 ];
		if ( r.visits < UINT32_MAX ) { ++r.visits; }
	}
	Both( 0x88000000u | COMMLINK, true );
	if ( m_session.incoming ) { Both( 0x40000000u, true ); }
	if ( Query( m_session.actor, m_session.peer, TREATY ) ) {
		m_relationships[ m_session.actor ][ m_session.peer + 1 ].last_spoke = c.turn;
	}
	m_session = {};
}
void State::OfferTreaty() {
	Both( 0x10000 | TRUCE, true );
	m_session.stage = "treaty";
}
void State::OfferBarter( const Context& c ) {
	auto& s = m_session;
	s.offered_tech = Tradable( c, s.peer, s.actor );
	s.requested_tech = Tradable( c, s.actor, s.peer );
	if ( s.offered_tech >= 0 && s.requested_tech >= 0 ) { s.stage = "barter"; }
	else if ( s.requested_tech >= 0 ) { s.stage = Query( s.actor, s.peer, VENDETTA ) ? "demand" : "appeal"; }
	else if ( Query( s.actor, s.peer, VENDETTA ) ) { s.stage = "blood_truce"; }
	else { OfferTreaty(); }
}
std::vector< int > State::Targets( const Context& c, const std::string& purpose ) const {
	std::vector< int > targets;
	const auto& s = m_session;
	for ( int i = 0; i < 7; ++i ) {
		if ( i == s.actor || i == s.peer || !c.live[ i ] ) { continue; }
		const auto own = Query( s.actor, i, 31 ), theirs = Query( s.peer, i, 31 );
		if ( purpose == "frequency" && !( own & COMMLINK ) && ( theirs & COMMLINK ) ) { targets.push_back( i ); }
		if ( purpose == "joint_attack" && ( own & VENDETTA ) && ( theirs & COMMLINK ) && !( theirs & VENDETTA ) ) { targets.push_back( i ); }
		if ( purpose == "call_off_vendetta" && ( own & ( TREATY | PACT ) ) && ( theirs & VENDETTA ) ) { targets.push_back( i ); }
		if ( purpose == "battle_plans" && ( own & theirs & VENDETTA ) ) { targets.push_back( i ); }
	}
	return targets;
}

std::vector< std::string > State::Choices( const Context& c ) const {
	const auto& s = m_session;
	const auto& stage = s.stage;
	if ( stage == "closed" || !c.live[ s.actor ] || !c.live[ s.peer ] ) { return {}; }
	const int a = s.actor, b = s.peer;
	if ( stage == "incoming" ) { return { "open_channel", "close_channel" }; }
	if ( stage == "greeting" || Contains( notices, stage ) ) { return { "continue" }; }
	if ( stage == "frequency" ) {
		std::vector< std::string > choices{ "decline" };
		if ( Contains( Targets( c, "frequency" ), s.target ) && CanPay( c, a, b, 10 ) ) { choices.push_back( "buy_frequency" ); }
		return choices;
	}
	if ( stage == "barter" ) {
		std::vector< std::string > choices{ "decline" };
		if ( CanGive( c, a, b, s.requested_tech ) && CanGive( c, b, a, s.offered_tech ) ) { choices.push_back( "exchange" ); }
		return choices;
	}
	if ( stage == "appeal" || stage == "demand" || stage == "expenses" || stage == "reciprocal" || stage == "joint_price" ) {
		std::vector< std::string > choices{ "decline" };
		if ( CanGive( c, a, b, s.requested_tech ) ) { choices.push_back( "transmit" ); }
		if ( stage == "appeal" ) { choices.insert( choices.end(), { "expenses", "reciprocal" } ); }
		return choices;
	}
	if ( stage == "maps" || stage == "battle_maps" ) { return { "decline", "share_maps" }; }
	if ( stage == "treaty" || stage == "blood_truce" ) { return { "accept", "decline" }; }
	if ( stage == "confirm_vendetta" || stage == "confirm_treaty_cancel" || stage == "confirm_surrender" ) {
		return { "cancel", "confirm" };
	}
	if ( stage == "business" ) {
		std::vector< std::string > choices{ "end_call", "proposal" };
		if ( Query( a, b, PACT ) ) { choices.push_back( "cancel_pact" ); }
		if ( Get( a, b ).visits > 0 ) {
			const auto status = Query( a, b, 31 );
			if ( status & VENDETTA ) { choices.insert( choices.end(), { "offer_truce", "surrender" } ); }
			else if ( !( status & PACT ) ) {
				if ( status & TREATY ) { choices.push_back( "cancel_treaty" ); }
				else { choices.push_back( "propose_treaty" ); }
				choices.push_back( "declare_vendetta" );
			}
		}
		if ( !Targets( c, "battle_plans" ).empty() ) { choices.push_back( "battle_plans" ); }
		if ( !Targets( c, "call_off_vendetta" ).empty() ) { choices.push_back( "call_off_vendetta" ); }
		choices.push_back( "protest_territory" );
		return choices;
	}
	if ( stage == "proposal" ) {
		std::vector< std::string > choices{ "cancel", "gift" };
		if ( Query( a, b, TREATY ) && !Query( a, b, PACT ) ) { choices.push_back( "pact" ); }
		if ( c.credits[ b ] >= 3 && std::ranges::none_of( loans, [ & ]( const Loan& loan ) { return loan.borrower == a && loan.lender == b; } ) ) { choices.push_back( "loan" ); }
		if ( !Targets( c, "joint_attack" ).empty() && Tradable( c, a, b ) >= 0 ) { choices.push_back( "joint_attack" ); }
		return choices;
	}
	if ( stage == "gift" ) {
		std::vector< std::string > choices{ "cancel" };
		if ( Tradable( c, a, b ) >= 0 ) { choices.insert( choices.end(), { "some_research", "gift_research" } ); }
		choices.push_back( "gift_energy" );
		if ( !c.owned_units[ a ].empty() ) { choices.push_back( "gift_unit" ); }
		if ( !c.owned_bases[ a ].empty() ) { choices.push_back( "gift_base" ); }
		return choices;
	}
	if ( stage == "gift_unit" || stage == "gift_base" ) {
		std::vector< std::string > choices{ "cancel" };
		for ( const auto id : ( stage == "gift_unit" ? c.owned_units[ a ] : c.owned_bases[ a ] ) ) {
			choices.push_back( ( stage == "gift_unit" ? "unit_" : "base_" ) + std::to_string( id ) );
		}
		return choices;
	}
	if ( stage == "some_research" ) {
		std::vector< std::string > choices{ "cancel" };
		for ( const int tech : c.technologies[ a ] ) {
			if ( CanGive( c, a, b, tech ) ) { choices.push_back( "tech_" + std::to_string( tech ) ); }
		}
		return choices;
	}
	if ( stage == "energy_amount" ) {
		std::vector< std::string > choices;
		for ( int amount : { 100, 50, 25, 0 } ) {
			if ( CanPay( c, a, b, amount ) ) { choices.push_back( "energy_" + std::to_string( amount ) ); }
		}
		return choices;
	}
	if ( stage == "pact_terms" ) { return { "cancel", "goodwill", "threat" }; }
	if ( stage == "pact_cancel" ) { return { "retain", "dissolve" }; }
	if ( stage == "loan_terms" ) { return { "cancel", "loan_payments" }; }
	if ( stage == "loan_offer" ) {
		std::vector< std::string > choices{ "decline" };
		if ( s.loan > 0 && CanPay( c, b, a, s.loan ) ) { choices.push_back( "accept" ); }
		return choices;
	}
	if ( stage == "joint_attack" || stage == "call_off_vendetta" ) {
		std::vector< std::string > choices;
		for ( const auto target : Targets( c, stage ) ) { choices.push_back( "target_" + std::to_string( target ) ); }
		choices.push_back( "cancel" );
		return choices;
	}
	if ( stage == "joint_terms" ) { return { "cancel", "name_price" }; }
	throw std::logic_error( "Unknown diplomacy stage" );
}

std::vector< Effect > State::Choose( const std::string& action, const Context& c ) {
	Require( Contains( Choices( c ), action ), "Diplomatic response is unavailable" );
	auto& s = m_session;
	const int a = s.actor, b = s.peer;
	auto& reply = m_relationships[ b ][ a + 1 ];
	const auto stage = s.stage;
	std::vector< Effect > effects;
	auto share = [ & ]( int from, int to ) { effects.push_back( { EffectKind::SHARE_MAPS, from, to } ); };
	auto give = [ & ]( int from, int to, int tech ) { effects.push_back( { EffectKind::TECHNOLOGY, from, to, tech } ); };
	auto business = [ & ]( bool spent ) {
		if ( spent ) { Increase( reply.patience ); }
		s.stage = "business";
	};

	if ( stage == "incoming" ) {
		if ( action == "open_channel" ) { s.stage = "greeting"; }
		else {
			if ( !( Query( a, b, VENDETTA | TREATY | PACT ) ) ) { Both( 0x10000 | TRUCE, true ); }
			Close( c );
		}
	}
	else if ( stage == "greeting" ) {
		if ( Get( a, b ).visits > 0 || Query( a, b, PACT | TREATY ) ) { business( false ); }
		else {
			const auto targets = Targets( c, "frequency" );
			if ( s.incoming && !targets.empty() && CanPay( c, a, b, 10 ) ) {
				s.target = targets.front();
				s.stage = "frequency";
			}
			else { OfferBarter( c ); }
		}
	}
	else if ( stage == "frequency" ) {
		if ( action == "buy_frequency" ) {
			SetFlags( a, s.target, COMMLINK, true );
			SetFlags( s.target, a, COMMLINK, true );
			Both( 0x01000000, true );
			effects.push_back( { EffectKind::ENERGY, a, b, 10 } );
			if ( reply.friction > 0 ) { --reply.friction; }
		}
		OfferBarter( c );
	}
	else if ( stage == "barter" ) {
		if ( action == "exchange" ) {
			give( b, a, s.offered_tech );
			give( a, b, s.requested_tech );
			Both( 0x01000000, true );
			m_relationships[ a ][ b + 1 ].agenda |= 0x180;
			reply.agenda |= 0x180;
			s.stage = "acquisition";
		}
		else { s.stage = Query( a, b, VENDETTA ) ? "demand" : "appeal"; }
	}
	else if ( stage == "acquisition" ) {
		reply.friction = 0;
		s.stage = "maps";
	}
	else if ( stage == "maps" ) {
		if ( action == "share_maps" ) { share( a, b ); }
		if ( Query( a, b, VENDETTA ) ) { s.stage = "blood_truce"; }
		else { OfferTreaty(); }
	}
	else if ( stage == "demand" || stage == "appeal" || stage == "expenses" || stage == "reciprocal" ) {
		if ( action == "expenses" || action == "reciprocal" ) { s.stage = action; }
		else {
			if ( action == "transmit" ) {
				give( a, b, s.requested_tech );
				Both( 0x05000000, true );
			}
			else { Both( 0x01000000, false ); }
			if ( stage == "demand" ) { s.stage = "blood_truce"; }
			else { OfferTreaty(); }
		}
	}
	else if ( stage == "blood_truce" ) {
		if ( action == "accept" ) {
			Both( VENDETTA, false );
			Both( 0x200 | TRUCE, true );
			s.stage = "truce_ack";
		}
		else { Close( c ); }
	}
	else if ( stage == "truce_ack" ) { OfferTreaty(); }
	else if ( stage == "treaty" ) {
		if ( action == "accept" ) {
			Both( VENDETTA | 0x10000, false );
			Both( 0x01000200 | TREATY | TRUCE, true );
			m_relationships[ a ][ b + 1 ].last_spoke = c.turn;
			s.stage = "treaty_ack";
		}
		else { business( false ); }
	}
	else if ( stage == "treaty_ack" ) { s.stage = "commerce"; }
	else if ( stage == "commerce" ) { business( false ); }
	else if ( stage == "business" ) {
		if ( action == "end_call" ) { Close( c ); }
		else if ( action == "protest_territory" ) {
			const auto status = Query( b, a, PACT | TREATY | VENDETTA );
			s.stage = ( status & ( PACT | TREATY ) ) && !( status & VENDETTA ) ? "territory_withdraw" : "territory_refused";
		}
		else if ( action == "cancel_pact" ) { s.stage = "pact_cancel"; }
		else if ( action == "battle_plans" ) { s.stage = "battle_maps"; }
		else if ( action == "offer_truce" ) { s.stage = "blood_truce"; }
		else if ( action == "propose_treaty" ) { OfferTreaty(); }
		else if ( action == "cancel_treaty" ) { s.stage = "confirm_treaty_cancel"; }
		else if ( action == "declare_vendetta" ) { s.stage = "confirm_vendetta"; }
		else if ( action == "surrender" ) { s.stage = "confirm_surrender"; }
		else { s.stage = action; }
	}
	else if ( action == "cancel" ) { business( true ); }
	else if ( stage == "confirm_treaty_cancel" ) {
		Both( TREATY, false );
		Both( TRUCE, true );
		s.stage = "treaty_cancelled";
	}
	else if ( stage == "confirm_vendetta" ) {
		Both( TREATY | PACT | TRUCE, false );
		Both( VENDETTA, true );
		s.stage = "vendetta_declared";
	}
	else if ( stage == "confirm_surrender" ) {
		Both( VENDETTA, false );
		Both( PACT | TREATY | TRUCE, true );
		m_relationships[ a ][ b + 1 ].surrendered = true;
		s.stage = "surrendered";
	}
	else if ( stage == "surrendered" ) {
		share( b, a );
		s.stage = "pact_maps";
	}
	else if ( stage == "territory_withdraw" || stage == "territory_refused" ) {
		if ( stage == "territory_withdraw" ) { effects.push_back( { EffectKind::WITHDRAW, b, a } ); }
		business( true );
	}
	else if ( stage == "vendetta_declared" ) { Close( c ); }
	else if ( stage == "treaty_cancelled" ) { business( true ); }
	else if ( stage == "proposal" ) {
		if ( action == "pact" || action == "loan" ) { s.stage = action + "_terms"; }
		else { s.stage = action; }
	}
	else if ( stage == "gift" || stage == "some_research" ) {
		if ( action == "gift_research" || stage == "some_research" ) {
			for ( const auto tech : c.technologies[ a ] ) {
				if ( CanGive( c, a, b, tech ) && ( action == "gift_research" || action == "tech_" + std::to_string( tech ) ) ) { give( a, b, tech ); }
			}
			reply.friction = reply.friction > 5 ? reply.friction - 5 : 0;
			s.stage = "gift_received";
		}
		else if ( action == "gift_energy" ) { s.stage = "energy_amount"; }
		else { s.stage = action; }
	}
	else if ( stage == "energy_amount" ) {
		const auto amount = std::stoll( action.substr( 7 ) );
		if ( amount ) {
			effects.push_back( { EffectKind::ENERGY, a, b, amount } );
			if ( reply.friction > 0 ) { --reply.friction; }
		}
		business( false );
	}
	else if ( stage == "gift_base" || stage == "gift_unit" ) {
		const auto id = std::stoll( action.substr( 5 ) );
		effects.push_back( { stage == "gift_unit" ? EffectKind::UNIT : EffectKind::BASE, a, b, id } );
		s.stage = "gift_received";
	}
	else if ( stage == "gift_received" ) { business( false ); }
	else if ( stage == "loan_terms" ) {
		s.loan = c.credits[ b ] / 3;
		s.stage = "loan_offer";
	}
	else if ( stage == "loan_offer" ) {
		if ( action == "accept" ) {
			effects.push_back( { EffectKind::ENERGY, b, a, s.loan } );
			loans.push_back( { a, b, Installment( s.loan ), LOAN_TERM } );
		}
		business( true );
	}
	else if ( stage == "pact_terms" ) {
		if ( action == "threat" ) {
			Increase( reply.friction, 2 );
			Increase( reply.patience, 3 );
			s.stage = "threat_reply";
		}
		else if ( c.accept_goodwill && Query( a, b, TREATY ) && Query( b, a, TREATY ) ) {
			Both( PACT, true );
			s.stage = "pact_accepted";
		}
		else { s.stage = "pact_refused"; }
	}
	else if ( stage == "threat_reply" ) {
		Increase( reply.patience );
		s.stage = "farewell";
	}
	else if ( stage == "farewell" ) { Close( c ); }
	else if ( stage == "pact_accepted" ) {
		share( b, a );
		s.stage = "pact_maps";
	}
	else if ( stage == "pact_maps" ) { s.stage = "pact_summary"; }
	else if ( stage == "pact_summary" || stage == "pact_refused" ) { business( true ); }
	else if ( stage == "pact_cancel" ) {
		if ( action == "dissolve" ) {
			Both( PACT | 0x01000000, false );
			m_relationships[ a ][ b + 1 ].surrendered = false;
			m_relationships[ b ][ a + 1 ].surrendered = false;
			s.stage = "pact_dissolved";
		}
		else { s.stage = "pact_retained"; }
	}
	else if ( stage == "pact_retained" ) { business( false ); }
	else if ( stage == "pact_dissolved" ) {
		effects.push_back( { EffectKind::WITHDRAW, b, a } );
		effects.push_back( { EffectKind::WITHDRAW, a, b } );
		s.stage = "withdrawal";
	}
	else if ( stage == "withdrawal" ) { business( true ); }
	else if ( stage == "joint_attack" || stage == "call_off_vendetta" ) {
		s.target = std::stoi( action.substr( 7 ) );
		if ( stage == "joint_attack" ) { s.stage = "joint_terms"; }
		else if ( Query( b, s.target, 0x40 ) ) { s.stage = "call_off_refused"; }
		else {
			SetFlags( b, s.target, 0x04000000, true );
			s.stage = "call_off_pledge";
		}
	}
	else if ( stage == "joint_terms" ) {
		s.requested_tech = Tradable( c, a, b );
		s.stage = "joint_price";
	}
	else if ( stage == "joint_price" ) {
		if ( action == "transmit" ) {
			Require( Contains( Targets( c, "joint_attack" ), s.target ), "Joint attack target is unavailable" );
			give( a, b, s.requested_tech );
			SetFlags( b, a, 0x80, true );
			for ( const bool reverse : { false, true } ) {
				const int from = reverse ? s.target : b, to = reverse ? b : s.target;
				SetFlags( from, to, PACT | TRUCE | TREATY, false );
				SetFlags( from, to, 0x80000100u | VENDETTA | ( reverse ? 0u : 0x40u ), true );
			}
			s.stage = "joint_accepted";
		}
		else { business( true ); }
	}
	else if ( stage == "joint_accepted" ) { business( true ); }
	else if ( stage == "battle_maps" ) {
		if ( action == "share_maps" ) { share( b, a ); }
		s.stage = "battle_deferred";
	}
	else if ( stage == "battle_deferred" || stage == "call_off_refused" ) { business( true ); }
	else if ( stage == "call_off_pledge" ) {
		Require( Contains( Targets( c, "call_off_vendetta" ), s.target ), "Vendetta target is unavailable" );
		SetFlags( b, s.target, VENDETTA, false );
		SetFlags( s.target, b, VENDETTA, false );
		SetFlags( b, s.target, TREATY, true );
		SetFlags( s.target, b, TREATY, true );
		business( true );
	}
	else { throw std::logic_error( "Unhandled diplomatic response" ); }
	return effects;
}

}// namespace game::backend::diplomacy
