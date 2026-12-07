#pragma once

#include "game/backend/base/ProductionState.h"

#include <memory>
#include <string>
#include <vector>

#include "gse/Wrappable.h"
#include "game/backend/MapObject.h"

#include "Types.h"

#include "types/Buffer.h"

namespace game::backend::diplomacy {
class Knowledge;
}

namespace game {
namespace backend {
class Game;

namespace base { class Base; }
namespace faction {
class Faction;
}

namespace slot {
class Slot;
}
namespace map::tile {
class Tile;
class TileManager;
}

namespace unit {

class Def;
class UnitManager;

class Unit : public gse::Wrappable, public MapObject {
public:

	static const size_t GetNextId();
	static const void SetNextId( const size_t id );

	Unit(
		GSE_CALLABLE,
		UnitManager* um,
		const size_t id,
		Def* def,
		slot::Slot* owner,
		map::tile::Tile* tile,
		const movement_t movement,
		const morale_t morale,
		const health_t health,
		const bool moved_this_turn
	);
	virtual ~Unit();

	const size_t m_id;
	Def* m_def;
	slot::Slot* m_owner;

	movement_t m_movement;
	morale_t m_morale;
	health_t m_health;
	bool m_moved_this_turn;

	size_t m_animation_id = 0;

	static const movement_t MINIMUM_MOVEMENT_TO_KEEP;
	static const movement_t MINIMUM_HEALTH_TO_KEEP;
	const bool HasMovesLeft() const;
	const bool NeedsOrders() const;
	order_t GetOrder() const;
	void SetOrder( order_t order );
	bool CanTransfer() const;
	bool CanConvoy() const;
	void LoseCapturedHome( const base::Base* surviving );
	uint32_t SpottingMask() const;
	bool CanRefuel( Game& game ) const;
	std::vector< Unit* > CarriedUnits() const;
	bool AdvanceFlight( Game& game );
	bool CountsAsObjective() const { return ( m_editor_flags & 1 ) != 0; }
	void AdvanceEditorCountdown();
	void AdvanceDomainOrders( GSE_CALLABLE, Game& game, diplomacy::Knowledge& knowledge );
	int64_t VehicleSlot() const { return m_vehicle_slot; }
	int CargoCapacity() const;
	int FieldSubversionCost() const;
	std::vector< Unit* > Passengers() const;
	void BoardTransport();
	void RestoreCargo( int64_t carrier, bool boarded );
	int64_t GetTerraformHome() const { return m_terraform_home; }
	void Transfer( GSE_CALLABLE, slot::Slot* recipient, int64_t home = 0 );
	void SetHomeFromProduction( const base::Base* base );
	struct height_payment_t {
		std::string policy, fee_policy, terrain_identity;
		int64_t owner = 0, issued_turn = 0, fee = 0, source_elevation = 0;
		bool source_water = false;
	};
	struct cooperative_job_t {
		std::string policy, terrain_identity;
		int64_t owner = 0;
	};
	// Script-owned work policy, stored with the native unit so progress survives
	// wrapper recreation, synchronization and manager serialization.
	struct work_state_t {
		std::string action;
		int64_t work_units = 0, required_work = 0, last_turn = 0;
		int64_t previous_work_units = 0;
		movement_t previous_movement = 0.0f;
		bool previous_moved = false;
		int64_t tile_x = 0, tile_y = 0;
		height_payment_t height;
		cooperative_job_t job;
	};

	// Versioned pure-data automation intent. No wrapper, callback or route cache
	// is retained: paths are recomputed against the receiving live world.
	struct automation_state_t {
		std::string command;
		int64_t epoch = 0, owner = 0, issued_turn = 0, last_turn = 0;
		int64_t target_x = 0, target_y = 0, origin_x = 0, origin_y = 0, cursor = 0, phase = 0;
		int64_t waypoint_x = -1, waypoint_y = -1;
	};

	void SetDeliveryDestination( const map::tile::Tile& destination, int64_t turn );
	const automation_state_t& GetAutomationState() const { return m_automation; }
	const std::string& GetMoraleString() const;

	void SetTile( GSE_CALLABLE, map::tile::Tile* tile );

	static const types::Buffer Serialize( const Unit* unit );
	static Unit* Deserialize( GSE_CALLABLE, types::Buffer& buf, UnitManager* um );

