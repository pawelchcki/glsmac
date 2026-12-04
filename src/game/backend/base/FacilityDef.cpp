#include "FacilityDef.h"
#include "ProductionCost.h"
#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/ai/Production.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/slot/Slot.h"
#include "game/backend/technology/Table.h"
#include <algorithm>
#include <limits>
#include <stdexcept>

namespace game {
namespace backend {
namespace base {

FacilityDef::FacilityDef(
	const std::string& id,
	const std::string& name,
	const std::string& description,
	const size_t cost,
	const RenderInfo& render_info,
	const int64_t cost_rows, int64_t maintenance, int prerequisite, std::vector< std::string > grants )
	: m_id( id )
	, m_name( name )
	, m_description( description )
	, m_cost( cost )
	, m_cost_rows( cost_rows )
	, m_render_info( render_info )
	, m_maintenance( maintenance )
	, m_prerequisite( prerequisite )
	, m_grants( std::move( grants ) ) {
	//
}

bool FacilityDef::GrantedTo( const Player* player ) const {
	return player && player->GetFaction() && std::ranges::find( m_grants, player->GetFaction()->m_id ) != m_grants.end();
}

bool FacilityDef::IsAvailable( const Game* game, const Player* player ) const {
	return m_prerequisite == technology::Table::NONE || ( game && player && player->GetSlot() && game->GetTechnologyTable().HasTech( m_prerequisite, player->GetSlot()->GetIndex() + 1 ) );
}

int64_t FacilityDef::GetMineralCost( const Game* game, const Player* player ) const {
	const uint64_t declared = m_cost;
	if ( declared > uint64_t( std::numeric_limits< int64_t >::max() ) ) { return 0; }
	const auto fallback = int64_t( declared );
	// Citizen University completes the four-row Tanks at 36 minerals.
	if ( player && player->GetRole() == Player::PR_COMPUTER && m_id == "RECYCLING_TANKS" && m_cost_rows == 4 && player->GetDifficultyLevel() == "Citizen" ) { return 36; }
	return DeclaredMineralCost( game, player, fallback, m_cost_rows );
}

bool HasDeclaredMineralCost( const Game* game, const Player* player, const int64_t rows ) {
	if ( !game || !game->GetState() || !player || rows <= 0 ) { return false; }
	const auto role = player->GetRole();
	if ( role == Player::PR_COMPUTER ) { return true; }
	if ( role != Player::PR_SINGLE && role != Player::PR_HOST && role != Player::PR_PLAYER ) { return false; }
	const auto& map = game->GetState()->m_settings.global.map;
	return settings::MapSettings::IsKnownSizeKind( map.GetRuleSizeKind() );
}

int64_t DeclaredMineralCost( const Game* game, const Player* player, const int64_t fallback, const int64_t rows ) {
	if ( !HasDeclaredMineralCost( game, player, rows ) ) { return fallback; }
	const auto& settings = game->GetState()->m_settings.global;
	const int rule = settings.rules.GetMineralCostFactor();
	const int industry = player->GetCurrentSocialRatings()[ social::Industry ];
	const auto factor = player->GetRole() == Player::PR_COMPUTER ? ai::MineralFactor( player->GetDifficultyLevel(), rule, industry ) : HumanMineralFactor( settings.map.GetRuleSizeKind(), rule, industry );
	if ( factor > 0 && rows > std::numeric_limits< int64_t >::max() / factor ) {
		throw std::overflow_error( "Declared mineral price overflow" );
	}
	return rows * factor;
}

const std::string FacilityDef::ToString( const std::string& prefix ) const {
	return (std::string)
		TS_OBJ_BEGIN( "PopDef" ) +
		TS_OBJ_PROP_STR( "id", m_id ) +
		TS_OBJ_PROP_STR( "name", m_name ) +
		TS_OBJ_PROP_STR( "description", m_description ) +
		TS_OBJ_PROP_NUM( "cost", m_cost ) +
		TS_OBJ_PROP_NUM( "cost_rows", m_cost_rows ) +
		TS_OBJ_BEGIN( "render" ) +
		m_render_info.ToString( prefix ) +
		TS_OBJ_END() +
		TS_OBJ_END();
}

const types::Buffer FacilityDef::Serialize( const FacilityDef* def ) {
	types::Buffer buf;
	buf.WriteString( def->m_id );
	buf.WriteString( def->m_name );
	buf.WriteString( def->m_description );
	buf.WriteInt( def->m_cost );
	def->m_render_info.Write( buf );
	buf.WriteInt( def->m_cost_rows );
	if ( def->m_maintenance || def->m_prerequisite != -1 || !def->m_grants.empty() ) {
		buf.WriteInt( def->m_maintenance );
		buf.WriteInt( def->m_prerequisite );
		buf.WriteInt( def->m_grants.size() );
		for ( const auto& id : def->m_grants ) { buf.WriteString( id ); }
	}
	return buf;
}

FacilityDef* FacilityDef::Deserialize( types::Buffer& buf ) {
	const auto id = buf.ReadString();
	const auto name = buf.ReadString();
	const auto description = buf.ReadString();
	const auto cost = buf.ReadInt();
	if ( cost < 0 ) { THROW( "negative facility snapshot cost" ); }
	const auto r = RenderInfo::FromBuffer( buf );
	const auto rows = buf.ReadInt();
	if ( rows < 0 || rows > std::numeric_limits< int64_t >::max() / 10 ) { THROW( "invalid facility row cost" ); }
	int64_t maintenance = 0, prerequisite = -1;
	std::vector< std::string > grants;
	if ( buf.lenr < buf.lenw ) {
		maintenance = buf.ReadInt();
		prerequisite = buf.ReadInt();
		const auto count = buf.ReadInt();
		if ( maintenance < 0 || prerequisite < -2 || prerequisite >= technology::Table::COUNT || count < 0 || count > 256 ) { THROW( "invalid facility rules" ); }
		for ( int i = 0; i < count; ++i ) { grants.push_back( buf.ReadString() ); }
	}
	return new FacilityDef( id, name, description, cost, r, rows, maintenance, prerequisite, std::move( grants ) );
}

}
}
}
