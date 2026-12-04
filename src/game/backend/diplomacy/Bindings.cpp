#include "Cooperation.h"
#include "World.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/map/Map.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include <limits>
#include <stdexcept>

namespace game::backend::diplomacy {
using namespace gse::value;

namespace {
// The first six UI rows have independently identified relationship bits.
// The remaining checkboxes have their own directed state, independent of
// unidentified high bits in the live relationship word.
constexpr std::array< uint32_t, 6 > status_bits = { State::COMMLINK, State::VENDETTA, State::TRUCE, State::TREATY, State::PACT, 0x1000 };
void CheckPair( GSE_CALLABLE, int64_t actor, int64_t peer ) {
	if ( actor < 0 || actor >= 7 || peer < 0 || peer >= 7 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid faction slot" ); }
}
}// namespace
int World::EditorStatus( int actor, int peer ) const {
	int mask = options[ actor ][ peer ];
	for ( size_t i = 0; i < status_bits.size(); ++i ) {
		if ( state.Query( actor, peer, status_bits[ i ] ) ) { mask |= 1 << i; }
	}
	if ( state.Get( actor, peer ).surrendered ) { mask |= 1 << 8; }
	return mask;
}

void World::Edit( GSE_CALLABLE, Game& game, State& next, EditorOptions& next_options, int64_t caller, const object_properties_t& edit ) {
	N_ARGS
	N_GETPROP( actor, edit, "from", Int );
	N_GETPROP( kind, edit, "kind", String );
	N_GETPROP( rows, edit, "changes", Array );
	N_GETPROP( expected, edit, "revision", Int );
	auto* world = game.GetState();
	if ( !game.CanUseCouncil() || !world || world->m_connection || world->m_settings.local.game_mode != settings::LocalSettings::GM_SINGLEPLAYER || caller != int64_t( game.GetSlotNum() ) || expected != revision || !game.GetPlayer() || game.GetPlayer()->IsTurnCompleted() || game.m_council.state.phase != "idle" || state.Current().stage != "closed" ) {
		throw std::invalid_argument( "Scenario diplomacy edit requires the current local game and revision" );
	}
	auto context = Observe( game );
	if ( actor < 0 || actor >= 7 || !context.live[ actor ] || rows.size() > 7 || rows.empty() ) { throw std::invalid_argument( "Invalid scenario diplomacy editor" ); }
	std::array< bool, 7 > edited = {};
	for ( auto* value : rows ) {
		auto* row = value->Deref();
		if ( row->type != gse::VT_OBJECT ) { throw std::invalid_argument( "Invalid editor row" ); }
		const auto& fields = static_cast< Object* >( row )->value;
		N_GETPROP( peer, fields, "to", Int );
		N_GETPROP( before, fields, "before", Int );
		N_GETPROP( after, fields, "after", Int );
		if ( peer < 0 || peer >= 7 || !context.live[ peer ] || edited[ peer ] || after < 0 || after > ( kind == "sunspots" ? 32767 : 8191 ) ) { throw std::invalid_argument( "Invalid or duplicate editor row" ); }
		edited[ peer ] = true;
		if ( kind == "status" && actor != peer && before == EditorStatus( actor, peer ) ) {
			const int changed = before ^ after;
			for ( size_t i = 0; i < status_bits.size(); ++i ) {
				if ( !( changed & ( 1 << i ) ) ) { continue; }
				const bool enabled = after & ( 1 << i );
				next.SetFlags( actor, peer, status_bits[ i ], enabled );
				if ( i < 5 ) { next.SetFlags( peer, actor, status_bits[ i ], enabled ); }
			}
			if ( changed & ( 1 << 8 ) ) {
				auto relation = next.Get( actor, peer );
				relation.surrendered = after & ( 1 << 8 );
				next.Set( actor, peer, relation );
			}
			next_options[ actor ][ peer ] = after & ~319;
		}
		else if ( kind == "sunspots" && peer == actor && peer == caller && before == std::max< int64_t >( 0, state.SunspotUntil() - int64_t( game.GetTurnId() ) + ( state.SunspotUntil() ? 1 : 0 ) ) ) {
			next.SetSunspotUntil( after ? int64_t( game.GetTurnId() ) + after - 1 : 0 );
		}
		else if ( kind == "personality" && peer == actor && before == next.Personality( actor ) ) {
			next.SetPersonality( actor, after );
		}
		else if ( kind == "strategy" && peer == actor && before == next.Strategy( actor ) ) {
			next.SetStrategy( actor, after );
		}
		else { throw std::invalid_argument( "The scenario row changed or does not belong to this editor" ); }
	}
}

int64_t World::Apply( GSE_CALLABLE, Game& game, State next, const EditorOptions& next_options, const std::vector< Effect >& effects ) {
	if ( next_token == std::numeric_limits< int64_t >::max() || revision >= std::numeric_limits< int64_t >::max() - 1 ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Diplomatic transaction identity exhausted" );
	}
	const auto token = ++next_token;
	auto& undo = changes[ token ];
	undo.previous = state;
	undo.options = options;
	undo.revision = revision;
	undo.event = game.m_applying_event_id;
	undo.energy.reserve( effects.size() * 2 );
	try {
		ApplyEffects( GSE_CALL, game, undo, effects );
		if ( undo.knowledge ) { undo.expected_knowledge = knowledge; }
		for ( auto& actor : undo.actors ) {
			actor.expected = actor.base ? base::Base::Serialize( game.GetBM()->GetBase( actor.id ) ).ToString() : unit::Unit::Serialize( game.GetUM()->GetUnit( actor.id ) ).ToString();
		}
		state = std::move( next );
		options = next_options;
		++revision;
	}
	catch ( ... ) {
		Restore( GSE_CALL, game, undo );
		changes.erase( token );
		throw;
	}
	return token;
}

gse::Value* World::Wrap( GSE_CALLABLE, Game& game ) {
	object_properties_t api = {
		{ "allied_report", NATIVE_CALL( &game ){ N_EXPECT_ARGS( 2 );
	N_GETVALUE( a, 0, Int );
	N_GETVALUE( b, 1, Int );
	CheckPair( GSE_CALL, a, b );
	return AlliedReport( GSE_CALL, game, a, b );
})
}// namespace game::backend::diplomacy
,
	{ "commerce", NATIVE_CALL( this, &game ){ N_EXPECT_ARGS( 1 );
N_GETVALUE( id, 0, Int );
return VALUE( Int, , Commerce( *this, game, id ) );
})
}
,
	{ "engage", NATIVE_CALL( this, &game ){ N_EXPECT_ARGS( 2 );
N_GETVALUE( a, 0, Int );
N_GETVALUE( b, 1, Int );
CheckPair( GSE_CALL, a, b );
game.CheckRW( GSE_CALL );
gse::Wrappable::CheckCustomMutation( GSE_CALL );
if ( a == b || !game.CanUseCouncil() || state.Current().stage != "closed" ) {
	GSE_ERROR( gse::EC.INVALID_CALL, "Combat requires distinct factions outside a negotiation" );
}
auto next = state;
const bool hostile = state.Query( a, b, State::VENDETTA ) && state.Query( b, a, State::VENDETTA );
const bool breach = state.Query( b, a, State::PACT | State::TREATY | State::TRUCE );
if ( hostile && !breach ) { return VALUE( Int, , 0 ); }
for ( const auto& [ from, to ] : { std::pair{ a, b }, std::pair{ b, a } } ) {
	auto relation = next.Get( from, to );
	relation.status &= ~( State::PACT | State::TREATY | State::TRUCE );
	relation.status |= State::COMMLINK | State::VENDETTA;
	relation.surrendered = false;
	if ( from == b && breach ) { relation.friction = std::max< int32_t >( relation.friction, 9 ); }
	next.Set( from, to, relation );
}
const auto token = Apply( GSE_CALL, game, std::move( next ), options, {} );
return VALUE( Int, , token );
})
}
,
	{ "flags", NATIVE_CALL( this ){ N_EXPECT_ARGS( 2 );
N_GETVALUE( a, 0, Int );
N_GETVALUE( b, 1, Int );
CheckPair( GSE_CALL, a, b );
return VALUE( Int, , state.Get( a, b ).status );
})
}
,
	{ "editor", NATIVE_CALL( this, &game ){ N_EXPECT_ARGS( 2 );
N_GETVALUE( a, 0, Int );
N_GETVALUE( b, 1, Int );
CheckPair( GSE_CALL, a, b );
return VALUEEXT( Object, GSE_CALL, {
									   { "status", VALUE( Int, , EditorStatus( a, b ) ) },
									   { "personality", VALUE( Int, , state.Personality( a ) ) },
									   { "sunspots", VALUE( Int, , std::max< int64_t >( 0, state.SunspotUntil() - int64_t( game.GetTurnId() ) + ( state.SunspotUntil() ? 1 : 0 ) ) ) },
									   { "strategy", VALUE( Int, , state.Strategy( a ) ) },
									   { "revision", VALUE( Int, , revision ) },
								   } );
})
}
,
	{ "policy_input", NATIVE_CALL( this ){ N_EXPECT_ARGS( 2 );
N_GETVALUE( a, 0, Int );
N_GETVALUE( b, 1, Int );
CheckPair( GSE_CALL, a, b );
const auto& r = state.Get( b, a );
return VALUEEXT( Object, GSE_CALL, {
									   { "schema", VALUE( Int, , 1 ) },
									   { "friction", VALUE( Int, , r.friction ) },
									   { "status", VALUE( Int, , r.status ) },
									   { "personality", VALUE( Int, , state.Personality( b ) ) },
									   { "strategy", VALUE( Int, , state.Strategy( b ) ) },
								   } );
})
}
,
	{ "annual_loan_balance", NATIVE_CALL( this ){ N_EXPECT_ARGS( 1 );
N_GETVALUE( actor, 0, Int );
if ( actor < 0 || actor >= 7 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid loan participant" ); }
int64_t balance = 0;
for ( const auto& loan : state.loans ) {
	if ( loan.lender == actor ) { balance += loan.installment; }
	if ( loan.borrower == actor ) { balance -= loan.installment; }
}
return VALUE( Int, , balance );
})
}
,
	{ "view", NATIVE_CALL( this, &game ){ N_EXPECT_ARGS( 1 );
N_GETVALUE( actor, 0, Int );
const auto& session = state.Current();
const bool own = session.actor == actor && session.stage != "closed";
array_elements_t rows;
if ( own ) {
	for ( const auto& action : state.Choices( Observe( game ) ) ) { rows.push_back( VALUE( String, , action ) ); }
}
return VALUEEXT( Object, GSE_CALL, {
									   { "stage", VALUE( String, , own ? session.stage : "closed" ) },
									   { "peer", VALUE( Int, , own ? session.peer : -1 ) },
									   { "target", VALUE( Int, , own ? session.target : -1 ) },
									   { "loan", VALUE( Int, , own ? session.loan : 0 ) },
									   { "installment", VALUE( Int, , own ? State::Installment( session.loan ) : 0 ) },
									   { "offered_tech", VALUE( Int, , own ? session.offered_tech : -1 ) },
									   { "requested_tech", VALUE( Int, , own ? session.requested_tech : -1 ) },
									   { "choices", VALUE( Array, , rows ) },
									   { "revision", VALUE( Int, , revision ) },
									   { "sunspots", VALUE( Bool, , game.CommunicationsDisrupted() ) },
								   } );
})
}
,
	{ "tile_mask", NATIVE_CALL( this, &game ){ N_EXPECT_ARGS( 2 );
N_GETVALUE( x, 0, Int );
N_GETVALUE( y, 1, Int );
auto* map = game.GetMap();
if ( x < 0 || y < 0 || uint64_t( x ) >= map->GetWidth() || uint64_t( y ) >= map->GetHeight() || ( x ^ y ) % 2 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid map knowledge coordinate" ); }
auto mask = knowledge.Mask( x, y, map->GetWidth(), map->GetHeight() );
const auto index = y * ( map->GetWidth() / 2 ) + x / 2;
for ( size_t owner = 0; owner < social::Relationships::PLAYERS; ++owner ) {
	if ( game.m_relationships.SharedTiles( owner ).contains( index ) ) { mask |= 2u << owner; }
}
return VALUE( Int, , mask );
})
}
,
	{ "rollback", NATIVE_CALL( this, &game ){ N_EXPECT_ARGS( 1 );
N_GETVALUE( token, 0, Int );
game.CheckRW( GSE_CALL );
gse::Wrappable::CheckCustomMutation( GSE_CALL );
const auto it = changes.find( token );
if ( it == changes.end() || it->second.revision + 1 != revision ) { GSE_ERROR( gse::EC.GAME_ERROR, "Diplomacy receipt is stale" ); }
CheckRestore( GSE_CALL, game, it->second );
Restore( GSE_CALL, game, it->second );
changes.erase( it );
return VALUE( Undefined );
})
}
,
}
;
for ( const bool write : { false, true } ) {
	api[ write ? "apply" : "validate" ] = NATIVE_CALL( this, &game, write ) {
		N_EXPECT_ARGS( 5 );
		N_GETVALUE( a, 0, Int );
		N_GETVALUE( b, 1, Int );
		N_GETVALUE( action, 2, String );
		N_GETVALUE( rev, 3, Int );
		N_GETVALUE( goodwill, 4, Bool );
		if ( write ) {
			game.CheckRW( GSE_CALL );
			gse::Wrappable::CheckCustomMutation( GSE_CALL );
		}
		try {
			auto next = state;
			auto effects = Plan( game, next, a, b, action, rev, goodwill );
			if ( write ) {
				const auto token = Apply( GSE_CALL, game, std::move( next ), options, effects );
				return VALUE( Int, , token );
			}
			return VALUE( Undefined );
		}
		catch ( const std::invalid_argument& error ) {
			if ( write ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
			return VALUE( String, , error.what() );
		}
	});
	api[ write ? "apply_edit" : "validate_edit" ] = NATIVE_CALL( this, &game, write ) {
		N_EXPECT_ARGS( 2 );
		N_GETVALUE( caller, 0, Int );
		N_GETVALUE( data, 1, Object );
		if ( write ) {
			game.CheckRW( GSE_CALL );
			gse::Wrappable::CheckCustomMutation( GSE_CALL );
		}
		try {
			auto next = state;
			auto next_options = options;
			Edit( GSE_CALL, game, next, next_options, caller, data );
			if ( write ) {
				const auto token = Apply( GSE_CALL, game, std::move( next ), next_options, {} );
				return VALUE( Int, , token );
			}
			return VALUE( Undefined );
		}
		catch ( const std::invalid_argument& error ) {
			if ( write ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
			return VALUE( String, , error.what() );
		}
	});
}
return VALUEEXT( Object, GSE_CALL, api );
}
}
