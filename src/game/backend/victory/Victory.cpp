#include "Victory.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/base/SecretProjects.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"

#include "gse/value/Int.h"
#include "gse/value/Object.h"

#include <algorithm>
#include <limits>
#include <stdexcept>

namespace game::backend::victory {
namespace {
bool SlotNumber( int64_t n ) { return n >= -1 && n < 7; }
}// namespace

int64_t State::Objectives( Game& game ) const {
	int64_t count = scenario.initial_objectives;
	if ( scenario.owner < 0 || !game.GetBM() || !game.GetUM() ) { return count; }
	int64_t flags = 0;
	if ( auto* settings = game.CustomGet( "scenario_settings" ); settings && settings->type == gse::VT_OBJECT ) {
		const auto& fields = static_cast< gse::value::Object* >( settings )->value;
		const auto found = fields.find( "victory" );
		if ( found != fields.end() && found->second->type == gse::VT_INT ) { flags = static_cast< gse::value::Int* >( found->second )->value; }
	}
	const size_t owner = scenario.owner;
	for ( const auto& [ id, city ] : game.GetBM()->GetBases() ) {
		if ( city->m_owner->GetIndex() != owner ) { continue; }
		if ( ( flags & ( 1 << 4 ) ) || scenario.target_bases.contains( id ) ) { ++count; }
		if ( flags & ( 1 << 9 ) ) { count += city->m_pops.size(); }
		for ( const auto& [ name, definition ] : city->m_facilities ) {
			const auto bit = base::IsSecretProject( name ) ? 3 : 6;
			if ( flags & ( 1 << bit ) ) { ++count; }
		}
	}
	for ( const auto& [ id, actor ] : game.GetUM()->GetUnits() ) {
		if ( actor->m_owner->GetIndex() != owner || !actor->CountsAsObjective() ) { continue; }
		const auto* city = actor->GetTile()->base;
		if ( flags & 3 ) {
			if ( !city || city->m_owner->GetIndex() != owner ) { continue; }
			if ( ( flags & 1 ) && !( flags & ( 1 << 4 ) ) && !scenario.target_bases.contains( city->m_id ) ) { continue; }
			if ( ( flags & 2 ) && !city->m_facilities.contains( "HEADQUARTERS" ) ) { continue; }
		}
		++count;
	}
	if ( flags & ( 1 << 10 ) ) {
		for ( int id = 0; id < technology::Table::COUNT; ++id ) { count += game.GetTechnologyTable().HasTech( id, owner + 1 ); }
	}
	if ( flags & ( 1 << 8 ) && game.GetState() && owner < game.GetState()->m_slots->GetCount() ) {
		const auto& slot = game.GetState()->m_slots->GetSlot( owner );
		if ( slot.GetState() == slot::Slot::SS_PLAYER ) {
			count += std::min< int64_t >( slot.GetPlayer()->GetEnergyCredits(), std::numeric_limits< int64_t >::max() - count );
		}
	}
	return count;
}

Result State::Current( Game& game ) const {
	if ( !ending.kind.empty() ) { return ending; }
	const auto turn = int64_t( game.GetTurnId() );
	const auto* world = game.GetState();
	if ( world && !world->m_connection && world->m_slots->GetCount() ) {
		const auto& human = world->m_slots->GetSlot( 0 );
		if ( human.GetState() == slot::Slot::SS_PLAYER && human.GetPlayer()->GetRole() == Player::PR_SINGLE && human.HasPlayerFlag( slot::PF_ELIMINATED ) ) { return { "defeat", -1, turn }; }
	}
	const auto elected = game.GetCouncilState().winner;
	if ( world && world->m_settings.global.rules.Enabled( rules::CustomRule::DiplomaticVictory ) && elected >= 0 ) { return { "diplomatic", elected, turn }; }
	if ( const auto* city = base::ProjectCity( &game, "ASCENT_TO_TRANSCENDENCE" ); city && world && world->m_settings.global.rules.Enabled( rules::CustomRule::Transcendence ) ) {
		return { "transcendence", int64_t( city->m_owner->GetIndex() ), turn };
	}
	return {};
}

void State::Advance( Game& game ) {
	ending = Current( game );
	if ( !ending.kind.empty() || !game.GetState() ) { return; }
	const auto turn = int64_t( game.GetTurnId() );
	const auto& ruleset = game.GetState()->m_settings.global.rules;
	std::vector< int64_t > living;
	bool eliminated = false;
	for ( const auto& slot : game.GetState()->m_slots->GetSlots() ) {
		if ( slot.GetState() != slot::Slot::SS_PLAYER || slot.GetIndex() >= markets.size() ) { continue; }
		if ( slot.HasPlayerFlag( slot::PF_ELIMINATED ) ) {
			eliminated = true;
			continue;
		}
		const auto owner = int64_t( slot.GetIndex() );
		living.push_back( owner );
		const auto& market = markets[ owner ];
		if ( ruleset.Enabled( rules::CustomRule::EconomicVictory ) && market.deadline && turn >= market.deadline ) {
			ending = { "economic", owner, turn };
			return;
		}
	}
	if ( scenario.owner >= 0 ) {
		const auto objectives = Objectives( game );
		const bool reached = objectives >= scenario.required_objectives;
		if ( reached || game.GetMissionYear() >= scenario.final_year ) {
			ending = { reached ? "scenario_victory" : "scenario_defeat", reached ? scenario.owner : -1, turn };
		}
		return;
	}
	if ( ruleset.Enabled( rules::CustomRule::Conquest ) && eliminated && living.size() == 1 ) { ending = { "conquest", living.front(), turn }; }
	if ( ruleset.Enabled( rules::CustomRule::CooperativeVictory ) && scenario.cooperative && living.size() > 1 ) {
		for ( const auto a : living ) {
			for ( const auto b : living ) {
				if ( a != b && !game.GetDiplomacy().Query( a, b, diplomacy::State::PACT ) ) { return; }
			}
		}
		ending = { "cooperative", living.front(), turn };
	}
}

types::Buffer State::Serialize() const {
	types::Buffer b;
	b.WriteInt( 1 );
	for ( const auto& market : markets ) {
		b.WriteInt( market.deadline );
		b.WriteInt( market.stake );
	}
	b.WriteString( ending.kind );
	b.WriteInt( ending.winner );
	b.WriteInt( ending.turn );
	b.WriteBool( continued );
	for ( auto v : { scenario.owner, scenario.enemy, scenario.final_year, scenario.required_objectives,
					 scenario.points_per_objective, scenario.victory_bonus, scenario.initial_objectives } ) { b.WriteInt( v ); }
	b.WriteBool( scenario.cooperative );
	b.WriteBool( scenario.cheated );
	b.WriteInt( scenario.target_bases.size() );
	for ( auto id : scenario.target_bases ) {
		b.WriteInt( id );
		const auto award = scenario.awards.find( id );
		b.WriteInt( award == scenario.awards.end() ? 0 : award->second );
	}
	return b;
}

void State::Deserialize( types::Buffer b ) {
	State next;
	if ( b.ReadInt() != 1 ) { throw std::invalid_argument( "Unsupported victory state" ); }
	for ( auto& m : next.markets ) {
		m.deadline = b.ReadInt();
		m.stake = b.ReadInt();
		if ( m.deadline < 0 || m.stake < 0 || ( m.stake == 0 ) != ( m.deadline == 0 ) ) { throw std::invalid_argument( "Invalid energy market" ); }
	}
	next.ending.kind = b.ReadString();
	next.ending.winner = b.ReadInt();
	next.ending.turn = b.ReadInt();
	next.continued = b.ReadBool();
	const std::array< std::string_view, 9 > kinds = { "", "defeat", "economic", "diplomatic", "transcendence", "cooperative", "conquest", "scenario_victory", "scenario_defeat" };
	const auto& end = next.ending;
	if ( std::ranges::find( kinds, end.kind ) == kinds.end() || !SlotNumber( end.winner ) || end.turn < 0 || ( end.kind.empty() != ( end.turn == 0 ) ) || ( end.kind.empty() && next.continued ) || ( ( end.kind.empty() || end.kind == "defeat" || end.kind == "scenario_defeat" ) != ( end.winner < 0 ) ) ) { throw std::invalid_argument( "Invalid victory result" ); }
	auto& s = next.scenario;
	for ( auto* field : { &s.owner, &s.enemy, &s.final_year, &s.required_objectives, &s.points_per_objective, &s.victory_bonus, &s.initial_objectives } ) { *field = b.ReadInt(); }
	s.cooperative = b.ReadBool();
	s.cheated = b.ReadBool();
	const auto n = b.ReadInt();
	if ( !SlotNumber( s.owner ) || !SlotNumber( s.enemy ) || ( s.owner >= 0 && s.owner == s.enemy ) || s.final_year < 0 || s.required_objectives < 0 || s.initial_objectives < 0 || s.initial_objectives > INT32_MAX || n < 0 || n > b.lenw - b.lenr ) { throw std::invalid_argument( "Invalid scenario objectives" ); }
	for ( int64_t i = 0; i < n; ++i ) {
		const auto id = b.ReadInt();
		const auto award = b.ReadInt();
		if ( id < 0 || uint64_t( id ) > SIZE_MAX || !s.target_bases.insert( size_t( id ) ).second || award < 0 || award > INT32_MAX ) { throw std::invalid_argument( "Invalid scenario base" ); }
		if ( award ) { s.awards.emplace( size_t( id ), award ); }
	}
	if ( b.lenr != b.lenw ) { throw std::invalid_argument( "Trailing victory state" ); }
	*this = std::move( next );
}
}// namespace game::backend::victory
