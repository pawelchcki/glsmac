#include "../Game.h"
#include "../State.h"
#include "../Player.h"
#include "../ai/LandOrders.h"
#include "../base/Base.h"
#include "../base/BaseManager.h"
#include "../map/tile/TileManager.h"
#include "../slot/Slots.h"
#include "../unit/Def.h"
#include "../unit/Unit.h"
#include "../unit/UnitManager.h"
#include "gse/value/Int.h"
#include <algorithm>

namespace game::backend {

// Capital production for a local seat starts only after its recipient opens
// the map. Engine-authored production and growth events retain host authority.
void Game::QueueSeatUpkeep( GSE_CALLABLE ) {
	WithRW( [&] {
		const bool previous = m_city_upkeep;
		m_city_upkeep = true;
		struct Restore { bool& flag; bool previous; ~Restore() { flag = previous; } } guard{m_city_upkeep,previous};
		for ( const auto& [id, base] : m_bm->GetBases() ) {
			if ( base->m_owner == m_slot ) {
				m_state->TriggerObject( this, "local_city_turn", ARGS_F( base ) { { "base", base->Wrap( GSE_CALL ) } }; } );
			}
		}
		m_state->TriggerObject( this, "local_seat_upkeep", ARGS_F( this ) {
			{ "owner", VALUE( gse::value::Int,, m_slot_num ) },
		}; } );
	} );
}

void Game::DrainFactionEvents() {
	while ( !m_faction_events.empty() ) {
		std::vector<event::Event*> pending;
		pending.swap( m_faction_events );
		ProcessEventBatch( std::move( pending ) );
	}
}

