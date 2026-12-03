#include "game/backend/Game.h"
#include "game/backend/map/Map.h"
#include "game/backend/map/tile/TileManager.h"
#include "gse/value/Array.h"
#include "gse/value/Bool.h"
#include "gse/value/Int.h"
#include "gse/value/Undefined.h"

namespace game::backend {

void Game::BindRelationships( GSE_CALLABLE, gse::value::object_properties_t& properties ) {
	properties.insert({
		{ "get_relationship", NATIVE_CALL( this ) {
			N_EXPECT_ARGS(2); N_GETVALUE(from, 0, Int); N_GETVALUE(to, 1, Int);
			try { return VALUE(gse::value::Int,, m_relationships.Get(from, to)); }
			catch (const std::invalid_argument& error) { GSE_ERROR(gse::EC.INVALID_CALL, error.what()); }
		} ) },
		{ "set_relationship", NATIVE_CALL( this ) {
			N_EXPECT_ARGS(4); N_GETVALUE(from, 0, Int); N_GETVALUE(to, 1, Int);
			N_GETVALUE(expected, 2, Int); N_GETVALUE(next, 3, Int);
			CheckRW(GSE_CALL); gse::Wrappable::CheckCustomMutation(GSE_CALL);
			try { m_relationships.Replace(from, to, expected, next); }
			catch (const std::invalid_argument& error) { GSE_ERROR(gse::EC.INVALID_CALL, error.what()); }
			return VALUE(gse::value::Undefined);
		} ) },
		{ "get_known_tiles", NATIVE_CALL( this ) {
			N_EXPECT_ARGS(2); N_GETVALUE(owner, 0, Int); N_GETVALUE(include_sight, 1, Bool);
			if (!m_map) { GSE_ERROR(gse::EC.INVALID_CALL, "No active map"); }
			try {
				const auto tiles = include_sight ? m_relationships.KnownTiles(*this, owner) : m_relationships.SharedTiles(owner);
				gse::value::array_elements_t result;
				for (const auto index : tiles) { result.push_back(VALUE(gse::value::Int,, index)); }
				return VALUE(gse::value::Array,, result);
			} catch (const std::invalid_argument& error) { GSE_ERROR(gse::EC.INVALID_CALL, error.what()); }
		} ) },
		{ "replace_shared_tiles", NATIVE_CALL( this ) {
			N_EXPECT_ARGS(3); N_GETVALUE(owner, 0, Int); N_GETVALUE(before, 1, Array); N_GETVALUE(after, 2, Array);
			CheckRW(GSE_CALL); gse::Wrappable::CheckCustomMutation(GSE_CALL);
			if (!m_map) { GSE_ERROR(gse::EC.INVALID_CALL, "No active map"); }
			const auto count = m_map->GetWidth() / 2 * m_map->GetHeight();
			auto parse_tiles = [&](const gse::value::array_elements_t& elements) {
				social::Relationships::TileSet tiles;
				for (auto* element : elements) {
					const auto* value = element->Deref();
					if (value->type != gse::VT_INT) { throw std::invalid_argument("Invalid tile index"); }
					const auto index = static_cast<const gse::value::Int*>(value)->value;
					if (index < 0 || index >= count || !tiles.insert(index).second) {
						throw std::invalid_argument("Invalid tile in map upload");
					}
				}
				return tiles;
			};
			try { m_relationships.ReplaceSharedTiles(owner, parse_tiles(before), parse_tiles(after)); }
			catch (const std::invalid_argument& error) { GSE_ERROR(gse::EC.INVALID_CALL, error.what()); }
			return VALUE(gse::value::Undefined);
		} ) },
		{ "get_contacts", NATIVE_CALL( this ) {
			N_EXPECT_ARGS( 0 );
			gse::value::array_elements_t contacts;
			if ( m_tm && m_tm->CommunicationsDisrupted() ) { return VALUE( gse::value::Array,, contacts ); }
			for ( size_t id = 0; id < social::Relationships::PLAYERS; ++id ) {
				if ( m_slot_num != id && (m_relationships.Get(m_slot_num, id) & social::Relationships::COMMLINK) ) {
					contacts.push_back( VALUE( gse::value::Int,, id ) );
				}
			}
			return VALUE( gse::value::Array,, contacts );
		} ) },
	});
}

}
