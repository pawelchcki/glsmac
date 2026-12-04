#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <vector>

#include "gse/Value.h"
#include "types/Buffer.h"

namespace game::backend::workshop {

// This is the persistent projection of the Workshop policy. Drafts, modal
// selections and quotations belong to the editing session.
struct Design {
	int64_t slot, chassis, weapon, armor, reactor, ability1, ability2, rows;
	std::string name;
	bool prototyped, obsolete;
	bool operator==( const Design& ) const = default;
};

struct Catalog {
	int64_t faction = 0;
	std::map< int64_t, Design > designs;
	std::vector< int64_t > chassis, weapons, armor;
	bool auto_design = true, auto_prune = true;

	static Catalog Read( GSE_CALLABLE, gse::Value* value, int64_t faction );
	gse::Value* Wrap( GSE_CALLABLE ) const;
	void Serialize( types::Buffer& buffer ) const;
	static Catalog Deserialize( types::Buffer& buffer );
	const Design* FindChoice( const std::string& choice ) const;
	bool Complete( const std::string& project );
	bool operator==( const Catalog& ) const = default;
	static int64_t Slot( const std::string& choice );
};

}// namespace game::backend::workshop
