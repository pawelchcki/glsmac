#include "World.h"

#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/Geometry.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/Def.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"

#include <algorithm>
#include <limits>
#include <set>
#include <stdexcept>

namespace game::backend::diplomacy {

namespace {

Player* Participant( Game& game, int64_t id ) {
	auto* state = game.GetState();
	if ( !state || id < 0 || id >= 7 || size_t( id ) >= state->m_slots->GetCount() ) { return nullptr; }
	auto& slot = state->m_slots->GetSlot( id );
	return slot.GetState() == slot::Slot::SS_PLAYER && !slot.HasPlayerFlag( slot::PF_ELIMINATED ) ? slot.GetPlayer() : nullptr;
}

int Distance( const map::tile::Tile& a, const map::tile::Tile& b, int width ) {
	return map::tile::GetTileDistance( a.coord.x, a.coord.y, b.coord.x, b.coord.y, width );
}

}

Context World::Observe( Game& game ) const {
	Context c;
	c.turn = game.GetTurnId();
	for ( int i = 0; i < 7; ++i ) {
		auto* player = Participant( game, i );
		if ( !player ) { continue; }
		c.live[ i ] = true;
		c.credits[ i ] = player->GetEnergyCredits();
		for ( int id = 0; id < technology::Table::COUNT; ++id ) {
			if ( game.GetTechnologyTable().HasTech( id, i + 1 ) ) { c.technologies[ i ].push_back( id ); }
		}
	}
	std::set< size_t > supporting_bases;
	if ( game.m_um ) {
		for ( const auto& [ id, unit ] : game.m_um->GetUnits() ) {
			const auto owner = unit->m_owner->GetIndex();
			if ( unit->GetTerraformHome() ) { supporting_bases.insert( unit->GetTerraformHome() ); }
			if ( owner < 7 && unit->CanTransfer() ) { c.owned_units[ owner ].push_back( id ); }
		}
	}
	if ( game.m_bm ) {
		for ( const auto& [ id, base ] : game.m_bm->GetBases() ) {
			const auto owner = base->m_owner->GetIndex();
			if ( owner < 7 && !base->GetTile()->IsLocked() && !supporting_bases.contains( id ) ) { c.owned_bases[ owner ].push_back( id ); }
		}
	}
	return c;
}

std::vector< Effect > World::Plan( Game& game, State& next, int64_t actor, int64_t peer, const std::string& action, int64_t expected, bool goodwill ) const {
	auto* player = Participant( game, actor );
	if ( !game.CanUseCouncil() || !player || !Participant( game, peer ) || player->IsTurnCompleted() || game.m_council.state.phase != "idle" || ( game.m_council.state.winner >= 0 && !game.m_victory.continued ) ) {
		throw std::invalid_argument( "Diplomacy requires two participants and an unfinished turn" );
	}
	if ( revision != expected || revision >= std::numeric_limits< int64_t >::max() - 1 ) {
		throw std::invalid_argument( "This diplomatic conversation changed" );
	}
	auto context = Observe( game );
	context.accept_goodwill = goodwill && !game.GetState()->m_settings.global.rules.Enabled( rules::CustomRule::IntenseRivalry ) && !( options[ peer ][ actor ] & BETRAYAL_INTENT ) && !( game.GetCouncilState().charter && HasGrievance( peer, actor ) );
	if ( action == "open" ) {
		if ( game.CommunicationsDisrupted() ) { throw std::invalid_argument( "Commlink disrupted by sunspot activity" ); }
		next.Start( actor, peer, false, context );
		return {};
	}
	if ( next.Current().actor != actor || next.Current().peer != peer ) { throw std::invalid_argument( "This channel is not open" ); }
	return next.Choose( action, context );
}

void World::ApplyEffects( GSE_CALLABLE, Game& game, Change& undo, const std::vector< Effect >& effects ) {
	for ( const auto& effect : effects ) {
		auto* from = Participant( game, effect.from );
		auto* to = Participant( game, effect.to );
		switch ( effect.kind ) {
			case EffectKind::ENERGY:
				for ( const auto& [ player, delta ] : { std::pair{ from, -effect.value }, std::pair{ to, effect.value } } ) {
					const auto receipt = player->ChangeEnergy( GSE_CALL, delta, player->GetEnergyCredits(), game.GetTurnId() );
					undo.energy.emplace_back( player->GetSlot()->GetIndex(), receipt );
				}
				break;
			case EffectKind::TECHNOLOGY: {
				if ( effect.to < 0 || effect.to >= 7 ) { throw std::invalid_argument( "Invalid technology recipient" ); }
				auto& table = game.GetTechnologyTable();
				auto row = table.Get( effect.value );
				auto& owners = undo.technologies.try_emplace( effect.value, row.owners, row.owners ).first->second;
				row.owners |= uint8_t( 2u << static_cast< unsigned >( effect.to ) );
				table.Set( effect.value, row );
				owners.second = row.owners;
				break;
			}
			case EffectKind::SHARE_MAPS: {
				if ( !undo.knowledge ) { undo.knowledge = knowledge; }
				const int width = game.GetMap()->GetWidth(), height = game.GetMap()->GetHeight();
				for ( const int owner : { effect.from, effect.to } ) {
					for ( const auto index : game.m_relationships.SharedTiles( owner ) ) {
						const int y = index / ( width / 2 );
						knowledge.SeeTile( owner, 2 * ( index % ( width / 2 ) ) + ( y % 2 ), y, width, height );
					}
				}
				knowledge.Exchange( effect.from, effect.to );
				break;
			}
			case EffectKind::UNIT: {
				auto* unit = game.GetUM()->GetUnit( effect.value );
				undo.actors.push_back( { false, unit->m_id, unit->m_owner->GetIndex(), unit->GetTile(), {}, unit->GetTerraformHome() } );
				unit->Transfer( GSE_CALL, to->GetSlot() );
				game.GetUM()->RecreateView( unit );
				break;
			}
			case EffectKind::BASE: {
				auto* base = game.GetBM()->GetBase( effect.value );
				if ( !base->GetProductionState().choice_id.empty() && !to->GetProductionChoice( base->GetProductionState().choice_id ) ) {
					throw std::invalid_argument( "The recipient cannot maintain this production queue" );
				}
				undo.actors.push_back( { true, base->m_id, base->m_owner->GetIndex(), base->GetTile() } );
				base->m_owner = to->GetSlot();
				base->m_faction = to->GetFaction();
				game.GetBM()->RecreateView( base );
				break;
			}
			case EffectKind::WITHDRAW: {
				const auto& bases = game.GetBM()->GetBases();
				for ( const auto& [ id, unit ] : game.GetUM()->GetUnits() ) {
					if ( unit->m_owner != from->GetSlot() || !unit->CanTransfer() ) { continue; }
					const base::Base* nearest = nullptr;
					const base::Base* home = nullptr;
					const auto distance = [ & ]( const base::Base* base ) { return Distance( *base->GetTile(), *unit->GetTile(), game.GetMap()->GetWidth() ); };
					for ( const auto& [ base_id, base ] : bases ) {
						if ( !nearest || distance( base ) < distance( nearest ) ) { nearest = base; }
						if ( base->m_owner == from->GetSlot() && base->GetTile()->is_water_tile == unit->GetTile()->is_water_tile && ( !home || distance( base ) < distance( home ) ) ) { home = base; }
					}
					if ( !nearest || nearest->m_owner != to->GetSlot() || distance( nearest ) > 2 || !home ) { continue; }
					undo.actors.push_back( { false, id, unit->m_owner->GetIndex(), unit->GetTile(), {}, unit->GetTerraformHome() } );
					unit->SetTile( GSE_CALL, home->GetTile() );
					game.GetUM()->RecreateView( unit );
				}
				break;
			}
		}
	}
}

// A later event may change a ledger, unit, or map without changing the
// dialogue revision. Check every participant before undoing the first effect.
void World::CheckRestore( GSE_CALLABLE, Game& game, const Change& undo ) const {
	std::array< bool, 7 > checked = {};
	for ( auto it = undo.energy.rbegin(); it != undo.energy.rend(); ++it ) {
		if ( checked[ it->first ] ) { continue; }
		const auto* player = Participant( game, it->first );
		if ( !player || player->GetEnergyRevision() != it->second ) { GSE_ERROR( gse::EC.GAME_ERROR, "Diplomatic payment changed" ); }
		checked[ it->first ] = true;
	}
	for ( const auto& [ id, owners ] : undo.technologies ) {
		if ( game.GetTechnologyTable().Get( id ).owners != owners.second ) { GSE_ERROR( gse::EC.GAME_ERROR, "Technology ownership changed" ); }
	}
	for ( const auto& actor : undo.actors ) {
		if ( actor.base ) {
			const auto* city = game.GetBM()->GetBase( actor.id );
			if ( !city || base::Base::Serialize( city ).ToString() != actor.expected ) { GSE_ERROR( gse::EC.GAME_ERROR, "Gifted base changed" ); }
		}
		else {
			const auto* unit = game.GetUM()->GetUnit( actor.id );
			if ( !unit || !unit->CanTransfer() || unit::Unit::Serialize( unit ).ToString() != actor.expected ) { GSE_ERROR( gse::EC.GAME_ERROR, "Diplomatic unit changed" ); }
		}
	}
	if ( undo.expected_knowledge && knowledge != *undo.expected_knowledge ) { GSE_ERROR( gse::EC.GAME_ERROR, "Map knowledge changed" ); }
}

void World::Restore( GSE_CALLABLE, Game& game, const Change& undo ) {
	for ( auto it = undo.energy.rbegin(); it != undo.energy.rend(); ++it ) {
		Participant( game, it->first )->RollbackEnergy( GSE_CALL, it->second );
	}
	for ( const auto& [ id, owners ] : undo.technologies ) {
		auto& table = game.GetTechnologyTable();
		auto row = table.Get( id );
		row.owners = owners.first;
		table.Set( id, row );
	}
	for ( auto it = undo.actors.rbegin(); it != undo.actors.rend(); ++it ) {
		auto* owner = Participant( game, it->owner );
		if ( it->base ) {
			auto* base = game.GetBM()->GetBase( it->id );
			base->m_owner = owner->GetSlot();
			base->m_faction = owner->GetFaction();
			game.GetBM()->RecreateView( base );
		}
		else {
			auto* unit = game.GetUM()->GetUnit( it->id );
			unit->Transfer( GSE_CALL, owner->GetSlot(), it->home );
			if ( unit->GetTile() != it->tile ) { unit->SetTile( GSE_CALL, it->tile ); }
			game.GetUM()->RecreateView( unit );
		}
	}
	if ( undo.knowledge ) { knowledge = *undo.knowledge; }
	options = undo.options;
	state = undo.previous;
	revision = undo.revision;
}

void World::Discover( GSE_CALLABLE, Game& game, unit::Unit& unit ) {
	const int actor = unit.m_owner->GetIndex();
	const auto* tile = unit.GetTile();
	const int width = game.GetMap()->GetWidth(), height = game.GetMap()->GetHeight();
	knowledge.Reveal( actor, tile->coord.x, tile->coord.y, width, height, false, unit.m_def->abilities.Has( 1 ) );
	const auto* player = Participant( game, actor );
	if ( !player || player->GetRole() == Player::PR_COMPUTER || !game.CanUseCouncil() || state.Current().stage != "closed" || game.m_council.state.phase != "idle" || game.CommunicationsDisrupted() ) { return; }
	// Sort discovered participants by slot so occupancy insertion order cannot
	// change which incoming call opens when a step reveals multiple factions.
	std::array< bool, 7 > seen = {};
	const auto inspect = [ & ]( const map::tile::Tile* t ) {
		auto mark = [ & ]( size_t id ) { if ( id < seen.size() && id != size_t(actor) ) { seen[id] = true; } };
		// A newly allocated, empty base has no inhabitants to contact.
		if ( t->base && !t->base->m_pops.empty() ) { mark( t->base->m_owner->GetIndex() ); }
		for ( const auto& [ id, other ] : t->units ) {
			if ( !other->m_def->abilities.Has( 6 ) || !t->is_water_tile ) { mark( other->m_owner->GetIndex() ); }
		}
	};
	inspect( tile );
	for ( auto* neighbor : tile->neighbours ) { inspect( neighbor ); }
	for ( int peer = 0; peer < 7; ++peer ) {
		if ( !seen[ peer ] || !Participant( game, peer ) || state.Query( actor, peer, State::COMMLINK ) ) { continue; }
		state.Start( actor, peer, true, Observe( game ) );
		knowledge.SeeTile( peer, tile->coord.x, tile->coord.y, width, height );
		++revision;
		if ( actor == int( game.GetSlotNum() ) ) {
			game.Trigger( GSE_CALL, "incoming_contact", ARGS_F( actor, peer ) {
				{ "actor", VALUE( gse::value::Int,, actor ) }, { "peer", VALUE( gse::value::Int,, peer ) },
			};
		} );
	}
	break;
}
}

