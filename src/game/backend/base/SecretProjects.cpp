#include "SecretProjects.h"
#include "Base.h"
#include "BaseManager.h"
#include "game/backend/Game.h"
#include "game/backend/slot/Slot.h"
#include "gse/callable/Native.h"
#include <algorithm>

namespace game::backend::base {

bool IsSecretProject( std::string_view id ) {
	static constexpr std::string_view projects[] = {
		"HUMAN_GENOME_PROJECT",
		"COMMAND_NEXUS",
		"WEATHER_PARADIGM",
		"MERCHANT_EXCHANGE",
		"EMPATH_GUILD",
		"CITIZENS_DEFENSE_FORCE",
		"VIRTUAL_WORLD",
		"PLANETARY_TRANSIT_SYSTEM",
		"XENOEMPATHY_DOME",
		"NEURAL_AMPLIFIER",
		"MARITIME_CONTROL_CENTER",
		"PLANETARY_DATALINKS",
		"SUPERCOLLIDER",
		"ASCETIC_VIRTUES",
		"LONGEVITY_VACCINE",
		"HUNTER_SEEKER_ALGORITHM",
		"PHOLUS_MUTAGEN",
		"CYBORG_FACTORY",
		"THEORY_OF_EVERYTHING",
		"DREAM_TWISTER",
		"UNIVERSAL_TRANSLATOR",
		"NETWORK_BACKBONE",
		"NANO_FACTORY",
		"LIVING_REFINERY",
		"CLONING_VATS",
		"SELF_AWARE_COLONY",
		"CLINICAL_IMMORTALITY",
		"SPACE_ELEVATOR",
		"SINGULARITY_INDUCTOR",
		"BULK_MATTER_TRANSMITTER",
		"TELEPATHIC_MATRIX",
		"VOICE_OF_PLANET",
		"ASCENT_TO_TRANSCENDENCE",
		"MANIFOLD_HARMONICS",
		"NETHACK_TERMINUS",
		"CLOUDBASE_ACADEMY",
		"PLANETARY_ENERGY_GRID",
	};
	return std::ranges::find( projects, id ) != std::end( projects );
}

const Base* ProjectCity( const Game* game, const std::string& id ) {
	if ( !game || !game->GetBM() ) { return nullptr; }
	for ( const auto& [ key, city ] : game->GetBM()->GetBases() ) {
		if ( city->m_facilities.contains( id ) ) { return city; }
	}
	return nullptr;
}

bool HasFactionProject( const Game* game, const slot::Slot* faction, const std::string& id ) {
	const auto* city = ProjectCity( game, id );
	return city && city->m_owner == faction;
}

bool CanBuildProject( const Game* game, const std::string& id ) {
	return !IsSecretProject( id ) || ( !ProjectCity( game, id ) && ( id != "ASCENT_TO_TRANSCENDENCE" || ProjectCity( game, "VOICE_OF_PLANET" ) ) );
}

void Base::RedirectProject( const std::string& id ) {
	// Compute every replacement before updating any competing city. Ineligible
	// waiting items are dropped only during promotion, as in ordinary production.
	std::map< size_t, RedirectedProject > changes;
	for ( const auto& [ key, city ] : m_game->GetBM()->GetBases() ) {
		if ( city == this ) { continue; }
		auto next = city->m_production;
		std::erase( next.waiting, id );
		if ( next.choice_id == id ) { next.choice_id = city->PromoteWaiting( next ); }
		if ( !( next == city->m_production ) ) {
			changes.emplace( key, RedirectedProject{ city->m_owner->GetIndex(), city->m_production, std::move( next ) } );
		}
	}
	m_project_redirects[ id ] = std::move( changes );
	for ( const auto& [ key, change ] : m_project_redirects.at( id ) ) {
		auto* city = m_game->GetBM()->GetBase( key );
		city->m_production = change.expected;
		city->ProductionChanged();
	}
}

void Base::RestoreRedirectedProjects( GSE_CALLABLE, const std::string& id ) {
	const auto found = m_project_redirects.find( id );
	if ( found == m_project_redirects.end() ) { GSE_ERROR( gse::EC.GAME_ERROR, "Missing completed project receipt" ); }
	for ( const auto& [ key, change ] : found->second ) {
		const auto* city = m_game->GetBM()->GetBase( key );
		if ( !city || city->m_owner->GetIndex() != change.owner || !( city->m_production == change.expected ) ) {
			GSE_ERROR( gse::EC.GAME_ERROR, "Competing project changed after completion" );
		}
	}
	for ( const auto& [ key, change ] : found->second ) {
		auto* city = m_game->GetBM()->GetBase( key );
		city->m_production = change.previous;
		city->ProductionChanged();
	}
	m_project_redirects.erase( found );
}

}// namespace game::backend::base
