#include "Game.h"

#include <cmath>
#include <limits>

#include "map/Map.h"
#include "technology/ResearchCost.h"

#include "Player.h"
#include "State.h"
#include "event/Event.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Object.h"
#include "slot/Slots.h"

namespace game::backend {

using Report = technology::Research;

gse::Value* Game::GetResearchState( GSE_CALLABLE, int64_t player ) const {
	if ( player < 0 || player >= technology::Research::PLAYERS ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid research player" ); }
	const auto& state = m_research.Get( player );
	gse::value::array_elements_t priorities;
	for ( size_t category = 0; category < 4; ++category ) { priorities.push_back( VALUE( gse::value::Bool,, bool( state.priorities & ( 1u << category ) ) ) ); }
	return VALUEEXT( gse::value::Object, GSE_CALL, {
		{ "target_id", VALUE( gse::value::Int,, state.target ) }, { "priorities", VALUE( gse::value::Array,, priorities ) },
	} );
}

gse::Value* Game::GetResearchScience( GSE_CALLABLE, int64_t player ) const {
	if ( player < 0 || player >= technology::Research::PLAYERS ) { GSE_ERROR( gse::EC.INVALID_CALL, "Invalid research player" ); }
	const auto& state = m_research.Get( player );
	return VALUEEXT( gse::value::Object, GSE_CALL, {
		{ "accumulated", VALUE( gse::value::Int,, state.science ) }, { "income_turn", VALUE( gse::value::Int,, state.income_turn ) },
	} );
}

std::string Game::ValidateResearchPlayer( int64_t player, bool host_update ) const {
	if ( !IsRunning() || !GetTurnId() || IsOpeningPending() ) { return "Research requires an active playable world"; }
	if ( player < 0 || player >= technology::Research::PLAYERS || !m_state || size_t( player ) >= m_state->m_slots->GetCount() ) { return "Invalid research player"; }
	const auto& slot = m_state->m_slots->GetSlot( player );
	if ( slot.GetState() != slot::Slot::SS_PLAYER || !slot.GetPlayer() || ( !host_update && slot.GetPlayer()->IsTurnCompleted() ) ) { return "Research requires its live player and unfinished turn"; }
	if ( m_next_research_receipt == std::numeric_limits< int64_t >::max() ) { return "Research transaction identities exhausted"; }
	return "";
}

std::string Game::ValidateResearchTarget( int64_t player, int64_t target ) const {
	const auto error = ValidateResearchPlayer( player ); if ( !error.empty() ) { return error; }
	const auto stage = m_research.Get( player ).report_stage;
	if ( stage != Report::NONE && stage != Report::CHOICE ) { return "Research selection is closed"; }
	if ( m_state->m_settings.global.rules.IsBlindResearch() ) { return "Directed selection requires Blind Research off"; }
	if ( target < 0 || target >= technology::Table::COUNT || !m_technologies.IsAvailable( target, player + 1, true ) ) { return "Research target is not available"; }
	return "";
}

std::string Game::ValidateResearchPriority( int64_t player, int64_t priority ) const {
	const auto error = ValidateResearchPlayer( player ); if ( !error.empty() ) { return error; }
	const auto stage = m_research.Get( player ).report_stage;
	if ( stage != Report::NONE && stage != Report::CHOICE ) { return "Priorities are closed"; }
	if ( !m_state->m_settings.global.rules.IsBlindResearch() ) { return "Priorities require Blind Research on"; }
	if ( priority < 0 || priority > 3 ) { return "Invalid research priority"; }
	return "";
}

std::string Game::ValidateResearchCredit( int64_t player, int64_t turn, int64_t income ) const {
	const auto error = ValidateResearchPlayer( player ); if ( !error.empty() ) { return error; }
	if ( turn < 1 || uint64_t( turn ) != GetTurnId() ) { return "Research credit requires the current turn"; }
	if ( m_state->m_settings.global.rules.IsBlindResearch() ) { return "Science credit currently requires directed research"; }
	const auto& state = m_research.Get( player );
	if ( state.target == technology::Table::NONE || !m_technologies.IsAvailable( state.target, player + 1, true ) ) { return "Science credit requires an eligible selected target"; }
	if ( state.income_turn >= turn ) { return "Research income was already processed for this turn"; }
	if ( income < 0 ) { return "Research income cannot be negative"; }
	if ( income > std::numeric_limits< int64_t >::max() - state.science ) { return "Research science store overflow"; }
	return "";
}

gse::Value* Game::ApplyResearch( GSE_CALLABLE, int64_t player, const technology::Research::State& state, int acquired ) {
	auto record = std::make_unique< research_receipt_t >( research_receipt_t{ m_next_research_receipt + 1, GetTurnId(), m_research.Get( player ), state, acquired } );
	gse::value::object_properties_t data{
		{ "player_id", VALUE( gse::value::Int, , player ) },
		{ "token", VALUE( gse::value::Int, , record->token ) },
		{ "turn_id", VALUE( gse::value::Int, , record->turn ) },
	};
	if ( state.discoveries != record->previous.discoveries ) { data[ "discovered" ] = VALUE( gse::value::Int, , acquired ); }
	auto* receipt = VALUEEXT( gse::value::Object, GSE_CALL, data );
	if ( acquired != technology::Table::NONE && acquired != technology::Table::REPEATABLE ) {
		auto row = m_technologies.Get( acquired );
		row.owners |= uint8_t( 1u << ( player + 1 ) );
		m_technologies.Set( acquired, row );
	}
	m_research.Set( player, state ); m_next_research_receipt = record->token; m_research_receipts[ player ] = std::move( record );
	return receipt;
}

gse::Value* Game::SelectResearchTarget( GSE_CALLABLE, int64_t player, int64_t target ) {
	CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
	const auto error = ValidateResearchTarget( player, target ); if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	auto next = m_research.Get( player );
	if ( next.target == technology::Table::NONE && next.discoveries > 0 && next.report_stage == Report::NONE ) { next.science = 0; }
	next.target = target;
	return ApplyResearch( GSE_CALL, player, next );
}

gse::Value* Game::SetResearchPriority( GSE_CALLABLE, int64_t player, int64_t priority, bool enabled ) {
	CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
	const auto error = ValidateResearchPriority( player, priority ); if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	auto next = m_research.Get( player );
	const auto bit = 1u << priority; next.priorities = enabled ? next.priorities | bit : next.priorities & ~bit;
	return ApplyResearch( GSE_CALL, player, next );
}

gse::Value* Game::CreditResearch( GSE_CALLABLE, int64_t player, int64_t turn, int64_t income ) {
	CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
	const auto error = ValidateResearchCredit( player, turn, income ); if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	auto next = m_research.Get( player ); next.income_turn = turn;
	next.science += income;
	auto* rate = CustomGet( "research_discovery_percent" );
	auto* owner = m_state->m_slots->GetSlot( player ).GetPlayer();
	// The human helper has bounded evidence for these inputs. Worlds without
	// installed discovery rules (including old ledger-only callers) still accrue science.
	if ( rate && rate->type == gse::VT_INT && m_map && owner->GetRole() != Player::PR_COMPUTER && next.discoveries <= 8 && turn <= 100 && next.target < technology::Table::REPEATABLE ) {
		const auto area = int64_t( std::sqrt( double( m_map->GetWidth() ) * m_map->GetHeight() / 2.0 ) );
		const std::array< std::string, 6 > difficulties{ "Citizen", "Specialist", "Talent", "Librarian", "Thinker", "Transcend" };
		const auto difficulty = std::find( difficulties.begin(), difficulties.end(), owner->GetDifficultyLevel() );
		if ( difficulty != difficulties.end() && area >= 10 && area <= 100 ) {
			const auto required = technology::HumanResearchCost( next.discoveries, 0, 0, difficulty - difficulties.begin(), turn, area,
																 static_cast< gse::value::Int* >( rate )->value, 100, false );
			if ( next.science >= required ) {
				const auto discovered = next.target;
				next.target = technology::Table::NONE;
				++next.discoveries;
				return ApplyResearch( GSE_CALL, player, next, discovered );
			}
		}
	}
	return ApplyResearch( GSE_CALL, player, next );
}

// The host supplies the chosen target and positive cost (zero means the cost
// is unknown). Apply the discovery and science reset as one reversible change.
std::string Game::ValidateResearchAdvance( int64_t player, int64_t turn, int64_t target, int64_t income, int64_t requirement ) const {
	const auto error = ValidateResearchPlayer( player, true );
	if ( !error.empty() ) { return error; }
	const auto& state = m_research.Get( player );
	if ( state.report_stage != Report::NONE || turn < 1 || uint64_t( turn ) != GetTurnId() || state.income_turn >= turn ) { return "Invalid research income turn"; }
	if ( target < 0 || target >= technology::Table::COUNT || !m_technologies.IsAvailable( target, player + 1, true ) ) { return "Unavailable research target"; }
	if ( state.target != target ) {
		const auto* participant = m_state->m_slots->GetSlot( player ).GetPlayer();
		if ( state.target != technology::Table::NONE || ( participant->GetRole() != Player::PR_COMPUTER && !m_state->m_settings.global.rules.IsBlindResearch() ) ) { return "Research target changed"; }
	}
	if ( state.discoveries == std::numeric_limits< int64_t >::max() ) { return "Research discovery counter overflow"; }
	if ( requirement < 0 || income < 0 || income > std::numeric_limits< int64_t >::max() - state.science ) { return "Invalid research plan"; }
	return "";
}

gse::Value* Game::AdvanceResearch( GSE_CALLABLE, int64_t player, int64_t turn, int64_t target, int64_t income, int64_t requirement ) {
	CheckRW( GSE_CALL );
	gse::Wrappable::CheckCustomMutation( GSE_CALL );
	const auto error = ValidateResearchAdvance( player, turn, target, income, requirement );
	if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	auto next = m_research.Get( player );
	next.target = target;
	next.income_turn = turn;
	next.science += income;
	if ( requirement > 0 && next.science >= requirement ) {
		++next.discoveries;
		next.target = technology::Table::NONE;
		const auto* participant = m_state->m_slots->GetSlot( player ).GetPlayer();
		if ( participant->GetRole() == Player::PR_COMPUTER ) {
			next.science = 0;
			auto awarded = m_technologies;
			auto row = awarded.Get( target );
			row.owners |= uint8_t( 1u << ( player + 1 ) );
			awarded.Set( target, row );
			next.target = ChooseCampaignResearch( awarded, player + 1, next.priorities );
		}
		else {
			next.report_technology = target;
			next.report_stage = Report::BREAKTHROUGH;
		}
		return ApplyResearch( GSE_CALL, player, next, target );
	}
	return ApplyResearch( GSE_CALL, player, next );
}

std::string Game::ValidateTechnologyGrant( int64_t player, int64_t tech_id, int64_t ranking ) const {
	const auto error = ValidateResearchPlayer( player, true );
	if ( !error.empty() ) { return error; }
	if ( ranking < -1 ) { return "Invalid research ranking"; }
	if ( tech_id < 0 || tech_id >= technology::Table::REPEATABLE ) { return "Invalid technology grant"; }
	const auto& row = m_technologies.Get( tech_id );
	if ( row.prerequisites[ 0 ] == technology::Table::DISABLED || ( row.prerequisites[ 0 ] >= 0 && row.prerequisites[ 1 ] == technology::Table::DISABLED ) ) { return "Cannot grant a disabled technology"; }
	if ( row.owners & ( 1u << ( player + 1 ) ) ) { return "Technology already granted"; }
	return "";
}

gse::Value* Game::GrantTechnology( GSE_CALLABLE, int64_t player, int64_t tech_id, int64_t ranking ) {
	CheckRW( GSE_CALL );
	gse::Wrappable::CheckCustomMutation( GSE_CALL );
	const auto error = ValidateTechnologyGrant( player, tech_id, ranking );
	if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	auto next = m_research.Get( player );
	if ( ranking >= 0 ) { next.ranking = ranking; }
	if ( next.target == tech_id ) { next.target = technology::Table::NONE; }
	return ApplyResearch( GSE_CALL, player, next, tech_id );
}

std::string Game::ValidateResearchReport( int64_t player, int64_t technology_id, int64_t stage, int64_t destination ) const {
	const auto error = ValidateResearchPlayer( player );
	if ( !error.empty() ) { return error; }
	const auto& state = m_research.Get( player );
	if ( state.report_stage != stage || state.report_technology != technology_id ) { return "Research report has changed"; }
	if ( stage == Report::BREAKTHROUGH && destination == Report::CHOICE ) { return ""; }
	if ( stage == Report::CHOICE && destination == Report::MONUMENT ) {
		if ( !m_state->m_settings.global.rules.IsBlindResearch() && state.target == technology::Table::NONE && m_technologies.ChooseTarget( player + 1, state.priorities ) != technology::Table::NONE ) { return "Choose the next research target"; }
		return "";
	}
	if ( stage == Report::MONUMENT && ( destination == Report::GALLERY || destination == Report::NONE ) ) { return ""; }
	if ( stage == Report::GALLERY && destination == Report::NONE ) { return ""; }
	return "Invalid research report transition";
}

gse::Value* Game::AdvanceResearchReport( GSE_CALLABLE, int64_t player, int64_t technology_id, int64_t stage, int64_t destination ) {
	CheckRW( GSE_CALL );
	gse::Wrappable::CheckCustomMutation( GSE_CALL );
	const auto error = ValidateResearchReport( player, technology_id, stage, destination );
	if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	auto next = m_research.Get( player );
	next.report_stage = destination;
	if ( destination == Report::MONUMENT && m_state->m_settings.global.rules.IsBlindResearch() ) {
		next.target = ChooseCampaignResearch( m_technologies, player + 1, next.priorities );
	}
	if ( destination == Report::NONE ) {
		next.report_technology = technology::Table::NONE;
		next.science = 0;
	}
	return ApplyResearch( GSE_CALL, player, next );
}

void Game::NotifyResearchBreakthrough( const event::Event* event, gse::Value* applied ) {
	if ( event->GetEventName() != "advance_research" || !applied || applied->type != gse::VT_OBJECT || m_slot_num >= m_research_receipts.size() || !HasNamedHandlers( "research_breakthrough" ) ) { return; }
	const auto& receipt = static_cast< gse::value::Object* >( applied )->value;
	const auto token = receipt.find( "token" );
	const auto& record = m_research_receipts[ m_slot_num ];
	if ( !record || record->acquired == technology::Table::NONE || token == receipt.end() || token->second->type != gse::VT_INT || static_cast< gse::value::Int* >( token->second )->value != record->token ) { return; }
	const auto acquired = record->acquired;
	try {
		m_state->TriggerObject( this, "research_breakthrough", ARGS_F( acquired ) {
			{ "technology_id", VALUE( gse::value::Int,, acquired ) },
		};
	} );
}
catch ( const std::exception& error ) {
	MTModule::Log( "Research breakthrough notification failed: " + std::string( error.what() ) );
}
}

bool Game::IsResearchReceiptCurrent( int64_t player, int64_t token, int64_t turn ) const {
	if ( player < 0 || player >= technology::Research::PLAYERS ) { return false; }
	const auto& record = m_research_receipts[ player ];
	if ( !record || token != record->token || turn != record->turn || GetTurnId() != record->turn || !( m_research.Get( player ) == record->expected ) ) { return false; }
	return record->acquired == technology::Table::NONE || record->acquired == technology::Table::REPEATABLE || ( m_technologies.Get( record->acquired ).owners & ( 1u << ( player + 1 ) ) );
}

void Game::RollbackResearch( GSE_CALLABLE, int64_t player, int64_t token, int64_t turn ) {
	CheckRW( GSE_CALL ); gse::Wrappable::CheckCustomMutation( GSE_CALL );
	if ( !IsResearchReceiptCurrent( player, token, turn ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Research receipt is stale" ); }
	const auto& record = m_research_receipts[ player ];
	if ( record->acquired != technology::Table::NONE && record->acquired != technology::Table::REPEATABLE ) {
		auto row = m_technologies.Get( record->acquired );
		const auto owner = uint8_t( 1u << ( player + 1 ) );
		row.owners &= ~owner;
		m_technologies.Set( record->acquired, row );
	}
	m_research.Set( player, record->previous ); m_research_receipts[ player ].reset();
}

}