void World::ActAtCapital( GSE_CALLABLE, Game& game, unit::Unit& scout ) {
	const int slot = scout.m_owner->GetIndex();
	const auto* player = Participant( game, slot );
	if ( !player || game.m_state->m_connection || player->GetRole() != Player::PR_COMPUTER || scout.m_def->m_id != "ScoutPatrol" || !scout.HasMovesLeft() || !scout.CanTransfer() ) { return; }
	auto* capital = scout.GetTile()->base;
	if ( !capital || capital->m_owner != scout.m_owner || !capital->m_facilities.count( "HEADQUARTERS" ) ) { return; }
	bool contacted = false;
	for ( int rival = 0; rival < 7; ++rival ) {
		if ( rival == slot || !Participant( game, rival ) ) { continue; }
		if ( state.Query( slot, rival, State::VENDETTA ) || ( state.Strategy( slot ) & ( 1 << 4 ) ) ) {
			scout.SetOrder( unit::order_t::HOLD );
			scout.m_movement = 0;
			scout.m_moved_this_turn = true;
			return;
		}
		contacted |= state.Query( slot, rival, State::COMMLINK ) != 0;
	}
	if ( !contacted || game.GetTurnId() != 2 || scout.GetOrder() != unit::order_t::NO_ORDERS ) { return; }
	// The guarded opening has one Scout and an unobstructed eastern land edge.
	auto* target = scout.GetTile()->E;
	if ( target && target != scout.GetTile() && !target->is_water_tile && !target->IsLocked() && !target->base && target->units.empty() ) {
		scout.SetTile( GSE_CALL, target );
		scout.m_movement = 0;
		scout.m_moved_this_turn = true;
		knowledge.Reveal( slot, target->coord.x, target->coord.y, game.GetMap()->GetWidth(), game.GetMap()->GetHeight(), false );
		game.GetUM()->RecreateView( &scout );
	}
}