	WRAPDEFS_DYNAMIC( Unit );

	WRAPDEF_SERIALIZABLE;

private:
	friend class map::tile::TileManager;
	UnitManager* const m_um;
	int64_t m_vehicle_slot = -1;
	int64_t m_carrier = -1;
	bool m_boarded = false;
	bool m_away_turn = false;
	struct CaptureReceipt {
		int64_t token = 0, home = 0, energy = 0;
		size_t turn = 0;
		std::shared_ptr< Unit* > target;
		map::tile::Tile* origin = nullptr;
		slot::Slot* owner = nullptr;
		movement_t movement = 0;
		bool moved = false;
		order_t order = order_t::NO_ORDERS;
		std::string actor_state, target_state;
	} m_capture;
	int64_t CaptureTarget( GSE_CALLABLE, int64_t target_id, bool marine );
	void UndoCapture( GSE_CALLABLE, int64_t token );
	void SetAllegiance( GSE_CALLABLE, slot::Slot* owner, int64_t home );
	order_t m_order = order_t::NO_ORDERS;
	work_state_t m_work;
	struct {
		int64_t token = 0;
		size_t turn = 0;
		map::tile::Tile *from = nullptr, *home = nullptr;
		morale_t morale = 0;
		movement_t movement = 0;
		bool moved = false;
	} m_probe_return;
	struct SubversionReceipt {
		struct Captive {
			size_t id;
			int64_t home;
			std::string expected;
		};
		int64_t token;
		size_t turn, base, home, donor;
		faction::Faction* previous_faction;
		map::tile::Tile* origin;
		movement_t movement;
		bool moved;
		std::vector< Captive > captives;
		std::string expected_actor, expected_base;
		base::ProductionState previous_production;
	};
	std::unique_ptr< SubversionReceipt > m_subversion;
	int64_t m_subversion_token = 0;
	int64_t Subvert( GSE_CALLABLE, int64_t unit_id, int64_t base_id, int64_t home_id, bool covert = false );
	void UndoSubversion( GSE_CALLABLE, int64_t token, int64_t covert_target = 0 );
	gse::Value* CasualtyRestorer( GSE_CALLABLE, bool complete );
	int64_t ReturnProbe( GSE_CALLABLE, int64_t target_id, int64_t home_id );
	void UndoProbeReturn( GSE_CALLABLE, int64_t token );
	int64_t m_editor_flags = 0, m_lurking_turns = 0, m_excess_damage = 0, m_excess_moves = 0;
	struct EditorReceipt {
		int64_t token = 0, flags = 0, lurking = 0, damage = 0, moves = 0, home = 0;
		size_t turn = 0;
		health_t health = 0;
		movement_t movement = 0;
		morale_t morale = 0;
		bool moved = false, upgraded = false;
		slot::Slot* owner = nullptr;
		std::string expected;
	};
	std::unique_ptr< EditorReceipt > m_editor_receipt;
	int64_t m_editor_revision = 0;
	gse::Value* EditorData( GSE_CALLABLE ) const;
	int64_t EditVehicle( GSE_CALLABLE, const gse::value::object_properties_t& draft );
	void UndoEditVehicle( GSE_CALLABLE, int64_t token );
	bool m_monolith_upgrade = false;
	struct {
		int64_t token = 0, turn = 0;
		map::tile::Tile* tile = nullptr;
		morale_t morale = 0, expected_morale = 0;
		health_t health = 0, expected_health = 0;
		bool upgraded = false;
	} m_monolith_receipt;
	int64_t UseMonolith( GSE_CALLABLE, bool upgrade );
	void UndoMonolith( GSE_CALLABLE, int64_t token );
	bool m_height_recovery = false;
	int64_t m_height_recovery_x = 0, m_height_recovery_y = 0;
	automation_state_t m_automation;
	int64_t m_terraform_home = 0;
	int64_t m_home_revision = 0;
	struct { int64_t token = 0, previous = 0, expected = 0; } m_home_undo;
	static bool ValidAutomation( const automation_state_t& plan, const map::Map* map, const size_t owner );
	static bool ValidWork( const work_state_t& work, const map::Map* map );
	// Native callables can outlive their wrapper and even their manager.
	const std::shared_ptr< Unit* > m_order_handle = std::make_shared< Unit* >( this );
	void CheckLive( GSE_CALLABLE ) const;

};

}
}
}
