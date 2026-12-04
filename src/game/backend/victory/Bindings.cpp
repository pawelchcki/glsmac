#include "Victory.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/slot/Slots.h"
#include "gse/context/Context.h"
#include "gse/value/Bool.h"
#include "gse/value/Object.h"

namespace game::backend::victory {
namespace {
using namespace gse::value;
Player* PlayerAt( Game& game, int64_t owner ) {
	auto* state = game.GetState();
	if ( !state || owner < 0 || owner >= 7 || uint64_t( owner ) >= state->m_slots->GetCount() ) { return nullptr; }
	auto& slot = state->m_slots->GetSlot( owner );
	return slot.GetState() == slot::Slot::SS_PLAYER && !slot.HasPlayerFlag( slot::PF_ELIMINATED ) ? slot.GetPlayer() : nullptr;
}

gse::Value* Quote( GSE_CALLABLE, const State& state, Game& game, int64_t owner ) {
	auto* player = PlayerAt( game, owner );
	const bool eligible = player && game.GetState()->m_settings.global.rules.Enabled(rules::CustomRule::EconomicVictory) && game.CanUseCouncil() && player->GetRole() != Player::PR_COMPUTER && !player->IsTurnCompleted() &&
		game.GetTechnologyTable().HasTech( 61, owner + 1 ) && state.Current( game ).kind.empty();
	auto* input = VALUEEXT( Object, GSE_CALL, {
		{ "turn", VALUE( Int,, game.GetTurnId() ) }, { "balance", VALUE( Int,, player ? player->GetEnergyCredits() : 0 ) },
		{ "active", VALUE( Bool,, player && state.markets[owner].stake != 0 ) }, { "eligible", VALUE( Bool,, eligible ) }
	} );
	auto* runtime = ctx->GetVariable( "#js_call", si, ep );
	if ( runtime->type != gse::VT_CALLABLE ) { GSE_ERROR( gse::EC.GAME_ERROR, "Missing victory policy runtime" ); }
	return static_cast<Callable*>( runtime )->Run( GSE_CALL, { VALUE( String,, "game/victory" ), VALUE( String,, "market" ), input } );
}

object_properties_t ScenarioFields( GSE_CALLABLE, const Scenario& s ) {
	return {
		{ "owner", VALUE( Int,, s.owner ) }, { "enemy", VALUE( Int,, s.enemy ) }, { "final_year", VALUE( Int,, s.final_year ) },
		{ "required_objectives", VALUE( Int,, s.required_objectives ) }, { "points_per_objective", VALUE( Int,, s.points_per_objective ) },
		{ "victory_bonus", VALUE( Int,, s.victory_bonus ) }, { "initial_objectives", VALUE( Int,, s.initial_objectives ) },
		{ "cooperative", VALUE( Bool,, s.cooperative ) }, { "cheated", VALUE( Bool,, s.cheated ) }
	};
}
}

gse::Value* State::Wrap( GSE_CALLABLE, Game& game ) {
	using namespace gse::value;
	const object_properties_t api = {
		{ "view", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 0 ); const auto result = Current( game );
			auto fields = ScenarioFields( GSE_CALL, scenario );
			fields.emplace( "kind", VALUE( String,, result.kind ) ); fields.emplace( "winner", VALUE( Int,, result.winner ) );
			fields.emplace( "turn", VALUE( Int,, result.turn ) ); fields.emplace( "continued", VALUE( Bool,, continued ) );
			fields.emplace( "objectives", VALUE( Int,, Objectives( game ) ) );
			return VALUEEXT( Object, GSE_CALL, fields );
		} ) },
		{ "market", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( owner, 0, Int );
			if ( owner < 0 || size_t( owner ) >= markets.size() ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid market owner" ); }
			return VALUEEXT( Object, GSE_CALL, { { "stake", VALUE( Int,, markets[owner].stake ) }, { "deadline", VALUE( Int,, markets[owner].deadline ) } } );
		} ) },
		{ "quote", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( owner, 0, Int ); return Quote( GSE_CALL, *this, game, owner );
		} ) },
		{ "invest", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 3 ); N_GETVALUE( owner, 0, Int ); N_GETVALUE( turn, 1, Int ); N_GETVALUE( price, 2, Int );
			game.CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
			auto* quote = Quote( GSE_CALL, *this, game, owner );
			if ( quote->type != gse::VT_OBJECT ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid economist proposal" ); }
			const auto& fields = static_cast<Object*>( quote )->value;
			N_GETPROP( available, fields, "available", Bool ); N_GETPROP( cost, fields, "cost", Int ); N_GETPROP( deadline, fields, "deadline", Int );
			if ( !available || turn != int64_t( game.GetTurnId() ) || price != cost || cost <= 0 || deadline <= turn ) { GSE_ERROR( gse::EC.INVALID_CALL, "Energy market proposal is stale" ); }
			auto* player = PlayerAt( game, owner );
			const auto token = player->ChangeEnergy( GSE_CALL, -cost, player->GetEnergyCredits(), turn );
			markets[owner] = {deadline, cost}; return VALUE( Int,, token );
		} ) },
		{ "refund", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 4 ); N_GETVALUE( owner, 0, Int ); N_GETVALUE( turn, 1, Int ); N_GETVALUE( deadline, 2, Int ); N_GETVALUE( token, 3, Int );
			game.CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
			auto* player = PlayerAt( game, owner );
			if ( !player || turn != int64_t( game.GetTurnId() ) || !markets[owner].stake || markets[owner].deadline != deadline ) { GSE_ERROR( gse::EC.INVALID_CALL, "Stale market receipt" ); }
			player->RollbackEnergy( GSE_CALL, token ); markets[owner] = {}; return VALUE( Undefined );
		} ) },
		{ "continue_play", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 1 ); N_GETVALUE( turn, 0, Int ); game.CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
			const auto result = Current( game );
			if ( result.kind.empty() || continued || turn != result.turn ) { GSE_ERROR( gse::EC.INVALID_CALL, "Stale victory result" ); }
			const bool dynamic = ending.kind.empty();
			ending = result; continued = true; return VALUE( Bool,, dynamic );
		} ) },
		{ "undo_continue", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( turn, 0, Int ); N_GETVALUE( dynamic, 1, Bool ); game.CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
			if ( !continued || turn != ending.turn || uint64_t( turn ) != game.GetTurnId() ) { GSE_ERROR( gse::EC.INVALID_CALL, "Stale continuation receipt" ); }
			continued = false; if ( dynamic ) { ending = {}; } return VALUE( Undefined );
		} ) },
		{ "set_capture_award", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 2 ); N_GETVALUE( base, 0, Int ); N_GETVALUE( credits, 1, Int );
			game.CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
			if ( base < 0 || uint64_t( base ) > SIZE_MAX || !scenario.target_bases.contains( size_t(base) ) || credits < 0 || credits > INT32_MAX ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid scenario capture award" ); }
			scenario.awards[size_t(base)] = credits; return VALUE( Undefined );
		} ) },
		{ "configure", NATIVE_CALL( this, &game ) {
			N_EXPECT_ARGS( 9 ); N_GETVALUE( owner, 0, Int ); N_GETVALUE( enemy, 1, Int ); N_GETVALUE( year, 2, Int );
			N_GETVALUE( required, 3, Int ); N_GETVALUE( points, 4, Int ); N_GETVALUE( bonus, 5, Int ); N_GETVALUE( initial, 6, Int );
			N_GETVALUE( cooperative, 7, Bool ); N_GETVALUE( cheated, 8, Bool );
			game.CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
			if ( !game.GetState() || game.GetState()->m_connection || owner < -1 || owner > 6 || enemy < -1 || enemy > 6 ||
				( owner >= 0 && owner == enemy ) || required < 0 || year < 0 || initial < 0 || initial > INT32_MAX ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid scenario settings" ); }
			Scenario next = {owner, enemy, year, required, points, bonus, initial, cooperative, cheated, {}, {}};
			if ( scenario.owner == owner && scenario.enemy == enemy ) { next.target_bases = scenario.target_bases; next.awards = scenario.awards; }
			else if ( enemy >= 0 && game.GetBM() ) {
				for ( const auto& [id, city] : game.GetBM()->GetBases() ) {
					if ( city->m_owner->GetIndex() == size_t( enemy ) ) { next.target_bases.insert( id ); }
				}
			}
			auto* old = VALUEEXT( Object, GSE_CALL, ScenarioFields( GSE_CALL, scenario ) );
			scenario = std::move( next ); return old;
		} ) },
	};
	return VALUEEXT( Object, GSE_CALL, api );
}
}
