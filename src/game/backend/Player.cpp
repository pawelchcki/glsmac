#include "Player.h"

#include "game/backend/faction/Faction.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/State.h"
#include "game/backend/slot/Slots.h"

#include "gse/value/String.h"
#include "gse/value/Bool.h"
#include "gse/value/Array.h"
#include <algorithm>
#include <memory>
#include <limits>
#include <stdexcept>

#include "engine/Engine.h"
#include "Game.h"

#include "game/backend/base/Base.h"
#include "game/backend/base/BaseManager.h"
#include "game/backend/base/FacilityDef.h"
#include "game/backend/base/ProductionCost.h"
#include "game/backend/base/SecretProjects.h"
#include "game/backend/base/production/Custom.h"
#include "game/backend/base/production/Facility.h"
#include "game/backend/base/production/Unit.h"
#include "game/backend/unit/StaticDef.h"
#include "game/backend/unit/UnitManager.h"

namespace game {
namespace backend {

Player::Player( types::Buffer buf ) {
	Player::Deserialize( buf );
}

Player::Player(
	const std::string& name,
	const role_t role,
	faction::Faction* faction,
	const std::string& difficulty_level
)
	: m_name( name )
	, m_role( role )
	, m_faction( faction )
	, m_difficulty_level( difficulty_level ) {}

Player::Player( const Player* const other )
	: m_queue_templates( other->m_queue_templates )
	, m_workshop( other->m_workshop )
	, m_social( other->m_social )
	, m_is_connected( other->m_is_connected )
	, m_name( other->m_name )
	, m_role( other->m_role )
	, m_slot( other->m_slot )
	, m_slotnum( other->m_slotnum )
	, m_faction( other->m_faction )
	, m_difficulty_level( other->m_difficulty_level )
	, m_is_turn_completed( other->m_is_turn_completed )
	, m_energy_credits( other->m_energy_credits )
	, m_energy_income_turn( other->m_energy_income_turn )
	, m_energy_initialized( other->m_energy_initialized )
	, m_energy_initialization_allowed( other->m_energy_initialization_allowed ) {
	// Notification copies borrow their slot/faction context, but own every
	// production payload. Avoid Serializable assignment followed by memberwise
	// copying, which discarded decoded payloads and aliased the source pointers.
	std::map< std::string, std::unique_ptr< const base::production::Production > > choices;
	for ( const auto& choice : other->m_production_choices ) {
		types::Buffer bytes;
		choice.second->Serialize( bytes );
		auto copy = std::unique_ptr< const base::production::Production >( base::production::Production::Deserialize( bytes ) );
		if ( bytes.lenr != bytes.lenw ) { THROW( "incomplete production choice copy" ); }
		choices.emplace( choice.first, std::move( copy ) );
	}
	// Keep staged ownership until every destination map allocation succeeds.
	for ( const auto& choice : choices ) { m_production_choices.emplace( choice.first, choice.second.get() ); }
	for ( auto& choice : choices ) { choice.second.release(); }
}

Player::~Player() {
	*m_energy_handle = nullptr;
	for ( const auto& it : m_production_choices ) {
		delete it.second;
	}
}

const std::string& Player::GetPlayerName() const {
	return m_name;
}

const std::string Player::GetFullName() const {
	return GetPlayerName() + " (" + m_faction->m_name + ")";
}

void Player::Connect() {
	ASSERT( !m_is_connected, "player already connected" );
	m_is_connected = true;
}

void Player::Disconnect() {
	ASSERT( m_is_connected, "player not connected" );
	m_is_connected = false;
}

const bool Player::IsConnected() const {
	return m_is_connected;
}

void Player::SetFaction( faction::Faction* faction ) {
	// TODO: validate?
	m_faction = faction;
}

void Player::ClearFaction() {
	m_faction = nullptr;
}

faction::Faction* Player::GetFaction() const {
	return m_faction;
}

void Player::SetDifficultyLevel( const std::string& difficulty_level ) {
	// TODO: validate?
	m_difficulty_level = difficulty_level;
}

const std::string& Player::GetDifficultyLevel() const {
	return m_difficulty_level;
}

void Player::SetSlot( slot::Slot* slot ) {
	m_slot = slot;
	if ( m_slot ) {
		m_slotnum = m_slot->GetIndex();
	}
}

slot::Slot* Player::GetSlot() const {
	return m_slot;
}

const Player::role_t Player::GetRole() const {
	return m_role;
}

const bool Player::IsTurnCompleted() const {
	return m_is_turn_completed;
}

void Player::CompleteTurn() {
	m_is_turn_completed = true;
}

void Player::UncompleteTurn() {
	m_is_turn_completed = false;
}

void Player::AddProductionChoice( GSE_CALLABLE, const std::string& id, const gse::value::object_properties_t& data ) {
	if ( id.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Production choice id is empty" ); }
	if ( m_production_choices.find( id ) != m_production_choices.end() ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Production choice '" + id + "' is already defined" );
	}
	const auto& type_it = data.find( "type" );
	if ( type_it == data.end() || type_it->second->type != gse::VT_STRING ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Production choice data - type is not specified or is not a string" );
	}
	const auto& type = ((gse::value::String*)type_it->second)->value;
	base::production::Production* production = nullptr;
	if ( type == "facility" ) {
		const auto& facility_id_it = data.find( "id" );
		if ( facility_id_it == data.end() || facility_id_it->second->type != gse::VT_STRING ) {
			GSE_ERROR( gse::EC.GAME_ERROR, "Production choice data - facility id is not specified or is not string" );
		}
		const auto& facility_id = ((gse::value::String*)facility_id_it->second)->value;
		const auto* const facility = GetGame()->GetBM()->GetFacilityDef( facility_id );
		if ( !facility ) {
			GSE_ERROR( gse::EC.GAME_ERROR, "Production choice data - facility id not found: " + facility_id );
		}
		production = new base::production::Facility( facility );
	}
	else if ( type == "unit" ) {
		const auto id_it = data.find( "id" );
		if ( id_it == data.end() || id_it->second->type != gse::VT_STRING ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unit production needs a definition id" ); }
		const auto& unit_id = static_cast< gse::value::String* >( id_it->second )->value;
		const auto* um = GetGame()->GetUM();
		const auto* def = um ? um->GetUnitDef( unit_id ) : nullptr;
		if ( !def || !def->CanProduce() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unsupported production unit definition" ); }
		const auto integer = [ & ]( const std::string& key ) {
			const auto it = data.find( key );
			if ( it == data.end() || it->second->type != gse::VT_INT ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unit production needs integer " + key ); }
			return static_cast< gse::value::Int* >( it->second )->value;
		};
		const auto cost = integer( "cost" ); const auto rows = integer( "cost_rows" ); const auto population = integer( "population_cost" );
		if ( cost <= 0 || rows <= 0 || rows > std::numeric_limits< int64_t >::max() / 10 || population != base::production::Unit::PopulationCost( unit_id ) ) { GSE_ERROR( gse::EC.GAME_ERROR, "Invalid land unit production recipe" ); }
		production = new base::production::Unit( unit_id, cost, rows, population );
	}
	else if ( type == "custom" ) {
		const auto& render_it = data.find( "render" );
		if ( render_it == data.end() || render_it->second->type != gse::VT_OBJECT ) {
			GSE_ERROR( gse::EC.GAME_ERROR, "Production choice data - render is not specified or is not object" );
		}
		const auto& render = ((gse::value::Object*)render_it->second)->value;
		const auto r = base::RenderInfo::FromValue( GSE_CALL, render );
		production = new base::production::Custom( r );
	}
	else {
		GSE_ERROR( gse::EC.GAME_ERROR, "Unknown production choice type: " + type );
	}
	m_production_choices.insert({ id, production });
}

Game* Player::GetGame() const {
	// A slotted player belongs to its State's receiving Game. Lobby players
	// without a game retain the existing application's wrapper context.
	if ( m_slot && m_slot->GetGame() ) { return m_slot->GetGame(); }
	return g_engine->GetGame();
}

const base::production::Production* Player::GetProductionChoice( const std::string& id ) const {
	const auto it = m_production_choices.find( id );
	return it == m_production_choices.end() ? nullptr : it->second;
}

std::optional< int64_t > Player::GetUnitMineralCost( const std::string& unit_id ) const {
	std::optional< int64_t > price;
	for ( const auto& entry : m_production_choices ) {
		if ( entry.second->GetType() != base::production::Production::PT_UNIT ) { continue; }
		const auto* recipe = static_cast< const base::production::Unit* >( entry.second );
		if ( recipe->unit_id != unit_id ) { continue; }
		const auto cost = recipe->GetMineralCost( GetGame(), this );
		if ( cost < 0 || ( price && *price != cost ) ) { THROW( "Invalid or conflicting native unit price" ); }
		price = cost;
	}
	return price;
}

bool Player::HasStockpileProject() const {
	const auto* state = GetGame()->GetState();
	if ( m_workshop.faction || ( state && ( state->HasOfflineSinglePlayerRoster() || state->HasOfflineHotseatRoster() ) ) ) { return true; }
	const auto* bm = GetGame()->GetBM();
	if ( !bm ) { return false; }
	for ( const auto& [ id, base ] : bm->GetBases() ) {
		if ( base->m_owner == m_slot && base->GetProductionState().choice_id == "STOCKPILE_ENERGY" ) { return true; }
	}
	return false;
}

gse::value::Array* Player::GetProductionChoices( GSE_CALLABLE, const base::Base* city, bool include_current ) const {
	gse::value::array_elements_t choices;
	std::vector< std::string > ids;
	for ( const auto& choice : m_production_choices ) { ids.push_back( choice.first ); }
	// The city picker groups faction designs ahead of basic units and facilities.
	const auto rank = [ & ]( const std::string& id ) -> int64_t {
		if ( !city || !m_workshop.faction ) { return 0; }
		const auto slot = workshop::Catalog::Slot( id );
		if ( slot >= 64 ) { return slot; }
		if ( id == "SCOUT_PATROL" ) { return 512; }
		if ( id == "COLONY_POD" ) { return 513; }
		if ( id == "FORMERS" ) { return 514; }
		return id == "STOCKPILE_ENERGY" ? 516 : 515;
	};
	std::sort( ids.begin(), ids.end(), [ & ]( const auto& a, const auto& b ) { return std::pair{ rank( a ), a } < std::pair{ rank( b ), b }; } );
	const auto* bm = GetGame()->GetBM();
	for ( const auto& id : ids ) {
		const auto* choice = m_production_choices.at( id );
		if ( choice->GetType() == base::production::Production::PT_UNIT ) {
			const auto* row = m_workshop.FindChoice( id );
			const bool current = city && include_current && city->GetProductionState().choice_id == id;
			if ( row && row->obsolete && !current ) { continue; }
			const auto* recipe = static_cast< const base::production::Unit* >( choice );
			const auto* um = GetGame()->GetUM();
			const auto* def = um ? um->GetUnitDef( recipe->unit_id ) : nullptr;
			if ( !def || !def->CanProduce() ) { continue; }
			const bool authored = workshop::Catalog::Slot( def->m_id ) >= 64;
			if ( city && !current && ( authored || def->abilities.weapon == 19 ) && !city->GetUnitProductionTile( def ) ) { continue; }
			choices.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
																		   { "id", VALUE( gse::value::String, , id ) },
																		   { "type", VALUE( gse::value::String, , "unit" ) },
																		   { "unit_id", VALUE( gse::value::String, , recipe->unit_id ) },
																		   { "name", VALUE( gse::value::String, , row && row->slot >= 64 ? row->name : def->m_name ) },
																		   { "description", VALUE( gse::value::String, , "" ) },
																		   { "cost", VALUE( gse::value::Int, , recipe->GetMineralCost( GetGame(), this, city && city->m_facilities.contains( "SKUNKWORKS" ) ) ) },
																		   { "population_cost", VALUE( gse::value::Int, , recipe->population_cost ) },
																	   } ) );
			continue;
		}
		if ( id == "STOCKPILE_ENERGY" && choice->GetType() == base::production::Production::PT_CUSTOM && HasStockpileProject() ) {
			choices.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
																		   { "id", VALUE( gse::value::String, , id ) },
																		   { "type", VALUE( gse::value::String, , "stockpile" ) },
																		   { "name", VALUE( gse::value::String, , "Stockpile Energy" ) },
																		   { "description", VALUE( gse::value::String, , "Minerals to Energy" ) },
																		   { "cost", VALUE( gse::value::Int, , 0 ) },
																	   } ) );
		}
		if ( choice->GetType() != base::production::Production::PT_FACILITY || !bm ) { continue; }
		const auto& facility_id = static_cast< const base::production::Facility* >( choice )->GetFacilityId();
		const auto* def = bm->GetFacilityDef( facility_id );
		if ( !def ) { continue; }
		if ( city && !( include_current && city->GetProductionState().choice_id == id ) && ( !def->IsAvailable( GetGame(), this ) || !base::CanBuildProject( GetGame(), facility_id ) ) ) { continue; }
		const auto cost = def->GetMineralCost( GetGame(), this );
		if ( cost <= 0 && !base::HasDeclaredMineralCost( GetGame(), this, def->m_cost_rows ) ) { continue; }
		choices.push_back( VALUEEXT( gse::value::Object, GSE_CALL, {
																	   { "id", VALUE( gse::value::String, , id ) },
																	   { "type", VALUE( gse::value::String, , "facility" ) },
																	   { "facility_id", VALUE( gse::value::String, , facility_id ) },
																	   { "project", VALUE( gse::value::Bool, , base::IsSecretProject( facility_id ) ) },
																	   { "name", VALUE( gse::value::String, , def->m_name ) },
																	   { "description", VALUE( gse::value::String, , def->m_description ) },
																	   { "cost", VALUE( gse::value::Int, , cost ) },
																   } ) );
	}
	return VALUE( gse::value::Array,, choices );
}

