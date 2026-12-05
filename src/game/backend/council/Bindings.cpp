#include "Council.h"

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/map/tile/TileManager.h"
#include "game/backend/slot/Slots.h"
#include "gse/context/Context.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include <limits>
#include <stdexcept>

namespace game::backend::council {
namespace {
using namespace gse::value;
using Properties = object_properties_t;

template< typename T, typename V >
gse::Value* ArrayValue( GSE_CALLABLE, const V& data ) {
	array_elements_t result;
	for ( auto v : data ) { result.push_back( VALUE( T, , v ) ); }
	return VALUE( Array, , result );
}

gse::Value* WrapState( GSE_CALLABLE, const State& s ) {
	Properties fields = {
		{ "revision", VALUE( Int, , s.revision ) },
		{ "phase", VALUE( String, , s.phase ) },
		{ "proposal", VALUE( Int, , s.proposal ) },
		{ "governor", VALUE( Int, , s.governor ) },
		{ "convener", VALUE( Int, , s.convener ) },
		{ "winner", VALUE( Int, , s.winner ) },
		{ "outcome", VALUE( Int, , s.outcome ) },
		{ "last_call", VALUE( Int, , s.last_call ) },
		{ "climate_steps", VALUE( Int, , s.climate_steps ) },
		{ "trade", VALUE( Bool, , s.trade ) },
		{ "charter", VALUE( Bool, , s.charter ) },
		{ "salvaged", VALUE( Bool, , s.salvaged ) },
		{ "last_motion", ArrayValue< Int >( GSE_CALL, s.last_motion ) },
		{ "last_calls", ArrayValue< Int >( GSE_CALL, s.last_calls ) },
		{ "votes", ArrayValue< Int >( GSE_CALL, s.votes ) },
		{ "weights", ArrayValue< Int >( GSE_CALL, s.weights ) },
		{ "seated", ArrayValue< Bool >( GSE_CALL, s.seated ) } };
	return VALUEEXT( Object, GSE_CALL, fields );
}

template< typename T >
const auto& Field( GSE_CALLABLE, const Properties& fields, const std::string& key ) {
	auto it = fields.find( key );
	if ( it == fields.end() || it->second->type != T::GetType() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid Council policy field: " + key ); }
	return static_cast< T* >( it->second )->value;
}
template< typename T, typename V >
void ReadArray( GSE_CALLABLE, const Properties& fields, const std::string& key, V& dest ) {
	const auto& items = Field< Array >( GSE_CALL, fields, key );
	if ( items.size() != dest.size() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid Council array size" ); }
	for ( size_t i = 0; i < items.size(); ++i ) {
		if ( items[ i ]->type != T::GetType() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid Council array element" ); }
		dest[ i ] = static_cast< T* >( items[ i ] )->value;
	}
}
State ReadState( GSE_CALLABLE, gse::Value* value ) {
	if ( value->type != gse::VT_OBJECT ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid Council policy result" ); }
	const auto& f = static_cast< Object* >( value )->value;
	State s;
	s.phase = Field< String >( GSE_CALL, f, "phase" );
	s.revision = Field< Int >( GSE_CALL, f, "revision" );
	s.governor = Field< Int >( GSE_CALL, f, "governor" );
	s.proposal = Field< Int >( GSE_CALL, f, "proposal" );
	s.convener = Field< Int >( GSE_CALL, f, "convener" );
	s.winner = Field< Int >( GSE_CALL, f, "winner" );
	s.outcome = Field< Int >( GSE_CALL, f, "outcome" );
	s.last_call = Field< Int >( GSE_CALL, f, "last_call" );
	s.climate_steps = Field< Int >( GSE_CALL, f, "climate_steps" );
	s.charter = Field< Bool >( GSE_CALL, f, "charter" );
	s.trade = Field< Bool >( GSE_CALL, f, "trade" );
	s.salvaged = Field< Bool >( GSE_CALL, f, "salvaged" );
	ReadArray< Int >( GSE_CALL, f, "last_motion", s.last_motion );
	ReadArray< Int >( GSE_CALL, f, "last_calls", s.last_calls );
	ReadArray< Int >( GSE_CALL, f, "votes", s.votes );
	ReadArray< Int >( GSE_CALL, f, "weights", s.weights );
	ReadArray< Bool >( GSE_CALL, f, "seated", s.seated );
	s.Validate();
	return s;
}

Properties Snapshot( GSE_CALLABLE, const State& s, Game& game, int64_t caller ) {
	if ( caller < 0 || caller > 6 ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid Council participant" ); }
	array_elements_t players, technologies;
	const auto* world = game.GetState();
	if ( world ) {
		std::array< int64_t, 7 > population = {};
		std::array< bool, 7 > empath = {};
		if ( game.GetBM() ) {
			for ( const auto& [ id, base ] : game.GetBM()->GetBases() ) {
				const size_t slot = base->m_owner->GetIndex();
				if ( slot >= population.size() ) { continue; }
				population[ slot ] += base->m_pops.size();
				empath[ slot ] |= base->m_facilities.count( "EMPATH_GUILD" ) != 0;
			}
		}
		for ( auto& slot : world->m_slots->GetSlots() ) {
			if ( slot.GetState() != slot::Slot::SS_PLAYER || slot.HasPlayerFlag( slot::PF_ELIMINATED ) || slot.GetIndex() >= population.size() ) { continue; }
			auto* player = slot.GetPlayer();
			const auto id = slot.GetIndex();
			const auto* faction = player->GetFaction();
			if ( !faction ) { continue; }
			const auto identity = faction->GetIdentity();
			const bool known = id == size_t( caller ) || game.GetDiplomacy().Query( caller, id, diplomacy::State::COMMLINK );
			const bool ally = id != size_t( caller ) && game.GetDiplomacy().Query( id, caller, diplomacy::State::PACT );
			players.push_back( VALUEEXT( Object, GSE_CALL, { { "id", VALUE( Int, , id ) }, { "faction", VALUE( String, , faction->m_id ) }, { "name", VALUE( String, , identity[ 0 ].empty() ? player->GetPlayerName() : identity[ 0 ] ) }, { "population", VALUE( Int, , population[ id ] ) }, { "empath", VALUE( Bool, , empath[ id ] ) }, { "human", VALUE( Bool, , player->GetRole() != Player::PR_COMPUTER ) }, { "completed", VALUE( Bool, , player->IsTurnCompleted() ) }, { "known", VALUE( Bool, , known ) }, { "ally", VALUE( Bool, , ally ) } } ) );
		}
		for ( const auto tech : { 17, 41, 61, 62, 77 } ) {
			if ( game.GetTechnologyTable().HasTech( tech, caller + 1 ) ) { technologies.push_back( VALUE( Int, , tech ) ); }
		}
	}
	const bool hotseat = world && world->IsHotseat();
	return { { "state", WrapState( GSE_CALL, s ) }, { "players", VALUE( Array, , players ) }, { "technologies", VALUE( Array, , technologies ) }, { "caller", VALUE( Int, , caller ) }, { "turn", VALUE( Int, , game.GetTurnId() ) }, { "playable", VALUE( Bool, , game.CanUseCouncil() && game.GetDiplomacy().Current().stage == "closed" && !hotseat ) }, { "diplomatic_victory", VALUE( Bool, , game.GetState() && game.GetState()->m_settings.global.rules.Enabled( rules::CustomRule::DiplomaticVictory ) ) } };
}
gse::Value* Policy( GSE_CALLABLE, const std::string& function, const Properties& input ) {
	auto* builtin = ctx->GetVariable( "#js_call", si, ep );
	if ( builtin->type != gse::VT_CALLABLE ) { GSE_ERROR( gse::EC.GAME_ERROR, "Missing Council policy runtime" ); }
	return static_cast< Callable* >( builtin )->Run( GSE_CALL, { VALUE( String, , "game/council" ), VALUE( String, , function ), VALUEEXT( Object, GSE_CALL, input ) } );
}
Player* Participant( Game& game, size_t i ) {
	auto* world = game.GetState();
	if ( !world || world->m_slots->GetCount() <= i ) { return nullptr; }
	auto& slot = world->m_slots->GetSlot( i );
	return slot.GetState() == slot::Slot::SS_PLAYER && !slot.HasPlayerFlag( slot::PF_ELIMINATED ) ? slot.GetPlayer() : nullptr;
}
void UndoEffects( GSE_CALLABLE, Game& game, const Council::Receipt& receipt ) {
	if ( receipt.introduced && game.GetDiplomacyRevision() != receipt.diplomacy_revision + 1 ) { GSE_ERROR( gse::EC.GAME_ERROR, "Diplomatic contacts changed after the Council opened" ); }
	for ( size_t i = 0; i < 7; ++i ) {
		if ( !receipt.energy[ i ] ) { continue; }
		auto* p = Participant( game, i );
		if ( !p || p->GetEnergyRevision() != receipt.energy[ i ] ) { GSE_ERROR( gse::EC.GAME_ERROR, "Council award receipt is stale" ); }
	}
	if ( receipt.terrain ) { game.GetTM()->RollbackCouncilClimate( GSE_CALL, receipt.terrain ); }
	for ( size_t i = 0; i < 7; ++i ) {
		if ( receipt.energy[ i ] ) { Participant( game, i )->RollbackEnergy( GSE_CALL, receipt.energy[ i ] ); }
		for ( size_t j = 0; j < 7; ++j ) {
			if ( receipt.contacts_added[ i ][ j ] ) { game.GetDiplomacy().SetFlags( i, j, diplomacy::State::COMMLINK, false ); }
		}
	}
	if ( receipt.introduced ) { game.GetDiplomacyRevision() = receipt.diplomacy_revision; }
}
void ApplyEffects( GSE_CALLABLE, Game& game, const State& next, Council::Receipt& receipt ) {
	const auto& old = receipt.previous;
	if ( ( old.phase == "idle" || old.phase == "notice" ) && next.phase == "ballot" ) {
		receipt.diplomacy_revision = game.GetDiplomacyRevision();
		if ( receipt.diplomacy_revision == std::numeric_limits< int64_t >::max() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Diplomatic revision exhausted" ); }
		for ( size_t i = 0; i < 7; ++i ) {
			for ( size_t j = 0; j < 7; ++j ) {
				if ( i == j || !next.seated[ i ] || !next.seated[ j ] || game.GetDiplomacy().Query( i, j, diplomacy::State::COMMLINK ) ) { continue; }
				game.GetDiplomacy().SetFlags( i, j, diplomacy::State::COMMLINK, true );
				receipt.contacts_added[ i ][ j ] = true;
				receipt.introduced = true;
			}
		}
		if ( receipt.introduced ) { ++game.GetDiplomacyRevision(); }
	}
	if ( next.climate_steps != old.climate_steps ) { receipt.terrain = game.GetTM()->ApplyCouncilClimate( GSE_CALL, next.climate_steps > old.climate_steps ); }
	if ( !old.salvaged && next.salvaged ) {
		try {
			for ( size_t i = 0; i < 7; ++i ) {
				if ( !next.seated[ i ] ) { continue; }
				auto* player = Participant( game, i );
				if ( !player ) { GSE_ERROR( gse::EC.GAME_ERROR, "Council award participant has left" ); }
				receipt.energy[ i ] = player->ChangeEnergy( GSE_CALL, 500, player->GetEnergyCredits(), receipt.turn );
			}
		}
		catch ( ... ) {
			UndoEffects( GSE_CALL, game, receipt );
			throw;
		}
	}
}
}// namespace

gse::Value* Wrap( GSE_CALLABLE, Council& council, Game& game ) {
	const auto command = [ &council, &game ]( GSE_CALLABLE, const function_arguments_t& arguments, bool apply ) -> gse::Value* {
		N_EXPECT_ARGS( 5 );
		N_GETVALUE( caller, 0, Int );
		N_GETVALUE( turn, 1, Int );
		N_GETVALUE( revision, 2, Int );
		N_GETVALUE( action, 3, String );
		N_GETVALUE( value, 4, Int );
		if ( apply ) {
			game.CheckRW( GSE_CALL );
			gse::Wrappable::CheckCustomMutation( GSE_CALL );
		}
		auto snapshot = Snapshot( GSE_CALL, council.state, game, caller );
		snapshot[ "expected_turn" ] = VALUE( Int, , turn );
		snapshot[ "revision" ] = VALUE( Int, , revision );
		snapshot[ "action" ] = VALUE( String, , action );
		snapshot[ "value" ] = VALUE( Int, , value );
		if ( !apply ) { return Policy( GSE_CALL, "validate", snapshot ); }
		if ( council.next_token == std::numeric_limits< int64_t >::max() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Council transaction IDs exhausted" ); }
		auto next = ReadState( GSE_CALL, Policy( GSE_CALL, "plan", snapshot ) );
		Council::Receipt receipt;
		receipt.turn = turn;
		receipt.token = council.next_token + 1;
		receipt.previous = council.state;
		auto* token = VALUE( Int, , receipt.token );
		ApplyEffects( GSE_CALL, game, next, receipt );
		council.next_token = receipt.token;
		council.receipt = std::move( receipt );
		council.state = std::move( next );
		return token;
	};
	const Properties api = {
		{ "revision", NATIVE_CALL( &council ){ N_EXPECT_ARGS( 0 );
	return VALUE( Int, , council.state.revision );
} )
}// namespace game::backend::council
,
	{ "interrupt", NATIVE_CALL( &council, &game ){ N_EXPECT_ARGS( 1 );
N_GETVALUE( caller, 0, Int );
if ( council.state.phase != "idle" || council.state.proposal != 3 || council.state.outcome != -1 || council.state.governor >= 0 || !game.CanUseCouncil() || game.GetDiplomacy().Current().stage != "closed" ) { return VALUE( Undefined ); }
auto* view = Policy( GSE_CALL, "view", Snapshot( GSE_CALL, council.state, game, caller ) );
const auto& data = static_cast< Object* >( view )->value;
return Field< Int >( GSE_CALL, data, "incoming_convener" ) >= 0 ? view : VALUE( Undefined );
} )
}
,
	{ "view", NATIVE_CALL( &council, &game ){ N_EXPECT_ARGS( 1 );
N_GETVALUE( caller, 0, Int );
return Policy( GSE_CALL, "view", Snapshot( GSE_CALL, council.state, game, caller ) );
} )
}
,
	{ "validate", NATIVE_CALL( command ){ return command( GSE_CALL, arguments, false );
} )
}
,
	{ "apply", NATIVE_CALL( command ){ return command( GSE_CALL, arguments, true );
} )
}
,
{
	"rollback", NATIVE_CALL( &council, &game ) {
		N_EXPECT_ARGS( 1 );
		N_GETVALUE( token, 0, Int );
		game.CheckRW( GSE_CALL );
		gse::Wrappable::CheckCustomMutation( GSE_CALL );
		const auto& receipt = council.receipt;
		if ( token <= 0 || token != receipt.token || uint64_t( receipt.turn ) != game.GetTurnId() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Stale Council receipt" ); }
		UndoEffects( GSE_CALL, game, receipt );
		council.state = std::move( council.receipt.previous );
		council.receipt = {};
		return VALUE( Undefined );
	} )
}
}
;
return VALUEEXT( Object, GSE_CALL, api );
}
}
