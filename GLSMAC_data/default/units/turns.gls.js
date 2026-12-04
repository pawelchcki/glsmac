const result = {

	configure: (game) => {

		const um = game.get_um();

		um.on('unit_turn', (e) => {
			const def = e.unit.get_def();
			let repair_bay = false;
			if (e.unit.boarded == true && e.unit.moved_this_turn) {
				for (ship of e.unit.get_tile().get_units()) {
					if (ship.vehicle_slot == e.unit.carrier && #include('../game/unit_abilities').has(ship,2097152)) { repair_bay = true; break; }
				}
			}
			if (!e.unit.moved_this_turn || repair_bay) {
				if (e.unit.health < def.health_max) {
					e.unit.health = #min(e.unit.health + def.health_per_turn + #include('../game/terraforming_support').repair_bonus(game,e.unit), def.health_max);
				}
			}
			if (!def.is_immovable) {
				e.unit.movement = def.id == 'UnityRover' && e.unit.morale == 6 ? def.movement_per_turn + 1.0 : def.movement_per_turn;
			}
		});

	},
};

return result;
