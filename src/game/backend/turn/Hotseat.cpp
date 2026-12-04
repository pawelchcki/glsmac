#include "SeatPassword.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/faction/FactionManager.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/UnitManager.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Null.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"

namespace game::backend {

bool State::IsHotseat() const {
	return !m_connection && m_settings.local.game_mode == settings::LocalSettings::GM_MULTIPLAYER && m_settings.local.network_type == settings::LocalSettings::NT_HOTSEAT;
}

void State::AddHotseatPlayers( GSE_CALLABLE, const std::string& first, const std::string& first_name, const std::string& second, const std::string& second_name ) {
	if ( !IsHotseat() || m_slots->GetCount() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Choose Hotseat when starting a new game" ); }
	if ( first == second ) { GSE_ERROR( gse::EC.GAME_ERROR, "Sorry, that faction has already been taken." ); }
	if ( first_name.empty() || second_name.empty() || first_name.size() > 23 || second_name.size() > 23 ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Enter a leader name for both seats" );
	}
	const auto error = GetSinglePlayerMapError();
	if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	std::vector< faction::Faction* > roster{ m_fm->Get( first ), m_fm->Get( second ) };
	bool first_stock = false, second_stock = false;
	for ( const std::string id : { "GAIANS", "HIVE", "UNIVERSITY", "MORGANITES", "SPARTANS", "BELIEVERS", "PEACEKEEPERS" } ) {
		auto* faction = m_fm->Get( id );
		if ( !faction ) { GSE_ERROR( gse::EC.GAME_ERROR, "Missing Hotseat faction " + id ); }
		if ( id == first ) { first_stock = true; }
		else if ( id == second ) { second_stock = true; }
		else { roster.push_back( faction ); }
	}
	if ( !first_stock || !second_stock ) { GSE_ERROR( gse::EC.GAME_ERROR, "Choose two stock factions" ); }
	auto identity = roster.front()->GetIdentity();
	identity[ 0 ] = first_name;
	m_settings.local.player_name = first_name;
	m_hotseat_second_name = second_name;
	AddSinglePlayerSlot( roster.front(), true, roster, false, &identity );
}

void Game::SetHotseatRecipient( size_t slot ) {
	m_slot_num = slot;
	m_slot = &m_state->m_slots->GetSlot( slot );
	m_player = m_slot->GetPlayer();
	m_hotseat_covered = true;
}

gse::Value* Game::GetHotseatHandoff( GSE_CALLABLE ) const {
	if ( !m_state || !m_state->IsHotseat() || !m_player ) { return VALUE( gse::value::Null ); }
	const auto identity = m_player->GetFaction()->GetIdentity();
	return VALUEEXT( gse::value::Object, GSE_CALL, {
													   { "slot", VALUE( gse::value::Int, , m_slot_num ) },
													   { "turn", VALUE( gse::value::Int, , GetTurnId() ) },
													   { "leader", VALUE( gse::value::String, , identity[ 4 ] + " " + m_player->GetPlayerName() + " of the " + identity[ 2 ] ) },
													   { "covered", VALUE( gse::value::Bool, , m_hotseat_covered ) },
													   { "protected", VALUE( gse::value::Bool, , !m_hotseat_passwords.at( m_slot_num ).empty() ) },
												   } );
}

bool Game::RevealHotseat( GSE_CALLABLE, int64_t slot, int64_t turn, const std::string& password ) {
	if ( !m_state || !m_state->IsHotseat() || !m_hotseat_covered || slot != m_slot_num || turn != GetTurnId() || !turn || m_player->IsTurnCompleted() || password.size() > 64 ) { return false; }
	auto& saved = m_hotseat_passwords.at( slot );
	if ( !saved.empty() && !turn::CheckSeatPassword( password, saved ) ) { return false; }
	if ( saved.empty() ) { saved = turn::SetSeatPassword( password ); }
	bool scenario_round = false;
	size_t focus_unit = 0;
	if ( auto* settings = CustomGet( "scenario_settings" ); settings && settings->type == gse::VT_OBJECT ) {
		const auto& fields = static_cast< gse::value::Object* >( settings )->value;
		const auto found = fields.find( "stock" );
		scenario_round = found != fields.end() && found->second->type == gse::VT_STRING && static_cast< gse::value::String* >( found->second )->value == "dogpile";
		if ( scenario_round ) {
			const auto focus = fields.find( slot == 1 ? "spartan_focus" : ( turn == 1 ? "hive_focus" : "hive_capital" ) );
			if ( focus != fields.end() && focus->second->type == gse::VT_INT ) {
				focus_unit = static_cast< gse::value::Int* >( focus->second )->value;
			}
		}
	}
	// The shipped scenario already contains this year's base upkeep. Only
	// the recipient's units receive their remaining movement on activation.
	if ( scenario_round && turn == 1 ) {
		if ( slot == 1 ) {
			for ( const auto& [ id, unit ] : m_um->GetUnits() ) {
				if ( unit->m_owner == m_slot && unit->m_def->m_type == unit::DT_STATIC ) {
					unit->m_movement = static_cast< const unit::StaticDef* >( unit->m_def )->m_movement_per_turn;
					m_um->RefreshUnit( GSE_CALL, unit );
				}
			}
		}
	}
	else { QueueSeatUpkeep( GSE_CALL ); }
	m_hotseat_covered = false;
	if ( !scenario_round && slot == 0 && turn == 1 && m_opening_phase == OPENING_NONE ) {
		for ( const auto& [ id, base ] : m_bm->GetBases() ) {
			if ( base->m_owner == m_slot && base->m_facilities.contains( "HEADQUARTERS" ) ) {
				m_opening_base = base;
				m_opening_base_id = id;
				m_opening_first_turn_applied = true;
				m_opening_phase = OPENING_STARTING;
				break;
			}
		}
	}
	m_is_turn_complete = !m_um->HasReadyUnit( slot );
	SetTurnStatus( m_is_turn_complete ? turn::TS_TURN_COMPLETE : turn::TS_TURN_ACTIVE );
	// A restored seat can have only held units. Focus its capital Scout so the
	// recipient can see the stored order without activating the unit.
	if ( !IsOpeningPending() ) {
		for ( const auto& [ id, unit ] : m_um->GetUnits() ) {
			if ( unit->m_owner == m_slot && ( focus_unit ? id == focus_unit : unit->m_def->m_id == "ScoutPatrol" ) ) {
				FrontendRequest fr( FrontendRequest::FR_UNIT_SELECT );
				fr.data.unit_select.unit_id = id;
				AddFrontendRequest( fr );
				break;
			}
		}
	}
	return true;
}

}// namespace game::backend
