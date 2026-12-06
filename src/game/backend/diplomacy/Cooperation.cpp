#include "Cooperation.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Array.h"
#include <algorithm>

namespace game::backend::diplomacy {

gse::Value* AlliedReport( GSE_CALLABLE, Game& game, int actor, int peer ) {
	const auto& diplomacy = game.GetDiplomacy();
	if ( actor != int( game.GetSlotNum() ) || actor == peer || !diplomacy.Query( actor, peer, State::PACT | 0x1000 ) ) {
		GSE_ERROR( gse::EC.INVALID_CALL, "Intelligence report requires a Pact or infiltration" );
	}
	gse::value::array_elements_t bases, units;
	for ( const auto& [ id, base ] : game.GetBM()->GetBases() ) {
		if ( base->m_owner->GetIndex() != size_t( peer ) ) { continue; }
		const auto& production = base->GetProductionState();
		bases.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
																	 { "id", VALUE( gse::value::Int, , id ) },
																	 { "name", VALUE( gse::value::String, , base->m_name ) },
																	 { "population", VALUE( gse::value::Int, , base->m_pops.size() ) },
																	 { "project", VALUE( gse::value::String, , production.choice_id ) },
																	 { "minerals", VALUE( gse::value::Int, , production.minerals ) },
																 } ) );
	}
	for ( const auto& [ id, unit ] : game.GetUM()->GetUnits() ) {
		if ( unit->m_owner->GetIndex() != size_t( peer ) ) { continue; }
		const auto pos = unit->GetTile()->coord;
		units.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
																	 { "id", VALUE( gse::value::Int, , id ) },
																	 { "definition", VALUE( gse::value::String, , unit->m_def->m_id ) },
																	 { "x", VALUE( gse::value::Int, , pos.x ) },
																	 { "y", VALUE( gse::value::Int, , pos.y ) },
																 } ) );
	}
	return VALUEEXT( gse::value::Object, GSE_CALL, {
													   { "bases", VALUE( gse::value::Array, , bases ) },
													   { "units", VALUE( gse::value::Array, , units ) },
												   } );
}

int64_t Commerce( const World& world, Game& game, int64_t base_id ) {
	auto* bm = game.GetBM();
	const auto* city = bm && base_id >= 0 ? bm->GetBase( base_id ) : nullptr;
	if ( !city || !city->m_faction || ( city->m_faction->m_flags & faction::Faction::FF_PROGENITOR ) ) { return 0; }
	const int actor = city->m_owner->GetIndex();
	if ( actor >= 7 ) { return 0; }
	const auto& dip = game.GetDiplomacy();
	std::array< bool, 7 > trading = {};
	bool has_partners = false;
	for ( int i = 0; i < 7; ++i ) {
		trading[ i ] = i != actor && dip.Query( actor, i, State::PACT | State::TREATY ) && dip.Query( i, actor, State::PACT | State::TREATY ) && !dip.Query( actor, i, State::VENDETTA ) && !dip.Query( i, actor, State::VENDETTA ) && !( game.GetCouncilState().charter && ( world.HasGrievance( actor, i ) || world.HasGrievance( i, actor ) ) );
		has_partners |= trading[ i ];
	}
	if ( !has_partners ) { return 0; }
	// Pair trading cities by population rank. Population scaling and rank
	// tie-breaking are application policy; the traced motion specifies the multiplier.
	std::array< std::vector< const base::Base* >, 7 > cities;
	for ( const auto& [ id, candidate ] : bm->GetBases() ) {
		const auto owner = candidate->m_owner->GetIndex();
		if ( owner < 7 && ( owner == size_t( actor ) || trading[ owner ] ) && candidate->m_faction && !( candidate->m_faction->m_flags & faction::Faction::FF_PROGENITOR ) ) { cities[ owner ].push_back( candidate ); }
	}
	for ( auto& list : cities ) {
		std::stable_sort( list.begin(), list.end(), []( const auto* a, const auto* b ) { return a->m_pops.size() > b->m_pops.size(); } );
	}
	const size_t rank = std::find( cities[ actor ].begin(), cities[ actor ].end(), city ) - cities[ actor ].begin();
	int64_t income = 0;
	for ( int peer = 0; peer < 7; ++peer ) {
		if ( !trading[ peer ] || cities[ peer ].size() <= rank ) { continue; }
		const auto population = std::min( city->m_pops.size(), cities[ peer ][ rank ]->m_pops.size() );
		income += dip.Query( actor, peer, State::PACT ) ? population : ( population + 1 ) / 2;
	}
	return game.GetCouncilState().trade ? income * 2 : income;
}

}// namespace game::backend::diplomacy
