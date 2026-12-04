#include "game/backend/Game.h"
#include "SeatPassword.h"
#include "game/backend/base/Base.h"
#include "game/backend/map/Map.h"
#include "game/backend/persistence/SavedWorld.h"
#include "game/backend/Random.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/resource/ResourceManager.h"
#include "game/backend/technology/Serialization.h"
#include "game/backend/State.h"
#include "game/backend/Player.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/faction/FactionManager.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/unit/UnitManager.h"
#include "game/backend/unit/Unit.h"
#include "game/backend/unit/Def.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"
#include "gse/value/Null.h"

namespace game::backend {

bool State::IsHotseat() const {
	return !m_connection && m_settings.local.game_mode == settings::LocalSettings::GM_MULTIPLAYER &&
		m_settings.local.network_type == settings::LocalSettings::NT_HOTSEAT;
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
	identity[0] = first_name;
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
		{ "slot", VALUE( gse::value::Int,, m_slot_num ) },
		{ "turn", VALUE( gse::value::Int,, GetTurnId() ) },
		{ "leader", VALUE( gse::value::String,, identity[4] + " " + m_player->GetPlayerName() + " of the " + identity[2] ) },
		{ "covered", VALUE( gse::value::Bool,, m_hotseat_covered ) },
		{ "protected", VALUE( gse::value::Bool,, !m_hotseat_passwords.at( m_slot_num ).empty() ) },
	} );
}

bool Game::RevealHotseat( GSE_CALLABLE, int64_t slot, int64_t turn, const std::string& password ) {
	if ( !m_state || !m_state->IsHotseat() || !m_hotseat_covered || slot != m_slot_num || turn != GetTurnId() ||
		!turn || m_player->IsTurnCompleted() || password.size() > 64 ) { return false; }
	auto& saved = m_hotseat_passwords.at( slot );
	if ( !saved.empty() && !turn::CheckSeatPassword( password, saved ) ) { return false; }
	if ( saved.empty() ) { saved = turn::SetSeatPassword( password ); }
	QueueSeatUpkeep( GSE_CALL );
	m_hotseat_covered = false;
	if ( slot == 0 && turn == 1 && m_opening_phase == OPENING_NONE ) {
		for ( const auto& [id, base] : m_bm->GetBases() ) {
			if ( base->m_owner == m_slot && base->m_facilities.contains("HEADQUARTERS") ) {
				m_opening_base = base; m_opening_base_id = id;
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
		for ( const auto& [id, unit] : m_um->GetUnits() ) {
			if ( unit->m_owner == m_slot && unit->m_def->m_id == "ScoutPatrol" ) {
				FrontendRequest fr( FrontendRequest::FR_UNIT_SELECT );
				fr.data.unit_select.unit_id = id;
				AddFrontendRequest( fr );
				break;
			}
		}
	}
	return true;
}

void State::PrepareHotseatLoad( const std::string& filename ) {
	if ( !IsHotseat() || m_slots->GetCount() ) { throw std::runtime_error( "Load from an empty local Hotseat setup" ); }
	auto archive = std::make_shared<persistence::SavedWorld>( persistence::SavedWorld::Read( persistence::SavedWorld::Directory(), filename ) );
	if ( archive->recipient.empty() ) { throw std::runtime_error( "Choose a Hotseat game" ); }
	// Stage all seven saved slots before replacing the current setup.
	types::Buffer bytes( archive->slots );
	if ( bytes.ReadInt() != 7 ) { throw std::runtime_error( "Invalid saved faction count" ); }
	auto slots = std::make_unique<slot::Slots>( this );
	slots->Resize(7);
	std::vector<std::unique_ptr<Player>> players;
	std::vector<std::unique_ptr<faction::Faction>> factions;
	for ( auto& slot : slots->GetSlots() ) {
		slot.Deserialize( bytes.ReadString() );
		if ( slot.GetState() != slot::Slot::SS_PLAYER ) { throw std::runtime_error( "Missing saved player" ); }
		players.emplace_back( slot.GetPlayer() );
		auto* player = players.back().get();
		factions.emplace_back( player->GetFaction() );
		if ( !player->GetFaction() || player->GetRole() != (slot.GetIndex() < 2 ? Player::PR_SINGLE : Player::PR_COMPUTER) ) {
			throw std::runtime_error( "Invalid Hotseat roster" );
		}
		if ( archive->completed.at(slot.GetIndex()) ) { player->CompleteTurn(); }
	}
	auto* recipient = players.at(archive->seat).get();
	const auto& identity = recipient->GetFaction()->GetIdentity();
	const auto label = identity[4] + " " + recipient->GetPlayerName() + " of the " + identity[2];
	if ( label != archive->recipient || recipient->IsTurnCompleted() || bytes.lenr != bytes.lenw ) {
		throw std::runtime_error( "Invalid saved turn recipient" );
	}
	Deserialize( archive->state );
	m_settings.local.Deserialize( archive->local_settings );
	if ( !IsHotseat() ) { throw std::runtime_error( "Invalid saved local mode" ); }
	delete m_slots;
	m_slots = slots.release();
	m_single_player_factions = std::move(factions);
	for ( auto& player : players ) { AddPlayer(player.release()); }
	AddCIDSlot(0,0);
	m_hotseat_load = std::move(archive);
}

void Game::RestoreHotseat( GSE_CALLABLE, const persistence::SavedWorld& archive ) {
	types::Buffer resources(archive.resources), units(archive.units), bases(archive.bases), technologies(archive.technologies);
	m_rm->Deserialize(resources);
	technology::DeserializeTable(m_technologies, technologies);
	m_research.Deserialize(archive.research);
	if ( archive.technologies_initialized ) { CustomSet( "technologies_initialized", VALUE( gse::value::Bool,, true ) ); }
	else { CustomUnset( "technologies_initialized" ); }
	types::Buffer affairs(archive.foreign_affairs);
	const auto width = m_map->GetWidth(), height = m_map->GetHeight();
	m_diplomacy.Deserialize( affairs.ReadString(), width, height );
	m_council.Deserialize( affairs.ReadString() );
	m_relationships = {};
	if ( affairs.lenr != affairs.lenw ) {
		const auto version = affairs.ReadString();
		m_relationships = social::Relationships::Read( affairs, version, width / 2 * height, m_diplomacy.state );
	}
	if ( affairs.lenr != affairs.lenw ) { throw std::runtime_error( "Trailing Hotseat diplomatic data" ); }
	m_current_turn.AdvanceTurn(archive.turn);
	m_has_started_turn = true;
	m_um->Deserialize(GSE_CALL, units);
	m_bm->Deserialize(GSE_CALL, bases);
	m_random->SetState(archive.random);
	m_hotseat_passwords = archive.seat_passwords;
	SetHotseatRecipient(archive.seat);
	auto fr = FrontendRequest(FrontendRequest::FR_TURN_ADVANCE);
	fr.data.turn_advance.turn_id = archive.turn;
	AddFrontendRequest(fr);
}

}