void Player::RemoveProductionChoice( GSE_CALLABLE, const std::string& id ) {
	const auto it = m_production_choices.find( id );
	if ( it == m_production_choices.end() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Unknown production choice: " + id ); }
	if ( const auto* bm = GetGame()->GetBM() ) {
		for ( const auto& base : bm->GetBases() ) {
			const auto& state = base.second->GetProductionState();
			if ( base.second->m_owner == m_slot && ( state.choice_id == id || std::find( state.waiting.begin(), state.waiting.end(), id ) != state.waiting.end() ) ) {
				GSE_ERROR( gse::EC.GAME_ERROR, "Production choice is active at a base" );
			}
		}
	}
	delete it->second;
	m_production_choices.erase( it );
}

std::string Player::ValidateInitialEnergy( const int64_t credits ) const {
	const auto* game = GetGame();
	if ( !m_slot || m_slot->GetPlayer() != this || !game->CanInitializeProduction() || !m_energy_initialization_allowed || m_energy_initialized ||
		m_energy_credits != 0 || m_energy_income_turn != 0 || !m_energy_receipts.empty() || credits < 0 || credits > 2000000 ||
		m_next_energy_receipt == std::numeric_limits< int64_t >::max() ) { return "Energy initialization requires an unfunded new world"; }
	return {};
}

int64_t Player::InitializeEnergy( GSE_CALLABLE, const int64_t credits ) {
	GetGame()->CheckRW( GSE_CALL ); CheckCustomMutation( GSE_CALL );
	const auto error = ValidateInitialEnergy( credits ); if ( !error.empty() ) { GSE_ERROR( gse::EC.GAME_ERROR, error ); }
	const auto token = m_next_energy_receipt + 1;
	m_energy_receipts.emplace( token, EnergyReceipt { int64_t( GetGame()->GetTurnId() ), 0, 0, credits, 0, m_energy_revision, false, true, m_energy_initialization_allowed, GetGame()->m_applying_event_id } );
	m_energy_credits = credits; m_energy_initialized = true; m_energy_initialization_allowed = false; m_next_energy_receipt = token; m_energy_revision = token;
	GetGame()->QueueEnergyChanged( m_energy_handle );
	return token;
}

int64_t Player::ChangeEnergy( GSE_CALLABLE, const int64_t delta, const int64_t expected, const int64_t turn, const bool income ) {
	auto* game = GetGame(); game->CheckRW( GSE_CALL ); CheckCustomMutation( GSE_CALL );
	if ( !m_slot || m_slot->GetPlayer() != this || !game->IsRunning() || turn <= 0 || uint64_t( turn ) != game->GetTurnId() ||
		expected != m_energy_credits || m_next_energy_receipt == std::numeric_limits< int64_t >::max() ||
		( income && ( delta < 0 || turn <= m_energy_income_turn ) ) ||
		( delta > 0 && m_energy_credits > std::numeric_limits< int64_t >::max() - delta ) ||
		( delta < 0 && delta < -m_energy_credits ) ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Invalid, stale or unaffordable energy change" );
	}
	const auto token = m_next_energy_receipt + 1;
	const auto next = m_energy_credits + delta;
	const auto income_turn = income ? turn : m_energy_income_turn;
	m_energy_receipts.emplace( token, EnergyReceipt { turn, m_energy_credits, m_energy_income_turn, next, income_turn, m_energy_revision, m_energy_initialized, false, m_energy_initialization_allowed, game->m_applying_event_id } );
	m_energy_credits = next; m_energy_income_turn = income_turn; m_next_energy_receipt = token; m_energy_revision = token;
	game->QueueEnergyChanged( m_energy_handle );
	return token;
}

void Player::FinalizeAcceptedEnergy( const std::string& event_id ) {
	if ( event_id.empty() ) { return; }
	std::erase_if( m_social_receipts, [ & ]( const auto& entry ) { return entry.second.acceptance_context == event_id; } );
	for ( auto it = m_energy_receipts.begin(); it != m_energy_receipts.end(); ) {
		if ( it->second.acceptance_context == event_id ) { it = m_energy_receipts.erase( it ); }
		else { ++it; }
	}
}

const Player::EnergyReceipt& Player::ValidateEnergyRollback( GSE_CALLABLE, const int64_t receipt ) const {
	auto* game = GetGame();
	const auto found = m_energy_receipts.find( receipt );
	if ( !m_slot || m_slot->GetPlayer() != this || found == m_energy_receipts.end() || m_energy_revision != receipt ||
		( found->second.initialization ? !game->CanInitializeProduction() : !game->IsRunning() ) ||
		m_energy_initialized != ( found->second.initialization || found->second.was_initialized ) ||
		m_energy_initialization_allowed != ( !found->second.initialization && found->second.was_allowed ) ||
		uint64_t( found->second.turn ) != game->GetTurnId() || m_energy_credits != found->second.expected || m_energy_income_turn != found->second.expected_income_turn ) {
		GSE_ERROR( gse::EC.GAME_ERROR, "Energy receipt is stale or retired" );
	}
	return found->second;
}

void Player::RollbackEnergy( GSE_CALLABLE, const int64_t receipt ) {
	GetGame()->CheckRW( GSE_CALL ); CheckCustomMutation( GSE_CALL );
	const auto& previous = ValidateEnergyRollback( GSE_CALL, receipt );
	m_energy_credits = previous.credits; m_energy_income_turn = previous.income_turn; m_energy_revision = previous.previous_revision; m_energy_initialized = previous.was_initialized; m_energy_initialization_allowed = previous.was_allowed;
	m_energy_receipts.erase( receipt );
	GetGame()->QueueEnergyChanged( m_energy_handle );
}

WRAPIMPL_BEGIN( Player )
	auto* const game = GetGame();
	// Simulate the complete LIFO chain before changing a balance. Each older
	// receipt is checked against its logical predecessor, not the latest ledger.
	const auto energy_sequence = [ handle = m_energy_handle ]( GSE_CALLABLE, const std::vector< gse::Value* >& values, const bool apply ) -> gse::Value* {
		auto* player = *handle;
		if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
		auto* game = player->GetGame();
		if ( apply ) { game->CheckRW( GSE_CALL ); player->CheckCustomMutation( GSE_CALL ); }
		if ( values.empty() || values.size() > 64 || !player->m_slot || player->m_slot->GetPlayer() != player || ( !game->IsRunning() && !game->CanInitializeProduction() ) ) {
			GSE_ERROR( gse::EC.INVALID_CALL, "Invalid energy rollback sequence or owner" );
		}
		auto credits = player->m_energy_credits; auto income_turn = player->m_energy_income_turn; auto revision = player->m_energy_revision; auto initialized = player->m_energy_initialized; auto allowed = player->m_energy_initialization_allowed;
		std::vector< int64_t > tokens; tokens.reserve( values.size() );
		for ( auto* value : values ) {
			value = value->Deref();
			if ( value->type != gse::VT_INT ) { GSE_ERROR( gse::EC.INVALID_CALL, "Energy rollback token must be an integer" ); }
			const auto token = static_cast< const gse::value::Int* >( value )->value;
			const auto found = player->m_energy_receipts.find( token );
			if ( found == player->m_energy_receipts.end() || revision != token || initialized != ( found->second.initialization || found->second.was_initialized ) ||
				allowed != ( !found->second.initialization && found->second.was_allowed ) ||
				( !found->second.initialization && !game->IsRunning() ) ||
				( found->second.initialization && !game->CanInitializeProduction() ) || uint64_t( found->second.turn ) != game->GetTurnId() ||
				credits != found->second.expected || income_turn != found->second.expected_income_turn ) {
				GSE_ERROR( gse::EC.INVALID_CALL, "Energy rollback sequence is stale or out of order" );
			}
			credits = found->second.credits; income_turn = found->second.income_turn; revision = found->second.previous_revision; initialized = found->second.was_initialized; allowed = found->second.was_allowed;
			tokens.push_back( token );
		}
		if ( apply ) {
			player->m_energy_credits = credits; player->m_energy_income_turn = income_turn; player->m_energy_revision = revision; player->m_energy_initialized = initialized; player->m_energy_initialization_allowed = allowed;
			for ( const auto token : tokens ) { player->m_energy_receipts.erase( token ); }
			game->QueueEnergyChanged( player->m_energy_handle );
		}
		return VALUE( gse::value::Undefined );
	};
	WRAPIMPL_PROPS{ "get_workshop", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
	return m_workshop.Wrap( GSE_CALL );
	} )
	}
	,
		{ "set_workshop", NATIVE_CALL( this, game ){ N_EXPECT_ARGS( 1 );
	game->CheckRW( GSE_CALL );
	CheckCustomMutation( GSE_CALL );
	try {
		m_workshop = workshop::Catalog::Read( GSE_CALL, arguments[ 0 ]->Deref(), m_slotnum + 1 );
	}
	catch ( const std::invalid_argument& error ) {
		GSE_ERROR( gse::EC.INVALID_CALL, error.what() );
	}
	return VALUE( gse::value::Undefined );
	} )
	}
	,
		{ "has_project", NATIVE_CALL( this, game ){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( id, 0, String );
	return VALUE( gse::value::Bool, , base::IsSecretProject( id ) && base::HasFactionProject( game, m_slot, id ) );
	} )
	}
	,
		{ "is_alive", NATIVE_CALL( this ){ N_EXPECT_ARGS( 0 );
	return VALUE( gse::value::Bool, , m_slot && !m_slot->HasPlayerFlag( slot::PF_ELIMINATED ) );
	} )
	}
	,
		{ "get_mineral_row_cost", NATIVE_CALL( this, game ){ N_EXPECT_ARGS( 0 );
	return VALUE( gse::value::Int, , base::DeclaredMineralCost( game, this, 10, 1 ) );
	} )
	}
	,
		{ "get_energy_revision", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 0 );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	return VALUE( gse::value::Int, , player->GetEnergyRevision() );
	} )
	}
	,
		{ "validate_energy_rollback_sequence", NATIVE_CALL( energy_sequence ){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( tokens, 0, Array );
	return energy_sequence( GSE_CALL, tokens, false );
	} )
	}
	,
		{ "rollback_energy_sequence", NATIVE_CALL( energy_sequence ){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( tokens, 0, Array );
	return energy_sequence( GSE_CALL, tokens, true );
	} )
	}
	,
		{ "validate_initial_energy", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( credits, 0, Int );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	const auto error = player->ValidateInitialEnergy( credits );
	return error.empty() ? static_cast< gse::Value* >( VALUE( gse::value::Undefined ) ) : VALUE( gse::value::String, , error );
	} )
	}
	,
		{ "initialize_energy", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( credits, 0, Int );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	return VALUE( gse::value::Int, , player->InitializeEnergy( GSE_CALL, credits ) );
	} )
	}
	,
		{ "get_energy_state", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 0 );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	return VALUEEXT( gse::value::Object, GSE_CALL, {
													   { "credits", VALUE( gse::value::Int, , player->GetEnergyCredits() ) },
													   { "initialized", VALUE( gse::value::Bool, , player->IsEnergyInitialized() ) },
													   { "last_income_turn", VALUE( gse::value::Int, , player->GetEnergyIncomeTurn() ) },
												   } );
	} )
	}
	,
		{ "change_energy", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 3 );
	N_GETVALUE( delta, 0, Int );
	N_GETVALUE( expected, 1, Int );
	N_GETVALUE( turn, 2, Int );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	return VALUE( gse::value::Int, , player->ChangeEnergy( GSE_CALL, delta, expected, turn ) );
	} )
	}
	,
		{ "credit_energy_income", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 2 );
	N_GETVALUE( amount, 0, Int );
	N_GETVALUE( turn, 1, Int );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	return VALUE( gse::value::Int, , player->ChangeEnergy( GSE_CALL, amount, player->GetEnergyCredits(), turn, true ) );
	} )
	}
	,
		{ "validate_energy_rollback", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( receipt, 0, Int );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	player->ValidateEnergyRollback( GSE_CALL, receipt );
	return VALUE( gse::value::Undefined );
	} )
	}
	,
		{ "rollback_energy", NATIVE_CALL( handle = m_energy_handle ){ N_EXPECT_ARGS( 1 );
	N_GETVALUE( receipt, 0, Int );
	auto* player = *handle;
	if ( !player ) { GSE_ERROR( gse::EC.INVALID_CALL, "Player no longer exists" ); }
	player->RollbackEnergy( GSE_CALL, receipt );
	return VALUE( gse::value::Undefined );
	} )
	}
	,
		{ "id",
		  VALUE( gse::value::Int, , m_slotnum ) },
		{ "type",
		  VALUE( gse::value::String, , m_role == PR_COMPUTER ? "computer" : "human" ) },
		{ "name",
		  VALUE( gse::value::String, , m_name ) },
		{ "is_ready",
		  NATIVE_CALL( this ){
			  N_EXPECT_ARGS( 0 );
	return VALUE( gse::value::Bool, , m_slot->HasPlayerFlag( ::game::backend::slot::PF_READY ) );
	} )
			},
			{
				"set_ready",
				NATIVE_CALL( this, game ) {

					game->CheckRW( GSE_CALL );

					N_EXPECT_ARGS( 1 );
					N_GETVALUE( isready, 0, Bool );

					if ( isready ) {
						m_slot->SetPlayerFlag( ::game::backend::slot::PF_READY );
					}
					else {
						m_slot->UnsetPlayerFlag( ::game::backend::slot::PF_READY );
					}

					return VALUE( gse::value::Undefined );
				} )
			},
			{
				"get_faction",
				NATIVE_CALL( this ) {
					N_EXPECT_ARGS( 0 );
					return m_faction
						? m_faction->Wrap( GSE_CALL )
						: VALUE( gse::value::Undefined );
				} )
			},
			{
				"set_faction_by_id",
				NATIVE_CALL( this, game ) {

					game->CheckRW( GSE_CALL );

					N_EXPECT_ARGS( 1 );
					N_GETVALUE( faction_id, 0, String );
					if ( game->IsStarted() ) {
						GSE_ERROR( gse::EC.GAME_ERROR, "Can't change faction after game is started" );
					}
					auto* faction = game->GetFaction( faction_id );
					if ( !faction ) {
						GSE_ERROR( gse::EC.GAME_ERROR, "Faction not found: " + faction_id );
					}
					m_faction = faction;

					return VALUE( gse::value::Undefined );
				} )
			},
			{
				"unset_faction",
				NATIVE_CALL( this, game ) {

					game->CheckRW( GSE_CALL );

					N_EXPECT_ARGS( 0 );
					m_faction = nullptr;

					return VALUE( gse::value::Undefined );
				} )
			},
			{
				"is_master",
				VALUE( gse::value::Bool, , m_role == PR_SINGLE || m_role == PR_HOST )
			},
			{
				"get_difficulty_level",
				NATIVE_CALL( this ) {
					N_EXPECT_ARGS( 0 );
					return VALUE( gse::value::String,, GetDifficultyLevel() );
				} )
			},
			{
				"add_production_choice",
				NATIVE_CALL( this, game ) {

					game->CheckRW( GSE_CALL );

					N_EXPECT_ARGS( 2 );
					N_GETVALUE( id, 0, String );
					N_GETVALUE( data, 1, Object );

					AddProductionChoice( GSE_CALL, id, data );

					return VALUE( gse::value::Undefined );
				} )
			},
			{
				"get_production_choices",
				NATIVE_CALL( this ) {
					N_EXPECT_ARGS( 0 );
					try { return GetProductionChoices( GSE_CALL ); }
					catch ( const std::overflow_error& error ) { GSE_ERROR( gse::EC.GAME_ERROR, error.what() ); }
				} )
			},
			{
				"remove_production_choice",
				NATIVE_CALL( this, game ) {

					game->CheckRW( GSE_CALL );
					N_EXPECT_ARGS( 1 );
					N_GETVALUE( id, 0, String );
					RemoveProductionChoice( GSE_CALL, id );

					return VALUE( gse::value::Undefined );
				} )
			},
		};
		BindSocial( GSE_CALL, properties );
		BindQueueTemplates( GSE_CALL, properties );
		WRAPIMPL_END_PTR()

		UNWRAPIMPL_PTR( Player )

		const types::Buffer Player::Serialize() const {
			types::Buffer buf;

			buf.WriteString( m_name );
			buf.WriteInt( m_role );
			buf.WriteBool( m_faction != nullptr );
			if ( m_faction ) {
				buf.WriteString( m_faction->Serialize().ToString() );
			}
			buf.WriteString( m_difficulty_level );

			buf.WriteInt( m_production_choices.size() );
			std::vector< std::string > ids;
			for ( const auto& choice : m_production_choices ) { ids.push_back( choice.first ); }
			std::sort( ids.begin(), ids.end() );
			for ( const auto& id : ids ) {
				buf.WriteString( id );
				m_production_choices.at( id )->Serialize( buf );
			}

			const bool templates = m_queue_templates != base::QueueTemplates{};
			if ( templates || m_workshop.faction || m_social != social::State{} || m_energy_initialized || m_energy_initialization_allowed || m_energy_credits != 0 || m_energy_income_turn != 0 ) {
				buf.WriteString( "energy-ledger-v2" );
				buf.WriteBool( m_energy_initialized );
				buf.WriteBool( m_energy_initialization_allowed );
				buf.WriteInt( m_energy_credits );
				buf.WriteInt( m_energy_income_turn );
			}
			if ( m_workshop.faction ) {
				buf.WriteString( "workshop-v1" );
				m_workshop.Serialize( buf );
			}
			if ( m_social != social::State{} ) { WriteSocialState( buf ); }
			if ( templates ) { base::WriteQueueTemplates( buf, m_queue_templates ); }
			return buf;
		}