bool Game::AdvanceFactionObjects( GSE_CALLABLE ) {
	const auto turn = GetTurnId();
	const bool ordered = turn > 1 && !m_state->m_connection &&
		( m_state->m_settings.local.game_mode == settings::LocalSettings::GM_SINGLEPLAYER || m_state->IsHotseat() );
	struct Participants {
		std::vector<size_t> units;
		std::vector<size_t> bases;
	};
	std::map<size_t, Participants> participants;
	for ( const auto& [id, actor] : m_um->GetUnits() ) {
		participants[ordered ? actor->m_owner->GetIndex() : 0].units.push_back( id );
	}
	for ( const auto& [id, base] : m_bm->GetBases() ) {
		participants[ordered ? base->m_owner->GetIndex() : 0].bases.push_back( id );
	}
	const auto phase = [&]( const char* name, size_t slot, size_t year ) {
		if ( HasNamedHandlers( name ) ) {
			Trigger( GSE_CALL, name, ARGS_F( slot, year ) {
				{ "slot", VALUE( gse::value::Int,, slot ) }, { "turn", VALUE( gse::value::Int,, year ) },
			}; } );
		}
	};
	const auto process = [&]( size_t owner, size_t slot, size_t year, bool computer ) {
		// Network and first-turn initialization retain the ordinary event queue.
		// Local rival upkeep must settle before its units and the following slot.
		// Human upkeep and automated orders validate against the newly opened
		// turn while the faction's production is still being dispatched.
		if ( ordered && !computer ) {
			m_state->m_slots->GetSlot( owner ).GetPlayer()->UncompleteTurn();
		}
		const int faction_slot = ordered ? static_cast<int>(slot) : -1;
		m_active_faction_slot = faction_slot;
		struct EndPhase {
			int& active;
			std::vector<event::Event*>& pending;
			~EndPhase() { pending.clear(); active = -1; }
		} end_phase{m_active_faction_slot,m_faction_events};
		auto& group = participants[owner];
		if ( ordered && computer && slot ) {
			phase( "rival_budget", slot, year );
			DrainFactionEvents();
		}
		if ( ordered ) { phase( "faction_upkeep", slot, year ); }
		// Human unit orders stay on the main queue until turn advancement
		// returns. The map can still change before a worker begins moving.
		if ( !computer ) { m_active_faction_slot = -1; }
		// All cargo receives its movement allowance before a transport can unload.
		for ( const auto id : group.units ) {
			auto* actor = m_um->GetUnit( id );
			if ( !actor ) { continue; }
			if ( turn > 1 ) { actor->AdvanceEditorCountdown(); }
			if ( turn > 1 && !actor->AdvanceFlight( *this ) ) {
				m_um->DespawnUnit( GSE_CALL, id );
				continue;
			}
			m_state->TriggerObject( m_um, "unit_turn", ARGS_F( actor ) { { "unit", actor->Wrap( GSE_CALL ) } }; } );
			actor->m_moved_this_turn = false;
			m_state->TriggerObject( m_um, "unit_turn_ready", ARGS_F( actor ) { { "unit", actor->Wrap( GSE_CALL ) } }; } );
			if ( !ordered && turn > 1 ) { m_diplomacy.ActAtCapital( GSE_CALL, *this, *actor ); }
			if ( actor->m_owner->GetIndex() == unit::PLANET_OWNER ) { m_tm->AdvanceWildlife( GSE_CALL, actor ); }
			m_um->RefreshUnit( GSE_CALL, actor );
		}
		m_active_faction_slot = faction_slot;
		const auto update_bases = [&] {
			for ( const auto id : group.bases ) {
				auto* base = m_bm->GetBase( id );
				if ( !base || ( ordered && base->m_owner->GetIndex() != owner ) ) { continue; }
				m_state->TriggerObject( m_bm, "base_turn", ARGS_F( base ) { { "base", base->Wrap( GSE_CALL ) } }; } );
				if ( ordered ) {
					m_state->TriggerObject( this, "faction_base_turn", ARGS_F( base ) { { "base", base->Wrap( GSE_CALL ) } }; } );
				}
				m_bm->RefreshBase( base );
			}
		};
		if ( ordered || turn == 1 ) { update_bases(); }
		if ( ordered ) {
			DrainFactionEvents();
			if ( computer ) {
				if ( slot ) {
					// Collect science from the committed city jobs, before the
					// technology award can affect this faction's project or orders.
					phase( "rival_research", slot, year );
					DrainFactionEvents();
				}
				phase( "enemy_turn", slot, year );
				DrainFactionEvents();
				std::vector<size_t> newborns;
				for ( const auto& [id, actor] : m_um->GetUnits() ) {
					if ( actor->m_owner->GetIndex() == owner &&
						!std::binary_search( group.units.begin(), group.units.end(), id ) ) { newborns.push_back(id); }
				}
				group.units.insert( group.units.begin(), newborns.rbegin(), newborns.rend() );
			}
		}
		if ( turn == 1 ) { return; }
		for ( const auto id : group.units ) {
			auto* actor = m_um->GetUnit( id );
			if ( !actor ) { continue; }
			if ( ordered && computer && slot && m_state->m_settings.local.game_mode == settings::LocalSettings::GM_SINGLEPLAYER &&
				base::Base::TryRivalConquest( GSE_CALL, *this, *actor ) ) { continue; }
			// Dogpile's computer fleet refits this scenario design on its first
			// turn. The ship keeps its owner, home, health and position.
			if ( ordered && computer && turn == 2 && actor->m_def->m_id == "Dogpile394" ) {
				if ( auto* destroyer = m_um->GetUnitDef( "Dogpile399" ) ) {
					actor->m_def = destroyer;
					actor->m_movement = 0;
					actor->m_moved_this_turn = true;
					m_um->RecreateView( actor );
				}
			}
			if ( ordered ) { m_diplomacy.ActAtCapital( GSE_CALL, *this, *actor ); }
			if ( ordered && computer && slot && actor->m_def->GetMovementType() == unit::MT_LAND ) {
				ai::AdvanceLandOrder( GSE_CALL, *this, *actor, m_diplomacy.knowledge );
			} else {
				actor->AdvanceDomainOrders( GSE_CALL, *this, m_diplomacy.knowledge );
			}
		}
		if ( ordered ) { DrainFactionEvents(); }
		else { update_bases(); }
	};
	if ( !ordered ) {
		process( 0, 0, turn, false );
		return false;
	}
	// The human has ended this round. Finish the rivals in native roster order,
	// then process Planet (native slot zero) and open the next local round.
	const auto& slots = m_state->m_slots->GetSlots();
	size_t last = 1;
	for ( const auto& participant : slots ) {
		if ( participant.GetState() != slot::Slot::SS_PLAYER || participant.HasPlayerFlag( slot::PF_ELIMINATED ) ||
			participant.GetPlayer()->GetRole() != Player::PR_COMPUTER ) { continue; }
		last = participant.GetIndex() + 1;
		process( participant.GetIndex(), last, turn - 1, true );
	}
	// The high relationship bit cycles for computer pairs on an eight-round
	// schedule. Slot zero is Planet. The cycle uses the year just played.
	for ( const auto& from : slots ) {
		if ( from.GetState() != slot::Slot::SS_PLAYER || from.HasPlayerFlag( slot::PF_ELIMINATED ) ||
			from.GetPlayer()->GetRole() != Player::PR_COMPUTER || from.GetIndex() >= 7 ) { continue; }
		const size_t native_slot = from.GetIndex() + 1;
		const size_t peer_slot = ( 8 - ( turn - 1 + native_slot ) % 8 ) % 8;
		if ( !peer_slot || peer_slot == native_slot || peer_slot > slots.size() ) { continue; }
		const auto& peer = slots[peer_slot - 1];
		if ( peer.GetState() != slot::Slot::SS_PLAYER || peer.HasPlayerFlag( slot::PF_ELIMINATED ) ||
			peer.GetPlayer()->GetRole() != Player::PR_COMPUTER ) { continue; }
		constexpr uint32_t mask = 0x80000000u;
		auto& relations = GetDiplomacy();
		relations.SetFlags( from.GetIndex(), peer.GetIndex(), mask, !relations.Query( from.GetIndex(), peer.GetIndex(), mask ) );
	}
	phase( "turn_upkeep", last, turn - 1 );
	process( unit::PLANET_OWNER, 0, turn, true );
	for ( const auto& participant : slots ) {
		if ( participant.GetState() == slot::Slot::SS_PLAYER && !participant.HasPlayerFlag( slot::PF_ELIMINATED ) &&
			participant.GetPlayer()->GetRole() != Player::PR_COMPUTER ) {
			process( participant.GetIndex(), participant.GetIndex() + 1, turn, false );
		}
	}
	return true;
}

}
