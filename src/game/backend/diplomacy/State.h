#pragma once

#include "types/Buffer.h"
#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace game::backend::diplomacy {

// Playable IDs use the same zero-based slot convention as Game. The -1 target
// represents the native guard column present in the original relationship table.
struct Relationship {
	uint32_t status = 0, agenda = 0;
	int32_t native_counter = 0, friction = 7, patience = 0;
	int64_t last_spoke = -1;
	uint32_t visits = 0;
	bool surrendered = false;
};
struct Context {
	int64_t turn = 0;
	bool accept_goodwill = false;
	std::array< bool, 7 > live = {};
	std::array< int64_t, 7 > credits = {};
	std::array< std::vector< int >, 7 > technologies = {};
	std::array< std::vector< int64_t >, 7 > owned_units = {}, owned_bases = {};
};
enum class EffectKind { ENERGY,
						TECHNOLOGY,
						SHARE_MAPS,
						WITHDRAW,
						UNIT,
						BASE };
struct Effect {
	EffectKind kind;
	int from, to;
	int64_t value = 0;// positive transfer amount or technology ID
};
struct Loan {
	int borrower, lender;
	int64_t installment;
	int payments_left;
};
struct Session {
	int actor = -1, peer = -1, target = -1;
	int offered_tech = -1, requested_tech = -1;
	int64_t loan = 0;
	bool incoming = false;
	std::string stage = "closed";
};
class State {
public:
	static constexpr uint32_t PACT = 1, TREATY = 2, TRUCE = 4, COMMLINK = 8, VENDETTA = 16;
	const Relationship& Get( int from, int to ) const;
	void Set( int from, int to, const Relationship& value );
	uint32_t Query( int from, int to, uint32_t mask ) const;
	void SetFlags( int from, int to, uint32_t mask, bool enabled );
	const Session& Current() const { return m_session; }
	void Start( int actor, int peer, bool incoming, const Context& context );
	std::vector< std::string > Choices( const Context& context ) const;
	std::vector< Effect > Choose( const std::string& action, const Context& context );
	void SetPersonality( int player, int mask );
	void SetStrategy( int player, int mask );
	int Personality( int player ) const;
	int Strategy( int player ) const;
	void SetSunspotUntil( int64_t turn );
	int64_t SunspotUntil() const { return m_sunspot_until; }
	void AdvanceTurn();// decrement each positive observed bilateral counter
	static constexpr int LOAN_TERM = 100;
	static int64_t Installment( int64_t principal ) { return principal / 50 + ( principal % 50 != 0 ); }
	std::vector< Loan > loans;
	void Clear();
	types::Buffer Serialize() const;
	void Deserialize( types::Buffer buffer );

private:
	std::array< std::array< Relationship, 8 >, 7 > m_relationships = {};
	std::array< int, 7 > m_personality = {}, m_strategy = {};
	int64_t m_sunspot_until = 0;
	Session m_session;
	void OfferTreaty();
	void OfferBarter( const Context& context );
	std::vector< int > Targets( const Context& context, const std::string& purpose ) const;
	void Both( uint32_t bits, bool enabled );
	void Close( const Context& context );
};

}// namespace game::backend::diplomacy