void Player::Deserialize( types::Buffer buf ) {

	m_name = buf.ReadString();
	m_role = (role_t)buf.ReadInt();
	m_faction = {};
	if ( buf.ReadBool() ) {
		m_faction = new faction::Faction();
		m_faction->Deserialize( buf.ReadString() );
	}
	m_difficulty_level = buf.ReadString();

	ASSERT( m_production_choices.empty(), "production choices not empty" );
	const auto sz = buf.ReadInt();
	if ( sz < 0 || uint64_t( sz ) > ( buf.lenw - buf.lenr ) / 6 ) { THROW( "invalid production choice count" ); }
	std::map< std::string, std::unique_ptr< const base::production::Production > > choices;
	for ( int64_t i = 0 ; i < sz ; i++ ) {
		const auto id = buf.ReadString();
		if ( id.empty() || choices.count( id ) ) { THROW( "invalid or duplicate production choice id" ); }
		choices.emplace( id, base::production::Production::Deserialize( buf ) );
	}
	int64_t energy = 0, income_turn = 0; bool initialized = false, allowed = false;
	if ( buf.lenr != buf.lenw ) {
		const auto version = buf.ReadString();
		if ( version != "energy-ledger-v1" && version != "energy-ledger-v2" ) { THROW( "unknown player energy extension" ); }
		if ( version == "energy-ledger-v2" ) { initialized = buf.ReadBool(); allowed = buf.ReadBool(); }
		energy = buf.ReadInt(); income_turn = buf.ReadInt();
		if ( energy < 0 || income_turn < 0 || ( initialized && allowed ) ) { THROW( "invalid player energy ledger" ); }
	}
	workshop::Catalog catalog;
	social::State social;
	base::QueueTemplates templates;
	if ( buf.lenr != buf.lenw ) {
		auto version = buf.ReadString();
		if ( version == "workshop-v1" ) {
			catalog = workshop::Catalog::Deserialize( buf );
			version = buf.lenr != buf.lenw ? buf.ReadString() : "";
		}
		if ( version == "player-social-v1" ) {
			social = ReadSocialState( buf );
			version = buf.lenr != buf.lenw ? buf.ReadString() : "";
		}
		if ( version == "queue-templates-v1" ) { templates = base::ReadQueueTemplates( buf ); }
		else if ( !version.empty() ) { THROW( "Unknown player snapshot extension" ); }
	}
	if ( buf.lenr != buf.lenw ) { THROW( "trailing player snapshot data" ); }
	m_queue_templates = std::move( templates );
	m_workshop = std::move( catalog );
	m_social = social;
	m_social_receipts.clear();
	m_social_revision = 0;
	m_energy_credits = energy; m_energy_income_turn = income_turn; m_energy_initialized = initialized; m_energy_initialization_allowed = allowed; m_energy_receipts.clear(); m_energy_revision = 0;
	for ( auto& choice : choices ) { m_production_choices.emplace( choice.first, choice.second.release() ); }

}

WRAPIMPL_SERIALIZE( Player )
	buf->WriteInt( obj->m_slotnum );
}

WRAPIMPL_DESERIALIZE( Player )
	const auto slot_num = buf->ReadInt();
	const auto& player = game->GetState()->m_slots->GetSlot( slot_num ).GetPlayer();
	return player->Wrap( GSE_CALL );
}

}
}
