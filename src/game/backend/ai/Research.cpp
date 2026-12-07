#include "game/backend/Game.h"
#include "game/backend/Player.h"
#include "game/backend/State.h"
#include "game/backend/faction/Faction.h"
#include "game/backend/map/Map.h"
#include "game/backend/slot/Slots.h"
#include "game/backend/technology/Table.h"
#include "gse/value/Array.h"
#include "gse/value/Object.h"
#include "gse/value/String.h"

#include <initializer_list>
#include <map>
#include <string_view>

namespace game::backend {

int Game::ChooseCampaignResearch( const technology::Table& table, int faction_id, uint8_t priorities ) {
	const auto fallback = [ & ] { return table.ChooseTarget( faction_id, priorities ); };
	const auto* world = GetState();
	if ( !world || faction_id < 1 || size_t( faction_id ) > world->m_slots->GetCount() ) { return fallback(); }
	const auto& slot = world->m_slots->GetSlot( faction_id - 1 );
	if ( slot.GetState() != slot::Slot::SS_PLAYER ) { return fallback(); }
	const auto* player = slot.GetPlayer();
	if ( !player || !player->GetFaction() ) { return fallback(); }
	const auto& faction = player->GetFaction()->m_id;
	const bool computer = player->GetRole() == Player::PR_COMPUTER;
	if ( !computer && !( faction == "GAIANS" && priorities == 1 && player->GetDifficultyLevel() == "Citizen" && world->HasOfflineSinglePlayerRoster() && world->m_settings.global.rules.IsBlindResearch() && GetMap() && GetMap()->GetWidth() == 40 && GetMap()->GetHeight() == 80 ) ) { return fallback(); }
	const auto* definitions = CustomGet( "technology_rules" );
	if ( !definitions || definitions->type != gse::VT_ARRAY ) { return fallback(); }
	const auto& rows = static_cast< const gse::value::Array* >( definitions )->value;
	if ( rows.size() != technology::Table::COUNT ) { return fallback(); }
	std::map< std::string_view, int > names;
	for ( size_t i = 0; i < rows.size(); ++i ) {
		if ( rows[ i ]->type != gse::VT_OBJECT ) { continue; }
		const auto& fields = static_cast< const gse::value::Object* >( rows[ i ] )->value;
		const auto name = fields.find( "name" );
		if ( name != fields.end() && name->second->type == gse::VT_STRING ) {
			names.emplace( static_cast< const gse::value::String* >( name->second )->value, i );
		}
	}
	const auto owns = [ & ]( std::string_view name ) {
		const auto found = names.find( name );
		return found != names.end() && table.HasTech( found->second, faction_id );
	};
	const auto choose = [ & ]( std::initializer_list< std::string_view > choices ) {
		for ( const auto name : choices ) {
			const auto found = names.find( name );
			if ( found != names.end() && table.IsAvailable( found->second, faction_id, true ) ) { return found->second; }
		}
		return fallback();
	};
	if ( !computer || faction == "UNIVERSITY" || faction == "PEACEKEEPERS" ) {
		// The paired opening diverged after the first rival encountered a
		// Vendetta. Global conflict is a deterministic campaign tie-break.
		bool war = false;
		for ( const auto& from : world->m_slots->GetSlots() ) {
			if ( from.GetState() != slot::Slot::SS_PLAYER || from.HasPlayerFlag( slot::PF_ELIMINATED ) ) { continue; }
			for ( const auto& to : world->m_slots->GetSlots() ) {
				if ( to.GetState() == slot::Slot::SS_PLAYER && !to.HasPlayerFlag( slot::PF_ELIMINATED ) && from.GetIndex() != to.GetIndex() && from.GetIndex() < 7 && to.GetIndex() < 7 && GetDiplomacy().Query( from.GetIndex(), to.GetIndex(), diplomacy::State::VENDETTA ) ) {
					war = true;
					break;
				}
			}
			if ( war ) { break; }
		}
		if ( !computer ) {
			if ( !owns( "Centauri Ecology" ) || !owns( "Biogenetics" ) ) { return fallback(); }
			return war ? choose( { "Doctrine: Mobility" } ) : choose( { "Progenitor Psych", "Social Psych" } );
		}
		if ( faction == "PEACEKEEPERS" ) { return war ? choose( { "Social Psych", "Centauri Ecology" } ) : choose( { "Centauri Ecology", "Social Psych", "Information Networks" } ); }
		if ( owns( "Information Networks" ) ) {
			if ( war || world->IsHotseat() || player->GetDifficultyLevel() == "Transcend" ) {
				return choose( { "Biogenetics", "Applied Physics", "Social Psych", "Planetary Networks" } );
			}
			return choose( { "Applied Physics", "Planetary Networks", "Biogenetics", "Social Psych", "Secrets of the Human Brain", "Industrial Base" } );
		}
	}
	else if ( faction == "MORGANITES" ) {
		return choose( { "Industrial Economics", "Biogenetics", "Social Psych", "Information Networks", "Planetary Networks" } );
	}
	else if ( faction == "SPARTANS" ) {
		return choose( { "Applied Physics", "Industrial Base", "Social Psych" } );
	}
	else if ( faction == "HIVE" ) {
		return choose( { "Applied Physics", "Centauri Ecology", "Progenitor Psych" } );
	}
	else if ( faction == "BELIEVERS" ) {
		return choose( { "Applied Physics", "Centauri Ecology" } );
	}
	return fallback();
}

}// namespace game::backend