void World::Advance( GSE_CALLABLE, Game& game ) {
	// Insufficient reserves defer the whole installment. A retired faction
	// can no longer collect or repay. Never debit on a rejected credit.
	std::erase_if( state.loans, [ & ]( Loan& loan ) {
		auto* borrower = Participant( game, loan.borrower );
		auto* lender = Participant( game, loan.lender );
		if ( !borrower || !lender ) { return true; }
		if ( borrower->GetEnergyCredits() < loan.installment || lender->GetEnergyCredits() > INT64_MAX - loan.installment ) { return false; }
		const auto receipt = borrower->ChangeEnergy( GSE_CALL, -loan.installment, borrower->GetEnergyCredits(), game.GetTurnId() );
		try {
			lender->ChangeEnergy( GSE_CALL, loan.installment, lender->GetEnergyCredits(), game.GetTurnId() );
		}
		catch ( ... ) {
			borrower->RollbackEnergy( GSE_CALL, receipt );
			throw;
		}
		return --loan.payments_left == 0;
	} );
	state.AdvanceTurn();
	++revision;
}
void World::Clear() {
	state.Clear();
	knowledge = {};
	options = {};
	changes.clear();
	++revision;
}
void World::Accept( const std::string& event ) {
	std::erase_if( changes, [ & ]( const auto& item ) { return item.second.event == event; } );
}
types::Buffer World::Serialize() const {
	types::Buffer data;
	data.WriteInt( 1 );
	data.WriteInt( revision );
	data.WriteString( state.Serialize().ToString() );
	data.WriteString( knowledge.Serialize().ToString() );
	for ( const auto& row : options ) {
		for ( auto flags : row ) { data.WriteInt( flags ); }
	}
	return data;
}
void World::Deserialize( types::Buffer data, int width, int height ) {
	if ( data.ReadInt() != 1 ) { throw std::invalid_argument( "Unknown diplomacy world version" ); }
	World next;
	next.revision = data.ReadInt();
	if ( next.revision < 0 || next.revision >= std::numeric_limits< int64_t >::max() - 1 ) { throw std::invalid_argument( "Invalid diplomacy revision" ); }
	next.state.Deserialize( data.ReadString() );
	next.knowledge.Deserialize( data.ReadString(), width, height );
	for ( auto& row : next.options ) {
		for ( auto& flags : row ) {
			const auto value = data.ReadInt();
			if ( value < 0 || value > 8191 ) { throw std::invalid_argument( "Invalid scenario editor options" ); }
			flags = value;
		}
	}
	if ( data.lenr != data.lenw ) { throw std::invalid_argument( "Trailing diplomacy snapshot" ); }
	*this = std::move( next );
}
}
